"""FITS WCS header updates for affine changes in the image pixel grid."""

from __future__ import annotations

import re
from typing import Any

import numpy as np

_AXIS = re.compile(
    r"(?:WCSAXES|WCSNAME|CTYPE\d+|CUNIT\d+|CRPIX\d+|CRVAL\d+|CDELT\d+|CROTA\d+|"
    r"(?:CD|PC|PV|PS)\d+_\d+|LONPOLE|LATPOLE|RADESYS|RADECSYS|EQUINOX)[A-Z]?"
)
_SIP = re.compile(r"(?:A|B|AP|BP)_(?:ORDER|DMAX|\d+_\d+)")
_FLOAT_CARD = re.compile(r"(?:CRPIX\d+|CRVAL\d+|CDELT\d+|CROTA\d+|(?:CD|PC|PV)\d+_\d+|LONPOLE|LATPOLE|EQUINOX)[A-Z]?")
_INT_CARD = re.compile(r"(?:WCSAXES[A-Z]?|(?:A|B|AP|BP)_ORDER)")
_LOOKUP = re.compile(r"(?:CPDIS|CQDIS|CPERR|CQERR|D2IMDIS|D2IMERR|DET2IM|DP|DQ|D2IM)\d+(?:\..*)?[A-Z]?")


def image_wcs(header: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value for key, value in header.items()
        if _AXIS.fullmatch(key) or _SIP.fullmatch(key) or _LOOKUP.fullmatch(key) or key in {"PIXSCALE", "FOV_ARCM"}
    }


def replace_image_wcs(header: dict[str, Any], wcs: dict[str, Any]) -> dict[str, Any]:
    old_wcs = image_wcs(header)
    return {**{key: value for key, value in header.items() if key not in old_wcs}, **wcs}


def fits_wcs_card_value(key: str, value: Any) -> Any:
    """Restore FITS numeric card types after text-based solving or header editing."""
    if isinstance(value, str):
        if _INT_CARD.fullmatch(key):
            return int(float(value))
        if _FLOAT_CARD.fullmatch(key) or _SIP.fullmatch(key) or key == "PIXSCALE":
            return float(value)
    return value


def transform_image_wcs(
    wcs: dict[str, Any],
    before: tuple[int, ...],
    after: tuple[int, ...],
    meta: dict[str, Any] | None = None,
    masked: bool = False,
) -> dict[str, Any]:
    """Apply the output-to-input pixel transform, or discard an unrepresentable mapping."""
    if not wcs:
        return {}
    mapping = (meta or {}).get("pixel_transform")
    if mapping is None:
        return wcs.copy() if before[:2] == after[:2] and not (meta or {}).get("invalidate_wcs") else {}

    affine = np.asarray(mapping, dtype=float)
    linear, offset = affine[:2, :2], affine[:2, 2]
    translation = np.array_equal(linear, np.eye(2))
    if translation and not np.any(offset) and before[:2] == after[:2]:
        return wcs.copy()
    if masked:
        return {}
    if any(_LOOKUP.fullmatch(key) or "-TAB" in str(value)
           for key, value in wcs.items()):
        return {}
    if not translation and any(_SIP.fullmatch(key) or "-SIP" in str(value)
                               for key, value in wcs.items()):
        return {}

    out = wcs.copy()
    versions = {key[6:] for key in wcs if re.fullmatch(r"(?:CRPIX|CRVAL|CTYPE)[12][A-Z]?", key)}
    if not versions:
        return {}
    try:
        for suffix in versions:
            px, py = f"CRPIX1{suffix}", f"CRPIX2{suffix}"
            origin = np.array([float(wcs.get(px, 0)), float(wcs.get(py, 0))])
            out[px], out[py] = (np.linalg.solve(linear, origin - 1 - offset) + 1).tolist()
            if translation:
                continue
            # Additional image axes may be coupled to X/Y. Preserve those headers only for crops.
            if any(re.fullmatch(r"(?:CD|PC)(?:[3-9]\d*_\d+|\d+_[3-9]\d*)" + suffix, key) for key in wcs):
                return {}
            cd_keys = [f"CD{i}_{j}{suffix}" for i in (1, 2) for j in (1, 2)]
            pc_keys = [f"PC{i}_{j}{suffix}" for i in (1, 2) for j in (1, 2)]
            if any(key in wcs for key in cd_keys) and not any(key in wcs for key in pc_keys):
                cd = np.array([float(wcs.get(key, 0)) for key in cd_keys]).reshape(2, 2)
            else:
                scale = np.array([float(wcs.get(f"CDELT{i}{suffix}", 1)) for i in (1, 2)])
                pc = np.array([float(wcs.get(key, default)) for key, default in zip(pc_keys, (1, 0, 0, 1))]).reshape(2, 2)
                if not any(key in wcs for key in pc_keys) and any(f"CROTA{i}{suffix}" in wcs for i in (1, 2)):
                    angle = np.deg2rad(float(wcs.get(f"CROTA2{suffix}", wcs.get(f"CROTA1{suffix}", 0))))
                    cos, sin = np.cos(angle), np.sin(angle)
                    cd = np.array([[cos, -sin], [sin, cos]]) @ np.diag(scale)
                else:
                    cd = np.diag(scale) @ pc
            for key in (*pc_keys, *(f"{kind}{i}{suffix}" for kind in ("CDELT", "CROTA") for i in (1, 2))):
                out.pop(key, None)
            out.update(zip(cd_keys, (cd @ linear).ravel().tolist()))
        if "PIXSCALE" in wcs:
            scale = float(wcs["PIXSCALE"]) * float(np.sqrt(abs(np.linalg.det(linear))))
            out["PIXSCALE"] = scale
            if "FOV_ARCM" in wcs:
                out["FOV_ARCM"] = f"{after[1] * scale / 60:.2f}x{after[0] * scale / 60:.2f}"
    except (TypeError, ValueError, np.linalg.LinAlgError):
        return {}
    return out
