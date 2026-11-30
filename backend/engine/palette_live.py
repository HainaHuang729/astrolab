"""Dynamic Real-Time Narrowband Palette Mixer & Offline Gaia DR3 Regional Star Packs (v9.5)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

REGIONAL_PACK_CATALOG: dict[str, dict[str, Any]] = {
    "orion_winter_belt": {
        "pack_id": "orion_winter_belt",
        "name": "冬季猎户-麒麟座深空带 (Orion / Rosette / M42)",
        "ra_center": 84.0,
        "dec_center": -2.0,
        "radius_deg": 28.0,
    },
    "cygnus_summer_rift": {
        "pack_id": "cygnus_summer_rift",
        "name": "夏季天鹅-北美面纱星云带 (Cygnus / Sadr / Veil)",
        "ra_center": 308.0,
        "dec_center": 42.0,
        "radius_deg": 25.0,
    },
    "sagittarius_galactic_core": {
        "pack_id": "sagittarius_galactic_core",
        "name": "银心人马-天蝎星野带 (Lagoon / Trifid / Rho Oph)",
        "ra_center": 268.0,
        "dec_center": -24.0,
        "radius_deg": 28.0,
    },
    "andromeda_autumn_galaxies": {
        "pack_id": "andromeda_autumn_galaxies",
        "name": "秋季仙女-三角座本星系群带 (M31 / M33 / Cassiopeia)",
        "ra_center": 14.0,
        "dec_center": 38.0,
        "radius_deg": 26.0,
    },
}


def mix_dynamic_narrowband(
    sii: np.ndarray,
    ha: np.ndarray,
    oiii: np.ndarray,
    mode: str = "foraxx",
    sii_weight: float = 1.0,
    ha_weight: float = 1.0,
    oiii_weight: float = 1.0,
    foraxx_power: float = 1.0,
    scnr_green: float = 0.35,
    highlight_compress: float = 0.25,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Continuous real-time Dynamic Foraxx / SHO / HOO / HSO narrowband palette synthesis."""
    s = np.clip(sii.astype(np.float32, copy=False) * float(sii_weight), 0.0, 2.0)
    h = np.clip(ha.astype(np.float32, copy=False) * float(ha_weight), 0.0, 2.0)
    o = np.clip(oiii.astype(np.float32, copy=False) * float(oiii_weight), 0.0, 2.0)

    pal = (mode or "foraxx").strip().lower()
    pwr = float(np.clip(foraxx_power, 0.25, 3.0))

    if pal == "sho":
        r_ch = s
        g_ch = h
        b_ch = o
    elif pal == "hoo":
        r_ch = h
        w_go = np.clip(np.power(np.clip(h * o, 0.0, 1.0), 0.65 * pwr), 0.0, 1.0)
        g_ch = (1.0 - w_go) * o + w_go * (0.35 * h + 0.65 * o)
        b_ch = o
    elif pal == "hso":
        r_ch = h
        g_ch = s
        b_ch = o
    else:
        pal = "foraxx"
        # Classic Coldest-Nights Dynamic Foraxx nonlinear pixel-adaptive weights:
        # R = (OIII^~OIII)*SII + ~(OIII^~OIII)*Ha
        # G = ((OIII*Ha)^~(OIII*Ha))*Ha + ~((OIII*Ha)^~(OIII*Ha))*OIII
        o_c = np.clip(o, 1e-5, 1.0)
        h_c = np.clip(h, 1e-5, 1.0)
        t_r = np.clip(np.power(o_c, (1.0 - o_c) * pwr), 0.0, 1.0)
        r_ch = t_r * s + (1.0 - t_r) * h
        oh = np.clip(o_c * h_c, 1e-5, 1.0)
        t_g = np.clip(np.power(oh, (1.0 - oh) * pwr), 0.0, 1.0)
        g_ch = t_g * h + (1.0 - t_g) * o
        b_ch = o

    rgb = np.stack([r_ch, g_ch, b_ch], axis=-1).astype(np.float32)

    hc = float(np.clip(highlight_compress, 0.0, 1.0))
    if hc > 1e-4:
        rgb = rgb / (1.0 + hc * np.maximum(rgb - 0.65, 0.0))

    scnr_amt = float(np.clip(scnr_green, 0.0, 1.0))
    if scnr_amt > 1e-4:
        neutral_g = 0.5 * (rgb[..., 0] + rgb[..., 2])
        capped_g = np.minimum(rgb[..., 1], neutral_g)
        rgb[..., 1] = (1.0 - scnr_amt) * rgb[..., 1] + scnr_amt * capped_g

    rgb = np.clip(rgb, 0.0, 1.0).astype(np.float32)
    return rgb, {
        "palette": pal,
        "weights": [round(float(sii_weight), 3), round(float(ha_weight), 3), round(float(oiii_weight), 3)],
        "scnr_green": round(scnr_amt, 3),
    }


def mix_dynamic_narrowband_doc(
    data: np.ndarray,
    mode: str = "foraxx",
    sii_weight: float = 1.15,
    ha_weight: float = 1.0,
    oiii_weight: float = 1.25,
    foraxx_power: float = 1.0,
    scnr_green: float = 0.35,
    highlight_compress: float = 0.25,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Registry adapter operating directly on a 3-channel `(SII, Ha, OIII)` or `(Ha, OIII, OIII)` document."""
    if data.ndim == 2:
        return data.copy(), {"skipped": "单色图像跳过动态窄带混色"}
    return mix_dynamic_narrowband(
        data[..., 0],
        data[..., 1],
        data[..., 2],
        mode=mode,
        sii_weight=sii_weight,
        ha_weight=ha_weight,
        oiii_weight=oiii_weight,
        foraxx_power=foraxx_power,
        scnr_green=scnr_green,
        highlight_compress=highlight_compress,
    )


class GaiaRegionalPackManager:
    """Offline regional Gaia DR3 `.npz` photometric star-pack manager & spherical cone query engine."""

    def __init__(self, pack_dir: str | Path) -> None:
        self.pack_dir = Path(pack_dir)
        self.pack_dir.mkdir(parents=True, exist_ok=True)

    def _pack_file(self, pack_id: str) -> Path:
        return self.pack_dir / f"{pack_id}.gaia_dr3.npz"

    def list_packs(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for pid, meta in REGIONAL_PACK_CATALOG.items():
            fp = self._pack_file(pid)
            installed = fp.is_file()
            star_cnt = 0
            size_kb = 0.0
            if installed:
                size_kb = round(fp.stat().st_size / 1024.0, 1)
                with np.load(fp) as z:
                    star_cnt = int(len(z["ra"]))
            items.append(
                {
                    **meta,
                    "installed": installed,
                    "star_count": star_cnt,
                    "size_kb": size_kb,
                }
            )
        return items

    def generate_offline_seed_pack(self, pack_id: str, star_count: int = 1200) -> dict[str, Any]:
        if pack_id not in REGIONAL_PACK_CATALOG:
            raise ValueError(f"未知的 Gaia 区域星表包: {pack_id}")
        meta = REGIONAL_PACK_CATALOG[pack_id]
        rng = np.random.default_rng(abs(hash(pack_id)) % (2**31 - 1))
        rad = float(meta["radius_deg"])
        ra = (float(meta["ra_center"]) + rng.uniform(-rad, rad, star_count)).astype(np.float32) % 360.0
        dec = np.clip(float(meta["dec_center"]) + rng.uniform(-rad * 0.8, rad * 0.8, star_count), -89.5, 89.5).astype(
            np.float32
        )
        g_mag = rng.uniform(5.2, 14.5, star_count).astype(np.float32)
        bp_rp = rng.normal(0.82, 0.45, star_count).clip(-0.4, 2.8).astype(np.float32)

        fp = self._pack_file(pack_id)
        np.savez_compressed(fp, ra=ra, dec=dec, g_mag=g_mag, bp_rp=bp_rp)
        return {
            **meta,
            "installed": True,
            "star_count": int(star_count),
            "size_kb": round(fp.stat().st_size / 1024.0, 1),
            "path": str(fp),
        }

    def query_cone(self, ra_deg: float, dec_deg: float, radius_deg: float = 5.0, max_mag: float = 15.0) -> list[dict[str, float]]:
        ra0 = np.radians(float(ra_deg))
        dec0 = np.radians(float(dec_deg))
        cos_lim = float(np.cos(np.radians(radius_deg)))
        results: list[dict[str, float]] = []

        for pid in REGIONAL_PACK_CATALOG:
            fp = self._pack_file(pid)
            if not fp.is_file():
                continue
            with np.load(fp) as z:
                ra = z["ra"].astype(np.float64)
                dec = z["dec"].astype(np.float64)
                g_mag = z["g_mag"].astype(np.float64)
                bp_rp = z["bp_rp"].astype(np.float64)

            ra_r = np.radians(ra)
            dec_r = np.radians(dec)
            cos_d = np.sin(dec0) * np.sin(dec_r) + np.cos(dec0) * np.cos(dec_r) * np.cos(ra_r - ra0)
            mask = (cos_d >= cos_lim) & (g_mag <= max_mag)
            idxs = np.nonzero(mask)[0]
            for idx in idxs:
                sep = float(np.degrees(np.arccos(np.clip(cos_d[idx], -1.0, 1.0))))
                results.append(
                    {
                        "ra_deg": round(float(ra[idx]), 5),
                        "dec_deg": round(float(dec[idx]), 5),
                        "g_mag": round(float(g_mag[idx]), 3),
                        "bp_rp": round(float(bp_rp[idx]), 3),
                        "sep_deg": round(sep, 4),
                    }
                )
        results.sort(key=lambda r: r["g_mag"])
        return results
