"""Astronomical & standard image I/O (FITS, XISF, TIFF, PNG/JPG, RAW) + synthetic deep-sky data."""

from __future__ import annotations

import io
import os
import struct
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import tifffile
from astropy.io import fits
from PIL import Image, ImageCms

from backend.engine.image_wcs import fits_wcs_card_value

try:
    import rawpy  # type: ignore

    HAS_RAWPY = True
except ImportError:
    rawpy = None
    HAS_RAWPY = False

RAW_EXTS = {
    ".arw", ".srf", ".sr2",          # Sony
    ".cr2", ".cr3", ".crw",          # Canon
    ".nef", ".nrw",                  # Nikon
    ".raf",                          # Fujifilm
    ".orf",                          # Olympus / OM System
    ".rw2", ".raw",                  # Panasonic / Leica
    ".pef",                          # Pentax
    ".dng",                          # Adobe / Leica / DJI / Smartphones / Astro
    ".rwl",                          # Leica
    ".3fr", ".fff",                  # Hasselblad
    ".iiq",                          # Phase One
    ".srw",                          # Samsung
    ".erf",                          # Epson
    ".mrw",                          # Konica Minolta
    ".dcr", ".kdc",                  # Kodak
    ".mef", ".mos",                  # Mamiya / Leaf
    ".x3f",                          # Sigma Foveon
    ".gpr",                          # GoPro RAW
}
FITS_EXTS = {".fit", ".fits", ".fts"}
TIFF_EXTS = {".tif", ".tiff"}
RASTER_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
SUPPORTED_IMAGE_EXTS = FITS_EXTS | {".xisf"} | TIFF_EXTS | RASTER_EXTS | RAW_EXTS
XISF_MAGIC = b"XISF0100"


def _normalize_array_to_float32(arr: np.ndarray) -> np.ndarray:
    """Normalize integer or floating array to float32 in [0.0, 1.0]."""
    if arr.dtype == np.uint8:
        out = arr.astype(np.float32) / 255.0
    elif arr.dtype == np.uint16:
        out = arr.astype(np.float32) / 65535.0
    elif arr.dtype == np.int16:
        out = (arr.astype(np.float32) + 32768.0) / 65535.0
    elif arr.dtype == np.uint32 or arr.dtype == np.int32:
        max_v = float(np.max(arr))
        min_v = float(np.min(arr))
        if max_v > min_v:
            out = (arr.astype(np.float32) - min_v) / (max_v - min_v)
        else:
            out = np.zeros_like(arr, dtype=np.float32)
    else:
        out = arr.astype(np.float32)
        finite = np.isfinite(out)
        if not finite.any():
            return np.zeros_like(out)
        min_v = float(np.min(out, where=finite, initial=np.inf))
        max_v = float(np.max(out, where=finite, initial=-np.inf))
        out[~finite] = 0.0
        if min_v < 0.0 or max_v > 1.0:
            if 0.0 <= min_v and max_v <= 65535.0 and max_v > 1.5:
                out = out / 65535.0
            elif max_v > min_v:
                out[finite] = (out[finite].astype(np.float64) - min_v) / (max_v - min_v)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def _normalize_shape(arr: np.ndarray) -> np.ndarray:
    """Convert FITS/planar shapes to (H, W) or (H, W, 3)."""
    arr = np.squeeze(arr)
    if arr.ndim == 2:
        return arr
    if arr.ndim == 3:
        if arr.shape[0] in (3, 4) and arr.shape[2] not in (3, 4):
            arr = np.transpose(arr, (1, 2, 0))
        if arr.shape[2] > 3:
            arr = arr[..., :3]
        elif arr.shape[2] == 1:
            return arr[..., 0]
        return arr
    raise ValueError(f"不支持的图像维度: {arr.shape}")


def _first_fits_image(hdul: fits.HDUList) -> Any:
    for hdu in hdul:
        if hdu.is_image and hdu.data is not None and hdu.data.ndim >= 2:
            return hdu
    raise ValueError("FITS 文件中未找到二维或三维图像数据")


def _write_fits_image(data: np.ndarray, header: fits.Header) -> bytes:
    # The data array already has physical pixel values. The new HDU writes its own
    # storage scaling, axes and size, independent of the original representation.
    for key in tuple(header.keys()):
        if key in {"BSCALE", "BZERO", "BLANK", "CHECKSUM", "DATASUM", "PCOUNT", "GCOUNT"}:
            header.remove(key, remove_all=True, ignore_missing=True)
    buf = io.BytesIO()
    fits.PrimaryHDU(data, header).writeto(buf)
    return buf.getvalue()


def convert_fits_bytes(raw_bytes: bytes) -> bytes:
    """Preserve multi-HDU FITS intact and retain physical units for single images."""
    with fits.open(io.BytesIO(raw_bytes), memmap=False) as hdul:
        if len(hdul) > 1:
            return raw_bytes
        target_hdu = _first_fits_image(hdul)
        data = np.asarray(target_hdu.data)
        if data.dtype.kind == "u" and data.dtype.itemsize == 2:
            data = data.astype(np.float32)  # Every unsigned 16-bit sample is exact.
        return _write_fits_image(data, target_hdu.header.copy())


def _load_fits(source: io.BytesIO | Path, *, normalize: bool = True) -> tuple[np.ndarray, dict[str, Any]]:
    with fits.open(source, memmap=False) as hdul:
        target_hdu = _first_fits_image(hdul)
        data = _normalize_shape(np.asarray(target_hdu.data))
        if normalize:
            data = _normalize_array_to_float32(data)
        header = {
            str(k): str(v) if isinstance(v, (complex, fits.card.Undefined)) else v
            for k, v in target_hdu.header.items()
            if k and k not in ("COMMENT", "HISTORY", "")
        }
        return data, header


def _load_xisf(raw_bytes: bytes) -> tuple[np.ndarray, dict[str, Any]]:
    if len(raw_bytes) < 16 or raw_bytes[:8] != XISF_MAGIC:
        raise ValueError("无效的 XISF 文件头")
    xml_len = struct.unpack_from("<I", raw_bytes, 8)[0]
    xml_bytes = raw_bytes[16 : 16 + xml_len]
    root = ET.fromstring(xml_bytes.decode("utf-8"))

    # Handle optional XISF XML namespace
    img_el = None
    for el in root.iter():
        if el.tag.endswith("Image"):
            img_el = el
            break
    if img_el is None:
        raise ValueError("XISF 文件中未找到 Image 节点")

    geom_parts = [int(p) for p in img_el.attrib["geometry"].split(":")]
    w, h = geom_parts[0], geom_parts[1]
    c = geom_parts[2] if len(geom_parts) > 2 else 1

    sample_fmt = img_el.attrib.get("sampleFormat", "Float32")
    dtype_map = {
        "UInt8": np.dtype("<u1"),
        "UInt16": np.dtype("<u2"),
        "UInt32": np.dtype("<u4"),
        "Float32": np.dtype("<f4"),
        "Float64": np.dtype("<f8"),
    }
    if sample_fmt not in dtype_map:
        raise ValueError(f"不支持的 XISF sampleFormat: {sample_fmt}")
    dt = dtype_map[sample_fmt]

    loc = img_el.attrib.get("location", "")
    if not loc.startswith("attachment:"):
        raise ValueError(f"暂不支持的 XISF 存储位置: {loc}")
    _, off_s, sz_s = loc.split(":")
    off, sz = int(off_s), int(sz_s)
    payload = raw_bytes[off : off + sz]

    comp = img_el.attrib.get("compression", "")
    if comp:
        algo = comp.split(":")[0].lower()
        if algo == "zlib":
            payload = zlib.decompress(payload)
        else:
            raise ValueError(f"暂不支持的 XISF 压缩格式: {comp}")

    arr = np.frombuffer(payload, dtype=dt)
    pixel_storage = img_el.attrib.get("pixelStorage", "Planar").lower()
    if c == 1:
        arr = arr.reshape((h, w))
    elif pixel_storage == "normal":
        arr = arr.reshape((h, w, c))
    else:
        arr = arr.reshape((c, h, w)).transpose((1, 2, 0))

    header = {"FORMAT": "XISF 1.0", "SAMPLEFMT": sample_fmt}
    for fk in img_el:
        if fk.tag.endswith("FITSKeyword"):
            k = fk.attrib.get("name", "")
            v = fk.attrib.get("value", "")
            if k:
                header[k] = v
    return _normalize_array_to_float32(arr), header


def _ratio_to_float(val: Any) -> float | None:
    """Convert EXIF rational tuple, IFDRational, or scalar into float."""
    if val is None:
        return None
    if isinstance(val, (tuple, list)) and len(val) == 2:
        try:
            den = float(val[1])
            return float(val[0]) / den if den != 0.0 else None
        except Exception:
            return None
    try:
        return float(val)
    except Exception:
        return None


def _tiff_numeric_values(tag: tifffile.TiffTag) -> list[float | None]:
    values = tag.value
    if not isinstance(values, (list, tuple)):
        return [_ratio_to_float(values)]
    if tag.dtype in (tifffile.DATATYPE.RATIONAL, tifffile.DATATYPE.SRATIONAL) and len(values) == 2 * tag.count:
        # tifffile exposes TIFF rationals as consecutive numerator/denominator pairs.
        return [_ratio_to_float(pair) for pair in zip(values[::2], values[1::2])]
    return [_ratio_to_float(value) for value in values]


def _apply_exif_fields(meta: dict[str, Any], tags: dict[str, Any]) -> None:
    """Populate standardized FITS-style header fields from TIFF/EXIF tags."""
    make = str(tags.get("Make", "")).strip().rstrip("\x00")
    model = str(tags.get("Model", "")).strip().rstrip("\x00")
    if make:
        meta["MAKE"] = make
    if model:
        meta["MODEL"] = model
    if make or model:
        if make and model.lower().startswith(make.lower()):
            meta["INSTRUME"] = model
        else:
            meta["INSTRUME"] = f"{make} {model}".strip()

    lens = str(tags.get("LensModel", "")).strip().rstrip("\x00")
    if lens:
        meta["LENS"] = lens

    date_obs = str(tags.get("DateTimeOriginal") or tags.get("DateTime") or "").strip().rstrip("\x00")
    if date_obs:
        meta["DATE-OBS"] = date_obs

    focal = _ratio_to_float(tags.get("FocalLength"))
    if focal and focal > 0:
        meta["FOCALLEN"] = round(focal, 2)

    focal35 = _ratio_to_float(tags.get("FocalLengthIn35mmFilm"))
    if focal35 and focal35 > 0:
        meta["FOCAL35"] = int(round(focal35))

    fnum = _ratio_to_float(tags.get("FNumber"))
    if fnum and fnum > 0:
        meta["APERTURE"] = round(fnum, 2)

    exp = _ratio_to_float(tags.get("ExposureTime"))
    if exp and exp > 0:
        meta["EXPTIME"] = round(exp, 6)
        meta["EXPSHUT"] = f"1/{int(round(1.0 / exp))}s" if exp < 0.5 else f"{exp:.2f}s"

    iso_raw = tags.get("ISOSpeedRatings") or tags.get("PhotographicSensitivity")
    if isinstance(iso_raw, (tuple, list)) and iso_raw:
        iso_raw = iso_raw[0]
    iso_val = _ratio_to_float(iso_raw)
    if iso_val and iso_val > 0:
        meta["ISOSPEED"] = int(round(iso_val))


def _extract_raw_metadata(raw_bytes: bytes, raw_obj: Any, ext: str) -> dict[str, Any]:
    """Extract sensor parameters (Bayer pattern, bit depth, WB) and EXIF tags from camera RAW."""
    meta: dict[str, Any] = {
        "FORMAT": f"RAW ({ext})",
        "IS_LINEAR": True,
    }
    if HAS_RAWPY and rawpy is not None:
        try:
            ver = getattr(rawpy, "libraw_version", None)
            if ver is not None:
                meta["RAW_LIB"] = ".".join(str(v) for v in ver) if isinstance(ver, (tuple, list)) else str(ver)
        except Exception:
            pass

    # Sensor layout & levels from LibRaw
    try:
        cdesc = raw_obj.color_desc
        desc_str = cdesc.decode("ascii", errors="ignore") if isinstance(cdesc, (bytes, bytearray)) else str(cdesc or "")
        pat = getattr(raw_obj, "raw_pattern", None)
        if pat is not None and desc_str:
            if pat.shape == (2, 2):
                meta["BAYERPAT"] = "".join(
                    desc_str[int(idx)] if 0 <= int(idx) < len(desc_str) else "?"
                    for idx in pat.flatten()
                )
            elif pat.shape == (6, 6):
                meta["BAYERPAT"] = "X-TRANS"
    except Exception:
        pass

    try:
        bl = getattr(raw_obj, "black_level_per_channel", None)
        if bl is not None and len(bl) > 0:
            meta["BLKLEVEL"] = int(round(float(np.median(bl))))
    except Exception:
        pass

    try:
        wl = int(getattr(raw_obj, "white_level", 0) or 0)
        if wl > 0:
            meta["WHTLEVEL"] = wl
            meta["BITDEPTH"] = int(np.ceil(np.log2(max(wl, 2))))
    except Exception:
        pass

    try:
        wb = getattr(raw_obj, "camera_whitebalance", None)
        if wb is not None and len(wb) >= 3 and float(wb[1]) > 0:
            g = float(wb[1])
            meta["CAMWB"] = f"{float(wb[0]) / g:.3f},{1.0:.3f},{float(wb[2]) / g:.3f}"
    except Exception:
        pass

    # Primary EXIF: TIFF/IFD structure (ARW, CR2, NEF, DNG, ORF, RW2, PEF, 3FR, IIQ, etc.)
    extracted = False
    try:
        with tifffile.TiffFile(io.BytesIO(raw_bytes)) as tf:
            p0 = tf.pages[0]
            flat_tags: dict[str, Any] = {}
            for tag in p0.tags.values():
                if tag.name in (
                    "Make",
                    "Model",
                    "DateTime",
                    "DateTimeOriginal",
                    "Software",
                    "LensModel",
                    "FocalLength",
                    "FocalLengthIn35mmFilm",
                    "FNumber",
                    "ExposureTime",
                    "ISOSpeedRatings",
                    "PhotographicSensitivity",
                ):
                    flat_tags[tag.name] = tag.value
                elif tag.name == "ExifTag" and isinstance(tag.value, dict):
                    flat_tags.update(tag.value)
            if flat_tags:
                _apply_exif_fields(meta, flat_tags)
                extracted = "MAKE" in meta or "MODEL" in meta or "EXPTIME" in meta
    except Exception:
        pass

    # Fallback EXIF: embedded JPEG thumbnail EXIF (e.g. ISOBMFF .CR3, .RAF)
    if not extracted:
        try:
            thumb = raw_obj.extract_thumb()
            if HAS_RAWPY and rawpy is not None and thumb.format == rawpy.ThumbFormat.JPEG:
                from PIL.ExifTags import IFD, TAGS

                with Image.open(io.BytesIO(thumb.data)) as tim:
                    exif = tim.getexif()
                    if exif:
                        flat_tags = {}
                        for k, v in exif.items():
                            flat_tags[TAGS.get(k, str(k))] = v
                        try:
                            exif_ifd = exif.get_ifd(IFD.Exif)
                            for k, v in exif_ifd.items():
                                flat_tags[TAGS.get(k, str(k))] = v
                        except Exception:
                            pass
                        _apply_exif_fields(meta, flat_tags)
        except Exception:
            pass

    return meta


# Known camera/astro sensor pixel pitches (in micrometers) for exact WCS scale pre-fill
SENSOR_PITCH_UM_DB: dict[str, float] = {
    "ILCE-7RM2": 4.51,
    "ILCE-7RM3": 4.51,
    "ILCE-7RM4": 3.76,
    "ILCE-7RM5": 3.76,
    "ILCE-7M3": 5.93,
    "ILCE-7M4": 5.12,
    "ILCE-7SM2": 8.40,
    "ILCE-7SM3": 8.40,
    "ILCE-7CR": 3.76,
    "ILCE-7C": 5.93,
    "EOS R5": 4.39,
    "EOS R6": 6.56,
    "EOS RA": 5.36,
    "EOS R": 5.36,
    "EOS 6D": 6.54,
    "NIKON Z 7": 4.35,
    "NIKON Z 8": 4.35,
    "NIKON Z 9": 4.35,
    "NIKON Z 6": 5.94,
    "NIKON D850": 4.35,
    "NIKON D810A": 4.88,
    "X-T5": 3.04,
    "X-T4": 3.76,
    "GFX100S": 3.76,
    "ASI2600": 3.76,
    "ASI6200": 3.76,
    "ASI533": 3.76,
    "ASI585": 2.90,
    "ASI294": 4.63,
}


def enrich_header_optics(meta: dict[str, Any], width: int, height: int) -> None:
    """Resolve sensor pixel pitch (XPIXSZ um) and estimated WCS pixel scale from EXIF model / 35mm focal."""
    pitch_um: float | None = None
    if "XPIXSZ" in meta:
        try:
            pitch_um = float(meta["XPIXSZ"])
        except (TypeError, ValueError):
            pitch_um = None

    if pitch_um is None or pitch_um <= 0:
        model_up = str(meta.get("MODEL") or meta.get("INSTRUME") or "").upper()
        for key, val in SENSOR_PITCH_UM_DB.items():
            if key in model_up:
                pitch_um = val
                break

    focal = _ratio_to_float(meta.get("FOCALLEN"))
    focal35 = _ratio_to_float(meta.get("FOCAL35"))
    if (pitch_um is None or pitch_um <= 0) and focal and focal35 and focal > 0 and focal35 > 0 and width > 0 and height > 0:
        crop = float(focal35) / float(focal)
        if 0.4 <= crop <= 8.0:
            diag_mm = 43.266615 / crop
            diag_px = float(np.hypot(width, height))
            if diag_px > 64:
                pitch_um = round((diag_mm * 1000.0) / diag_px, 2)

    if (pitch_um is None or pitch_um <= 0) and width >= 7800 and height >= 5200:
        pitch_um = round(35900.0 / float(max(width, height)), 2)

    if pitch_um and pitch_um > 0:
        meta["XPIXSZ"] = round(float(pitch_um), 2)
        if focal and focal > 0 and "PIXSCALE" not in meta:
            meta["EXIF_SCALE"] = round(206.265 * float(pitch_um) / float(focal), 3)


def build_exif_card(header: dict[str, Any], width: int = 0, height: int = 0) -> dict[str, Any] | None:
    """Build structured camera/telescope EXIF metadata card for UI sidebar and WCS solver autofill."""
    if not header:
        return None
    has_exif = any(
        k in header
        for k in ("MAKE", "MODEL", "LENS", "FOCALLEN", "APERTURE", "ISOSPEED", "EXPTIME", "RAW_MODE", "BAYERPAT")
    )
    if not has_exif:
        return None
    focal = _ratio_to_float(header.get("FOCALLEN"))
    pitch = _ratio_to_float(header.get("XPIXSZ"))
    est_scale = _ratio_to_float(header.get("PIXSCALE") or header.get("EXIF_SCALE"))
    if (est_scale is None or est_scale <= 0) and focal and pitch and focal > 0 and pitch > 0:
        est_scale = round(206.265 * pitch / focal, 3)

    iso_val = None
    if "ISOSPEED" in header:
        try:
            iso_val = int(round(float(header["ISOSPEED"])))
        except (TypeError, ValueError):
            iso_val = None
    bit_val = None
    if "BITDEPTH" in header:
        try:
            bit_val = int(round(float(header["BITDEPTH"])))
        except (TypeError, ValueError):
            bit_val = None

    return {
        "make": header.get("MAKE", ""),
        "model": header.get("MODEL", ""),
        "instrument": header.get("INSTRUME", ""),
        "lens": header.get("LENS", ""),
        "focal_mm": focal,
        "focal35_mm": _ratio_to_float(header.get("FOCAL35")),
        "aperture_f": _ratio_to_float(header.get("APERTURE")),
        "exposure_s": _ratio_to_float(header.get("EXPTIME")),
        "shutter": header.get("EXPSHUT") or (f"{header['EXPTIME']}s" if "EXPTIME" in header else ""),
        "iso": iso_val,
        "date_obs": header.get("DATE-OBS", ""),
        "raw_mode": header.get("RAW_MODE", ""),
        "bayer_pattern": header.get("BAYERPAT", ""),
        "bit_depth": bit_val,
        "cam_wb": header.get("CAMWB", ""),
        "pixel_pitch_um": pitch,
        "est_pixscale_arcsec": est_scale,
        "megapixels": round((width * height) / 1e6, 2) if width and height else None,
    }


def apply_camera_wb_and_matrix(
    rgb: np.ndarray,
    cam_wb: tuple[float, float, float] | list[float] | None = None,
    color_matrix: np.ndarray | None = None,
) -> np.ndarray:
    """Apply linear As-Shot White Balance multipliers and optional 3x3 camera->sRGB color matrix without green cast."""
    work = np.clip(rgb.astype(np.float32, copy=False), 0.0, 1.0)
    if work.ndim != 3 or work.shape[2] < 3:
        return work

    if cam_wb is not None and len(cam_wb) >= 3:
        r_m, g_m, b_m = float(cam_wb[0]), float(cam_wb[1]), float(cam_wb[2])
        if g_m > 1e-6:
            gains = np.array([r_m / g_m, 1.0, b_m / g_m], dtype=np.float32)
            min_g = max(float(np.min(gains)), 1e-6)
            gains = gains / min_g
            work = work * gains[None, None, :]
            peak = float(np.max(work))
            if peak > 1.0:
                work = work / peak

    if color_matrix is not None:
        cm = np.asarray(color_matrix, dtype=np.float32)
        if cm.shape == (3, 3):
            row_sums = np.sum(cm, axis=1, keepdims=True)
            row_sums = np.where(np.abs(row_sums) > 1e-5, row_sums, 1.0)
            cm_norm = cm / row_sums
            h, w, _ = work.shape
            work = (work.reshape(-1, 3) @ cm_norm.T).reshape(h, w, 3)

    return np.clip(work, 0.0, 1.0).astype(np.float32)


def _parse_camwb_str(wb_str: str | None) -> list[float] | None:
    if not wb_str:
        return None
    try:
        parts = [float(x) for x in str(wb_str).split(",")[:3]]
        if len(parts) == 3 and all(p > 0 for p in parts):
            return parts
    except Exception:
        pass
    return None


def _try_decode_dng_tiff_fallback(
    raw_bytes: bytes,
    ext: str,
    mode: str,
) -> tuple[np.ndarray, dict[str, Any]] | None:
    """Fallback decoder for uncompressed 16-bit DNG / TIFF-RAW containers."""
    try:
        with tifffile.TiffFile(io.BytesIO(raw_bytes)) as tf:
            p0 = tf.pages[0]
            arr = p0.asarray()
            flat_tags: dict[str, Any] = {}
            as_shot_neutral = None
            color_mat = None
            bayer_cfa = None
            black_level = 0.0
            white_level = 65535.0
            for tag in p0.tags.values():
                tname = str(tag.name)
                if tname in ("Make", "Model", "DateTime", "Software", "LensModel", "FocalLength", "FocalLengthIn35mmFilm", "FNumber", "ExposureTime", "ISOSpeedRatings", "PhotographicSensitivity"):
                    flat_tags[tname] = tag.value
                elif tname == "ExifTag" and isinstance(tag.value, dict):
                    flat_tags.update(tag.value)
                elif tname in ("AsShotNeutral", "50728") or tag.code == 50728:
                    vals = _tiff_numeric_values(tag)
                    if len(vals) >= 3 and all(v and v > 0 for v in vals[:3]):
                        as_shot_neutral = [1.0 / float(vals[0]), 1.0 / float(vals[1]), 1.0 / float(vals[2])]
                elif tname in ("ColorMatrix1", "50721") or tag.code == 50721:
                    vals = _tiff_numeric_values(tag)
                    if len(vals) == 9 and all(v is not None for v in vals):
                        color_mat = np.array(vals, dtype=np.float32).reshape(3, 3)
                elif tname in ("CFAPattern", "33422") or tag.code == 33422:
                    raw_pat = list(tag.value) if isinstance(tag.value, (bytes, bytearray, list, tuple)) else []
                    if len(raw_pat) >= 4:
                        cmap = {0: "R", 1: "G", 2: "B"}
                        bayer_cfa = "".join(cmap.get(int(x), "G") for x in raw_pat[-4:])
                elif tname in ("BlackLevel", "50714") or tag.code == 50714:
                    values = _tiff_numeric_values(tag)
                    bf = values[0] if values else None
                    if bf is not None:
                        black_level = bf
                elif tname in ("WhiteLevel", "50717") or tag.code == 50717:
                    v0 = tag.value[0] if isinstance(tag.value, (list, tuple)) and tag.value else tag.value
                    wf = _ratio_to_float(v0)
                    if wf is not None and wf > 0:
                        white_level = wf

            meta: dict[str, Any] = {"FORMAT": f"RAW ({ext})", "IS_LINEAR": True}
            _apply_exif_fields(meta, flat_tags)
            if bayer_cfa:
                meta["BAYERPAT"] = bayer_cfa
            if black_level > 0:
                meta["BLKLEVEL"] = int(round(black_level))
            if white_level > 0:
                meta["WHTLEVEL"] = int(round(white_level))
                meta["BITDEPTH"] = int(np.ceil(np.log2(max(white_level, 2.0))))
            if as_shot_neutral:
                g = as_shot_neutral[1]
                meta["CAMWB"] = f"{as_shot_neutral[0]/g:.3f},1.000,{as_shot_neutral[2]/g:.3f}"

            if arr.ndim == 2:
                if mode == "cfa":
                    cfa = np.clip(arr.astype(np.float32) / max(white_level, 1.0), 0.0, 1.0)
                    meta["RAW_MODE"] = "CFA"
                    enrich_header_optics(meta, int(cfa.shape[1]), int(cfa.shape[0]))
                    return np.ascontiguousarray(cfa), meta
                from backend.engine.preprocess import debayer

                lin_cfa = np.clip((arr.astype(np.float32) - black_level) / max(white_level - black_level, 1.0), 0.0, 1.0)
                rgb = debayer(lin_cfa, pattern=bayer_cfa or "RGGB")
            else:
                rgb = _normalize_shape(arr)
                rgb = np.clip((rgb.astype(np.float32) - black_level) / max(white_level - black_level, 1.0), 0.0, 1.0)

            if mode == "photo_wb":
                wb_mul = as_shot_neutral or _parse_camwb_str(meta.get("CAMWB"))
                rgb = apply_camera_wb_and_matrix(rgb, wb_mul, color_mat)
                meta["RAW_MODE"] = "PHOTO_WB"
            else:
                meta["RAW_MODE"] = "LINEAR_RGB"
            enrich_header_optics(meta, int(rgb.shape[1]), int(rgb.shape[0]))
            return rgb.astype(np.float32), meta
    except Exception:
        return None


def load_image_bytes(
    filename: str,
    raw_bytes: bytes,
    raw_cfa: bool = False,
    raw_mode: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Decode FITS, XISF, TIFF, PNG/JPG, or RAW bytes into (float32 array, header dict)."""
    ext = os.path.splitext(filename)[1].lower()
    eff_mode = "cfa" if raw_cfa else (str(raw_mode or "astro_linear").lower().strip())
    if eff_mode not in ("astro_linear", "photo_wb", "cfa"):
        eff_mode = "astro_linear"

    if ext in FITS_EXTS:
        data, hdr = _load_fits(io.BytesIO(raw_bytes))
        enrich_header_optics(hdr, int(data.shape[1]), int(data.shape[0]))
        return data, hdr
    if ext == ".xisf":
        data, hdr = _load_xisf(raw_bytes)
        enrich_header_optics(hdr, int(data.shape[1]), int(data.shape[0]))
        return data, hdr
    if ext in TIFF_EXTS:
        arr = tifffile.imread(io.BytesIO(raw_bytes))
        norm = _normalize_array_to_float32(_normalize_shape(arr))
        hdr: dict[str, Any] = {"FORMAT": "TIFF"}
        try:
            with tifffile.TiffFile(io.BytesIO(raw_bytes)) as tf:
                p0 = tf.pages[0]
                ft: dict[str, Any] = {}
                for tag in p0.tags.values():
                    if tag.name in (
                        "Make",
                        "Model",
                        "DateTime",
                        "DateTimeOriginal",
                        "LensModel",
                        "FocalLength",
                        "FocalLengthIn35mmFilm",
                        "FNumber",
                        "ExposureTime",
                        "ISOSpeedRatings",
                        "PhotographicSensitivity",
                    ):
                        ft[tag.name] = tag.value
                    elif tag.name == "ExifTag" and isinstance(tag.value, dict):
                        ft.update(tag.value)
                if ft:
                    _apply_exif_fields(hdr, ft)
        except Exception:
            pass
        enrich_header_optics(hdr, int(norm.shape[1]), int(norm.shape[0]))
        return norm, hdr
    if ext in RAW_EXTS:
        if HAS_RAWPY and rawpy is not None:
            try:
                with rawpy.imread(io.BytesIO(raw_bytes)) as raw:
                    meta = _extract_raw_metadata(raw_bytes, raw, ext)
                    if eff_mode == "cfa" and getattr(raw, "raw_type", None) == rawpy.RawType.Flat:
                        wl = max(float(getattr(raw, "white_level", 0) or 65535.0), 1.0)
                        cfa = np.clip(raw.raw_image_visible.astype(np.float32) / wl, 0.0, 1.0)
                        meta["RAW_MODE"] = "CFA"
                        enrich_header_optics(meta, int(cfa.shape[1]), int(cfa.shape[0]))
                        return np.ascontiguousarray(cfa), meta
                    if eff_mode == "photo_wb":
                        rgb = raw.postprocess(
                            output_bps=16,
                            no_auto_bright=True,
                            gamma=(1, 1),
                            use_camera_wb=True,
                            output_color=rawpy.ColorSpace.sRGB,
                        )
                        meta["RAW_MODE"] = "PHOTO_WB"
                    else:
                        rgb = raw.postprocess(
                            output_bps=16,
                            no_auto_bright=True,
                            gamma=(1, 1),
                            use_camera_wb=False,
                            use_auto_wb=False,
                            user_wb=[1.0, 1.0, 1.0, 1.0],
                            output_color=rawpy.ColorSpace.raw,
                        )
                        meta["RAW_MODE"] = "LINEAR_RGB"
                out_arr = _normalize_array_to_float32(rgb)
                enrich_header_optics(meta, int(out_arr.shape[1]), int(out_arr.shape[0]))
                return out_arr, meta
            except Exception:
                dng_fb = _try_decode_dng_tiff_fallback(raw_bytes, ext, eff_mode)
                if dng_fb is not None:
                    return dng_fb
                raise

        dng_fb = _try_decode_dng_tiff_fallback(raw_bytes, ext, eff_mode)
        if dng_fb is not None:
            return dng_fb
        raise ValueError("rawpy 未安装，无法直接解码相机 RAW，请先安装 rawpy 或转为 FITS/TIFF")

    # Fallback: Pillow (PNG, JPEG, BMP, WebP)
    with Image.open(io.BytesIO(raw_bytes)) as img:
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGB")
        elif img.mode not in ("L", "RGB", "I;16"):
            img = img.convert("RGB")
        arr = np.asarray(img)
    return _normalize_array_to_float32(_normalize_shape(arr)), {"FORMAT": ext.lstrip(".").upper()}


def load_calibration_frame(path: Path, filename: str, *, raw_cfa: bool = False) -> tuple[np.ndarray, dict[str, Any], float | None]:
    """Read a WBPP input and indicate the minimum common FITS scale, if applicable."""
    if Path(filename).suffix.lower() not in FITS_EXTS:
        data, header = load_image_bytes(filename, path.read_bytes(), raw_cfa=raw_cfa)
        return data, header, None
    data, header = _load_fits(path, normalize=False)
    # Maintain conventional integer FITS scaling while retaining headroom for larger physical samples.
    integer_scale = {1: 255.0, 2: 65535.0, 4: 65535.0, 8: 65535.0}
    scale = integer_scale[data.dtype.itemsize] if data.dtype.kind in "iu" else 1.0
    if "WBPPFSCL" in header:
        stored_scale = float(header["WBPPFSCL"])
        if not np.isfinite(stored_scale) or stored_scale <= 0:
            raise ValueError("FITS WBPPFSCL 必须为有限正数")
        data = np.multiply(data, stored_scale, dtype=np.float32)
        scale = max(scale, stored_scale)
    return data, header, scale


def _build_xisf_bytes(data: np.ndarray, header: dict[str, Any]) -> bytes:
    """Serialize float32 image to uncompressed XISF 1.0 monolithic binary."""
    f32 = np.ascontiguousarray(data.astype("<f4"))
    if f32.ndim == 2:
        h, w = f32.shape
        c = 1
        color_space = "Gray"
        payload = f32.tobytes()
    else:
        h, w, c = f32.shape
        color_space = "RGB"
        payload = np.ascontiguousarray(f32.transpose((2, 0, 1))).tobytes()

    fits_xml = "".join(
        f'<FITSKeyword name="{_xml_esc(k)}" value="{_xml_esc(str(v))}" comment=""/>'
        for k, v in header.items()
    )
    header_placeholder_offset = 4096
    xml_template = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<xisf version="1.0" xmlns="http://www.pixinsight.com/xisf" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xsi:schemaLocation="http://www.pixinsight.com/xisf http://pixinsight.com/xisf/xisf-1.0.xsd">'
        f'<Image geometry="{w}:{h}:{c}" sampleFormat="Float32" bounds="0:1" '
        f'colorSpace="{color_space}" pixelStorage="Planar" '
        f'location="attachment:{{OFFSET}}:{len(payload)}">'
        f"{fits_xml}</Image></xisf>"
    )
    # Compute exact attachment offset (at least 16 + xml_len aligned to 16 bytes)
    probe_xml = xml_template.replace("{OFFSET}", str(header_placeholder_offset)).encode("utf-8")
    attach_off = max(256, ((16 + len(probe_xml) + 15) // 16) * 16)
    xml_bytes = xml_template.replace("{OFFSET}", str(attach_off)).encode("utf-8")
    attach_off = ((16 + len(xml_bytes) + 15) // 16) * 16
    xml_bytes = xml_template.replace("{OFFSET}", str(attach_off)).encode("utf-8")
    pad_len = attach_off - (16 + len(xml_bytes))
    header_bin = XISF_MAGIC + struct.pack("<II", len(xml_bytes), 0)
    return header_bin + xml_bytes + (b"\x00" * pad_len) + payload


def _xml_esc(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def get_icc_profile_bytes(profile_name: str = "srgb") -> bytes | None:
    """Resolve macOS ColorSync or PIL ICC profile bytes ('srgb', 'display_p3', 'adobergb', 'none')."""
    name = (profile_name or "srgb").lower().strip()
    if name in ("none", "off", ""):
        return None
    colorsync_map = {
        "srgb": Path("/System/Library/ColorSync/Profiles/sRGB Profile.icc"),
        "display_p3": Path("/System/Library/ColorSync/Profiles/Display P3.icc"),
        "p3": Path("/System/Library/ColorSync/Profiles/Display P3.icc"),
        "adobergb": Path("/System/Library/ColorSync/Profiles/AdobeRGB1998.icc"),
    }
    p = colorsync_map.get(name)
    if p is not None and p.exists():
        return p.read_bytes()
    if p is None:
        raise ValueError(f"Unknown ICC profile: {profile_name}")
    if name != "srgb":
        raise ValueError(f"ICC profile {profile_name} is unavailable on this system")
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def export_image_bytes(
    data: np.ndarray,
    header: dict[str, Any],
    fmt: str,
    stf_enabled: bool = False,
    stf_params: dict[str, list[float]] | None = None,
    icc_profile: str = "srgb",
) -> tuple[bytes, str, str]:
    """Export image to requested format with optional ICC color profile, returning (bytes, media_type, ext)."""
    fmt_l = fmt.lower()
    work = np.clip(data.astype(np.float32, copy=False), 0.0, 1.0)

    if fmt_l == "fits":
        fits_data = work if work.ndim == 2 else np.transpose(work, (2, 0, 1))
        fits_header = fits.Header()
        for k, v in header.items():
            if len(k) <= 8 and k.isascii() and k not in ("SIMPLE", "BITPIX", "NAXIS", "EXTEND"):
                try:
                    value = v.item() if isinstance(v, np.generic) else v
                    fits_header[k] = fits_wcs_card_value(k, value)
                except (TypeError, ValueError):
                    pass
        return _write_fits_image(fits_data, fits_header), "application/fits", "fits"

    if fmt_l == "xisf":
        return _build_xisf_bytes(work, header), "application/octet-stream", "xisf"

    icc_bytes = get_icc_profile_bytes(icc_profile) if work.ndim == 3 else None
    extratags = (
        [(34675, "B", len(icc_bytes), icc_bytes, False)]
        if icc_bytes is not None and work.ndim == 3
        else None
    )

    if fmt_l == "tiff32":
        buf = io.BytesIO()
        tifffile.imwrite(
            buf,
            work.astype(np.float32),
            photometric="minisblack" if work.ndim == 2 else "rgb",
            extratags=extratags,
        )
        return buf.getvalue(), "image/tiff", "tiff"

    if fmt_l == "tiff16":
        buf = io.BytesIO()
        u16 = np.clip(work * 65535.0 + 0.5, 0, 65535).astype(np.uint16)
        tifffile.imwrite(
            buf,
            u16,
            photometric="minisblack" if work.ndim == 2 else "rgb",
            extratags=extratags,
        )
        return buf.getvalue(), "image/tiff", "tiff"

    if stf_enabled and stf_params is not None:
        from backend.engine.stf import apply_stf_params

        work = apply_stf_params(work, stf_params)

    u8 = np.clip(work * 255.0 + 0.5, 0, 255).astype(np.uint8)
    mode = "L" if u8.ndim == 2 else "RGB"
    buf = io.BytesIO()
    pil_kwargs: dict[str, Any] = {}
    if icc_bytes is not None and u8.ndim == 3:
        pil_kwargs["icc_profile"] = icc_bytes

    if fmt_l in ("jpg", "jpeg"):
        Image.fromarray(u8, mode=mode).convert("RGB").save(buf, format="JPEG", quality=95, **pil_kwargs)
        return buf.getvalue(), "image/jpeg", "jpg"

    Image.fromarray(u8, mode=mode).save(buf, format="PNG", **pil_kwargs)
    return buf.getvalue(), "image/png", "png"


def generate_synthetic_nebula(width: int = 960, height: int = 640, seed: int = 42) -> tuple[np.ndarray, dict[str, Any]]:
    """Generate a realistic linear 32-bit deep-sky emission nebula frame with gradient, stars, and noise."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = (xx - width * 0.5) / (width * 0.5)
    ny = (yy - height * 0.5) / (height * 0.5)

    # Diagonal skyglow gradient + slight green excess + vignetting
    grad_base = 0.014 + 0.012 * (0.55 * nx + 0.45 * ny + 1.0)
    vignette = 1.0 - 0.18 * (nx * nx + ny * ny)
    bg_r = grad_base * 0.96 * vignette
    bg_g = grad_base * 1.18 * vignette
    bg_b = grad_base * 0.90 * vignette

    # Multi-lobe emission nebula (Ha red/pink outer + OIII cyan-blue core + dark dust lane)
    r1 = ((nx + 0.08) / 0.42) ** 2 + ((ny + 0.03) / 0.34) ** 2
    r2 = ((nx - 0.22) / 0.26) ** 2 + ((ny - 0.14) / 0.22) ** 2
    r_core = ((nx + 0.04) / 0.16) ** 2 + ((ny + 0.02) / 0.14) ** 2

    # Smooth organic filaments via multi-frequency trig + Gaussian blur
    turb = (
        0.55
        + 0.25 * np.sin(5.2 * nx + 2.1 * ny)
        + 0.20 * np.cos(8.7 * nx - 6.3 * ny)
    )
    dust_lane = 1.0 - 0.62 * np.exp(-((ny - 0.18 * nx + 0.05) / 0.065) ** 2) * np.exp(-r1 * 0.8)

    ha_signal = (0.14 * np.exp(-1.5 * r1) + 0.09 * np.exp(-2.1 * r2)) * turb * dust_lane
    oiii_signal = 0.18 * np.exp(-2.8 * r_core) * (0.7 + 0.3 * turb) * dust_lane

    img = np.zeros((height, width, 3), dtype=np.float32)
    img[..., 0] = bg_r + ha_signal * 1.05 + oiii_signal * 0.20
    img[..., 1] = bg_g + ha_signal * 0.22 + oiii_signal * 0.82
    img[..., 2] = bg_b + ha_signal * 0.32 + oiii_signal * 0.96

    # ~220 Moffat-profile stars with realistic B-V color temperatures
    star_colors = np.array(
        [
            [0.72, 0.84, 1.00],  # O/B blue-white
            [0.98, 0.97, 0.95],  # A/F white
            [1.00, 0.90, 0.72],  # G yellow
            [1.00, 0.70, 0.46],  # K/M orange-red
        ],
        dtype=np.float32,
    )
    n_stars = 220
    sx = rng.uniform(16, width - 16, n_stars)
    sy = rng.uniform(16, height - 16, n_stars)
    fluxes = rng.pareto(1.8, n_stars) * 0.05 + 0.015
    fluxes = np.clip(fluxes, 0.015, 1.2)
    alphas = rng.uniform(1.8, 3.0, n_stars)
    c_idx = rng.integers(0, len(star_colors), n_stars)

    for i in range(n_stars):
        cx, cy = sx[i], sy[i]
        rad = int(min(22, max(8, 6 + 6 * fluxes[i])))
        x0, x1 = max(0, int(cx) - rad), min(width, int(cx) + rad + 1)
        y0, y1 = max(0, int(cy) - rad), min(height, int(cy) + rad + 1)
        dx = xx[y0:y1, x0:x1] - cx
        dy = yy[y0:y1, x0:x1] - cy
        prof = fluxes[i] * np.power(1.0 + (dx * dx + dy * dy) / (alphas[i] ** 2), -2.4)
        col = star_colors[c_idx[i]]
        img[y0:y1, x0:x1, 0] += prof * col[0]
        img[y0:y1, x0:x1, 1] += prof * col[1]
        img[y0:y1, x0:x1, 2] += prof * col[2]

    # Read noise + shot noise + sparse hot pixels
    noise_sigma = 0.0022
    img += rng.normal(0.0, noise_sigma, size=img.shape).astype(np.float32)
    hy = rng.integers(0, height, 40)
    hx = rng.integers(0, width, 40)
    img[hy, hx, rng.integers(0, 3, 40)] = rng.uniform(0.6, 0.98, 40)

    from backend.engine.astrometry import build_tan_wcs_header

    header = {
        "OBJECT": "M42",
        "INSTRUME": "AstroLab Virtual OSC",
        "FILTER": "UV/IR Cut",
        "EXPTIME": "300.0",
        "BITPIX": "-32",
    }
    header.update(build_tan_wcs_header(width, height, 83.8221, -5.3911, 2.4, 0.0))
    return np.clip(img, 0.0, 1.0).astype(np.float32), header


def generate_synthetic_stack_dataset(
    width: int = 512,
    height: int = 384,
    n_lights: int = 5,
    seed: int = 7,
) -> dict[str, Any]:
    """Generate synthetic Light/Dark/Flat/Bias frames with shifts, rotation, and a satellite trail."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = (xx - width * 0.5) / (width * 0.5)
    ny = (yy - height * 0.5) / (height * 0.5)

    # True sky signal (clean reference nebula + 90 stars)
    base = np.full((height, width, 3), 0.020, dtype=np.float32)
    r_neb = ((nx) / 0.38) ** 2 + ((ny) / 0.30) ** 2
    neb = 0.16 * np.exp(-2.2 * r_neb)
    base[..., 0] += neb * 0.95
    base[..., 1] += neb * 0.45
    base[..., 2] += neb * 0.75

    n_stars = 90
    sx = rng.uniform(28, width - 28, n_stars)
    sy = rng.uniform(28, height - 28, n_stars)
    fluxes = np.clip(rng.pareto(1.9, n_stars) * 0.08 + 0.03, 0.03, 1.1)
    for i in range(n_stars):
        cx, cy = sx[i], sy[i]
        rad = 10
        x0, x1 = max(0, int(cx) - rad), min(width, int(cx) + rad + 1)
        y0, y1 = max(0, int(cy) - rad), min(height, int(cy) + rad + 1)
        dx = xx[y0:y1, x0:x1] - cx
        dy = yy[y0:y1, x0:x1] - cy
        prof = fluxes[i] * np.exp(-(dx * dx + dy * dy) / (2.0 * 1.6 ** 2))
        base[y0:y1, x0:x1, :] += prof[..., np.newaxis]

    # Instrumental signatures: bias pedestal, dark current + hot pixels, flat vignetting
    bias_pattern = 0.015 + 0.002 * np.sin(xx * 0.04)
    dark_current = np.full((height, width, 3), 0.008, dtype=np.float32)
    hot_y = rng.integers(5, height - 5, 30)
    hot_x = rng.integers(5, width - 5, 30)
    dark_current[hot_y, hot_x, :] += 0.45

    flat_field = np.clip(1.0 - 0.28 * (nx * nx + ny * ny), 0.55, 1.0)[..., np.newaxis].astype(np.float32)

    biases = [
        np.clip(bias_pattern[..., np.newaxis] + rng.normal(0, 0.0015, (height, width, 3)), 0, 1).astype(np.float32)
        for _ in range(3)
    ]
    darks = [
        np.clip(bias_pattern[..., np.newaxis] + dark_current + rng.normal(0, 0.0018, (height, width, 3)), 0, 1).astype(np.float32)
        for _ in range(3)
    ]
    flats = [
        np.clip(bias_pattern[..., np.newaxis] + 0.55 * flat_field + rng.normal(0, 0.002, (height, width, 3)), 0, 1).astype(np.float32)
        for _ in range(3)
    ]

    lights: list[tuple[str, np.ndarray, dict[str, float]]] = []
    shifts = [
        (0.0, 0.0, 0.0),
        (6.4, -4.2, 0.4),
        (-7.8, 5.5, -0.6),
        (4.1, 7.2, 0.8),
        (-5.3, -6.1, -0.5),
    ]
    for idx in range(n_lights):
        dx, dy, ang = shifts[idx % len(shifts)]
        m_inv = cv2.getRotationMatrix2D((width * 0.5, height * 0.5), ang, 1.0)
        m_inv[0, 2] += dx
        m_inv[1, 2] += dy
        warped = cv2.warpAffine(base, m_inv, (width, height), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        # Inject bright satellite trail on frame #3 (idx == 2)
        if idx == 2:
            cv2.line(warped, (20, 40), (width - 25, height - 35), (0.85, 0.88, 0.92), thickness=2)

        raw_light = (
            warped * flat_field
            + bias_pattern[..., np.newaxis]
            + dark_current
            + rng.normal(0, 0.0035, (height, width, 3))
        )
        lights.append(
            (
                f"Light_{idx + 1:02d}.fits",
                np.clip(raw_light, 0.0, 1.0).astype(np.float32),
                {"dx": dx, "dy": dy, "angle": ang},
            )
        )

    return {"lights": lights, "darks": darks, "flats": flats, "biases": biases}
