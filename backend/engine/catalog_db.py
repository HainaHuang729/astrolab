"""Offline SQLite + spatial B-Tree indexed star & DSO catalog + custom CSV importer for AstroLab v7.0."""

from __future__ import annotations

import csv
import io
import math
import sqlite3
from pathlib import Path
from typing import Any

import os

def _resolve_default_catalog_db() -> Path:
    user_dir = os.environ.get("ASTROLAB_USER_DATA_DIR")
    if user_dir:
        return Path(user_dir).expanduser().resolve() / "data" / "catalog.sqlite"
    repo_data = Path(__file__).resolve().parents[2] / "data"
    if os.access(repo_data if repo_data.exists() else repo_data.parent, os.W_OK):
        return repo_data / "catalog.sqlite"
    return (Path.home() / "Library" / "Application Support" / "AstroLab" / "data" / "catalog.sqlite")

DEFAULT_CATALOG_DB = _resolve_default_catalog_db()


def _ang_sep_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    r1, d1, r2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    cos_a = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2)
    return math.degrees(math.acos(max(-1.0, min(1.0, cos_a))))


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path is not None else DEFAULT_CATALOG_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_catalog_db(db_path: Path | None = None) -> Path:
    """Ensure SQLite catalog schema exists, spatial indexes are built, and built-in data is seeded."""
    path = Path(db_path) if db_path is not None else DEFAULT_CATALOG_DB
    conn = _connect(path)
    try:
        conn.executescript(
            """
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS stars (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                ra_deg REAL NOT NULL,
                dec_deg REAL NOT NULL,
                mag REAL DEFAULT 10.0,
                bv REAL DEFAULT 0.5,
                spectral_type TEXT DEFAULT '',
                source TEXT DEFAULT 'builtin',
                UNIQUE(name, source)
            );
            CREATE TABLE IF NOT EXISTS dso (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                oid TEXT NOT NULL,
                catalog TEXT NOT NULL,
                cn_name TEXT DEFAULT '',
                ra_deg REAL NOT NULL,
                dec_deg REAL NOT NULL,
                major_arcmin REAL DEFAULT 10.0,
                minor_arcmin REAL DEFAULT 10.0,
                pa_deg REAL DEFAULT 0.0,
                mag REAL DEFAULT 99.0,
                obj_type TEXT DEFAULT '',
                UNIQUE(oid, catalog)
            );
            CREATE INDEX IF NOT EXISTS idx_stars_dec_ra ON stars(dec_deg, ra_deg, mag);
            CREATE INDEX IF NOT EXISTS idx_dso_dec_ra ON dso(dec_deg, ra_deg);
            """
        )

        star_cnt = conn.execute("SELECT COUNT(*) FROM stars").fetchone()[0]
        dso_cnt = conn.execute("SELECT COUNT(*) FROM dso").fetchone()[0]

        if star_cnt == 0 or dso_cnt == 0:
            from backend.engine.catalogs import ALL_DSO, PHOTOMETRIC_STARS

            if star_cnt == 0:
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO stars (name, ra_deg, dec_deg, mag, bv, spectral_type, source)
                    VALUES (?, ?, ?, ?, ?, ?, 'builtin')
                    """,
                    PHOTOMETRIC_STARS,
                )
            if dso_cnt == 0:
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO dso
                    (oid, catalog, cn_name, ra_deg, dec_deg, major_arcmin, minor_arcmin, pa_deg, mag, obj_type)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    ALL_DSO,
                )
        conn.commit()
    finally:
        conn.close()
    return path


def get_catalog_db_stats(db_path: Path | None = None) -> dict[str, Any]:
    """Return SQLite catalog counts grouped by star source and DSO catalog."""
    path = ensure_catalog_db(db_path)
    conn = _connect(path)
    try:
        total_stars = int(conn.execute("SELECT COUNT(*) FROM stars").fetchone()[0])
        total_dso = int(conn.execute("SELECT COUNT(*) FROM dso").fetchone()[0])
        star_sources = {
            str(r["source"]): int(r["cnt"])
            for r in conn.execute("SELECT source, COUNT(*) AS cnt FROM stars GROUP BY source").fetchall()
        }
        dso_cats = {
            str(r["catalog"]): int(r["cnt"])
            for r in conn.execute("SELECT catalog, COUNT(*) AS cnt FROM dso GROUP BY catalog").fetchall()
        }
    finally:
        conn.close()

    size_kb = round(path.stat().st_size / 1024.0, 1) if path.exists() else 0.0
    return {
        "db_path": str(path),
        "size_kb": size_kb,
        "total_stars": total_stars,
        "total_dso": total_dso,
        "stars_by_source": star_sources,
        "dso_by_catalog": dso_cats,
    }


def query_stars_cone(
    ra_deg: float,
    dec_deg: float,
    radius_deg: float = 2.0,
    max_mag: float = 16.0,
    limit: int = 500,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Fast spatial B-Tree indexed cone query for stars around (ra_deg, dec_deg)."""
    path = ensure_catalog_db(db_path)
    ra_c = float(ra_deg) % 360.0
    dec_c = max(-90.0, min(90.0, float(dec_deg)))
    rad = max(0.01, min(90.0, float(radius_deg)))
    dec_lo = max(-90.0, dec_c - rad)
    dec_hi = min(90.0, dec_c + rad)

    conn = _connect(path)
    try:
        if abs(dec_c) + rad >= 85.0 or rad >= 60.0:
            rows = conn.execute(
                """
                SELECT name, ra_deg, dec_deg, mag, bv, spectral_type, source
                FROM stars
                WHERE dec_deg BETWEEN ? AND ? AND mag <= ?
                ORDER BY mag ASC
                LIMIT ?
                """,
                (dec_lo, dec_hi, float(max_mag), int(max(limit * 3, 200))),
            ).fetchall()
        else:
            cos_d = max(0.08, math.cos(math.radians(abs(dec_c))))
            d_ra = min(180.0, rad / cos_d + 0.25)
            ra_lo = ra_c - d_ra
            ra_hi = ra_c + d_ra
            if ra_lo < 0.0:
                rows = conn.execute(
                    """
                    SELECT name, ra_deg, dec_deg, mag, bv, spectral_type, source
                    FROM stars
                    WHERE dec_deg BETWEEN ? AND ?
                      AND (ra_deg >= ? OR ra_deg <= ?)
                      AND mag <= ?
                    ORDER BY mag ASC
                    LIMIT ?
                    """,
                    (dec_lo, dec_hi, ra_lo % 360.0, ra_hi, float(max_mag), int(max(limit * 3, 200))),
                ).fetchall()
            elif ra_hi >= 360.0:
                rows = conn.execute(
                    """
                    SELECT name, ra_deg, dec_deg, mag, bv, spectral_type, source
                    FROM stars
                    WHERE dec_deg BETWEEN ? AND ?
                      AND (ra_deg >= ? OR ra_deg <= ?)
                      AND mag <= ?
                    ORDER BY mag ASC
                    LIMIT ?
                    """,
                    (dec_lo, dec_hi, ra_lo, ra_hi % 360.0, float(max_mag), int(max(limit * 3, 200))),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT name, ra_deg, dec_deg, mag, bv, spectral_type, source
                    FROM stars
                    WHERE dec_deg BETWEEN ? AND ?
                      AND ra_deg BETWEEN ? AND ?
                      AND mag <= ?
                    ORDER BY mag ASC
                    LIMIT ?
                    """,
                    (dec_lo, dec_hi, ra_lo, ra_hi, float(max_mag), int(max(limit * 3, 200))),
                ).fetchall()
    finally:
        conn.close()

    out: list[dict[str, Any]] = []
    for r in rows:
        sep = _ang_sep_deg(ra_c, dec_c, float(r["ra_deg"]), float(r["dec_deg"]))
        if sep <= rad:
            out.append(
                {
                    "name": str(r["name"]),
                    "ra_deg": float(r["ra_deg"]),
                    "dec_deg": float(r["dec_deg"]),
                    "mag": float(r["mag"]),
                    "bv": float(r["bv"]),
                    "spectral_type": str(r["spectral_type"]),
                    "source": str(r["source"]),
                    "sep_deg": round(sep, 5),
                }
            )
            if len(out) >= limit:
                break
    return out


def query_dso_cone(
    ra_deg: float,
    dec_deg: float,
    radius_deg: float = 5.0,
    catalogs: list[str] | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Fast spatial B-Tree indexed cone query for DSO entries around (ra_deg, dec_deg)."""
    path = ensure_catalog_db(db_path)
    ra_c = float(ra_deg) % 360.0
    dec_c = max(-90.0, min(90.0, float(dec_deg)))
    rad = max(0.05, min(90.0, float(radius_deg)))
    dec_lo = max(-90.0, dec_c - rad)
    dec_hi = min(90.0, dec_c + rad)

    conn = _connect(path)
    try:
        rows = conn.execute(
            """
            SELECT oid, catalog, cn_name, ra_deg, dec_deg, major_arcmin, minor_arcmin, pa_deg, mag, obj_type
            FROM dso
            WHERE dec_deg BETWEEN ? AND ?
            ORDER BY mag ASC
            """,
            (dec_lo, dec_hi),
        ).fetchall()
    finally:
        conn.close()

    wanted = {c.strip().lower() for c in catalogs if c.strip()} if catalogs else None
    out: list[dict[str, Any]] = []
    for r in rows:
        cat = str(r["catalog"]).lower()
        if wanted is not None and "all" not in wanted and cat not in wanted:
            continue
        sep = _ang_sep_deg(ra_c, dec_c, float(r["ra_deg"]), float(r["dec_deg"]))
        if sep <= rad:
            out.append(
                {
                    "id": str(r["oid"]),
                    "catalog": str(r["catalog"]),
                    "cn_name": str(r["cn_name"]),
                    "ra_deg": float(r["ra_deg"]),
                    "dec_deg": float(r["dec_deg"]),
                    "major_arcmin": float(r["major_arcmin"]),
                    "minor_arcmin": float(r["minor_arcmin"]),
                    "pa_deg": float(r["pa_deg"]),
                    "mag": float(r["mag"]),
                    "type": str(r["obj_type"]),
                    "sep_deg": round(sep, 5),
                }
            )
    return out


def list_bright_stars(
    limit: int = 400,
    db_path: Path | None = None,
) -> list[tuple[str, float, float, float, float, str]]:
    """Return brightest stars across builtin, Gaia, and custom imports for Quad-Hash indexing."""
    path = ensure_catalog_db(db_path)
    conn = _connect(path)
    try:
        rows = conn.execute(
            """
            SELECT name, ra_deg, dec_deg, mag, bv, spectral_type
            FROM stars
            ORDER BY mag ASC
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()
    finally:
        conn.close()
    return [
        (
            str(r["name"]),
            float(r["ra_deg"]),
            float(r["dec_deg"]),
            float(r["mag"]),
            float(r["bv"]),
            str(r["spectral_type"]),
        )
        for r in rows
    ]


def upsert_gaia_stars(stars: list[dict[str, Any]], db_path: Path | None = None) -> int:
    """Persist online Gaia DR3 cone stars into local SQLite for offline reuse."""
    if not stars:
        return 0
    path = ensure_catalog_db(db_path)
    conn = _connect(path)
    rows = []
    for s in stars:
        try:
            ra = float(s["ra_deg"]) % 360.0
            dec = float(s["dec_deg"])
            if not (math.isfinite(ra) and math.isfinite(dec) and -90.0 <= dec <= 90.0):
                continue
            rows.append(
                (
                    str(s.get("name") or f"Gaia_{ra:.4f}_{dec:.4f}"),
                    ra,
                    dec,
                    float(s.get("mag", 11.0)),
                    float(s.get("bv", 0.5)),
                    str(s.get("spectral_type", "")),
                    "gaia_dr3",
                )
            )
        except Exception:
            continue
    try:
        conn.executemany(
            """
            INSERT OR REPLACE INTO stars (name, ra_deg, dec_deg, mag, bv, spectral_type, source)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
    finally:
        conn.close()
    return len(rows)


def _pick_col(row_lower: dict[str, str], aliases: tuple[str, ...]) -> str | None:
    for a in aliases:
        if a in row_lower and row_lower[a] not in ("", None):
            return row_lower[a].strip()
    return None


def import_custom_csv(
    csv_text: str,
    catalog_name: str = "custom",
    kind: str = "stars",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Import a user CSV star or DSO catalog into local SQLite with coordinate validation."""
    cat = (catalog_name or "custom").strip() or "custom"
    k_norm = (kind or "stars").strip().lower()
    if k_norm not in ("stars", "dso"):
        raise ValueError(f"不支持的星表类型: {kind} (应为 stars 或 dso)")

    text = csv_text.lstrip("\ufeff").strip()
    if not text:
        raise ValueError("CSV 内容为空")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("无法识别 CSV 表头，请提供带列名的逗号分隔文本")

    path = ensure_catalog_db(db_path)
    conn = _connect(path)
    imported = 0
    skipped = 0

    try:
        for idx, raw_row in enumerate(reader, start=1):
            row = {str(k).strip().lower(): (v if v is not None else "") for k, v in raw_row.items() if k is not None}
            ra_s = _pick_col(row, ("ra_deg", "ra", "ra_j2000", "raj2000"))
            dec_s = _pick_col(row, ("dec_deg", "dec", "dec_j2000", "dej2000"))
            if ra_s is None or dec_s is None:
                skipped += 1
                continue
            try:
                ra_f = float(ra_s) % 360.0
                dec_f = float(dec_s)
                if not (math.isfinite(ra_f) and math.isfinite(dec_f) and -90.0 <= dec_f <= 90.0):
                    skipped += 1
                    continue
            except ValueError:
                skipped += 1
                continue

            if k_norm == "stars":
                name = _pick_col(row, ("name", "id", "star", "oid", "source_id")) or f"{cat}_Star_{idx}"
                mag_s = _pick_col(row, ("mag", "gmag", "phot_g_mean_mag", "vmag"))
                bv_s = _pick_col(row, ("bv", "b_v"))
                bprp_s = _pick_col(row, ("bp_rp",))
                sp = _pick_col(row, ("spectral_type", "sp", "type")) or ""
                try:
                    mag_f = float(mag_s) if mag_s is not None else 10.0
                except ValueError:
                    mag_f = 10.0
                if bv_s is not None:
                    try:
                        bv_f = float(bv_s)
                    except ValueError:
                        bv_f = 0.5
                elif bprp_s is not None:
                    try:
                        bv_f = float(bprp_s) * 0.78 - 0.12
                    except ValueError:
                        bv_f = 0.5
                else:
                    bv_f = 0.5

                conn.execute(
                    """
                    INSERT OR REPLACE INTO stars (name, ra_deg, dec_deg, mag, bv, spectral_type, source)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (name, ra_f, dec_f, mag_f, bv_f, sp, cat),
                )
                imported += 1
            else:
                oid = _pick_col(row, ("id", "oid", "name", "designation")) or f"{cat}_DSO_{idx}"
                cn = _pick_col(row, ("cn_name", "common_name", "desc", "label")) or oid
                maj_s = _pick_col(row, ("major_arcmin", "major", "size", "diam"))
                min_s = _pick_col(row, ("minor_arcmin", "minor"))
                pa_s = _pick_col(row, ("pa_deg", "pa"))
                mag_s = _pick_col(row, ("mag", "vmag"))
                otype = _pick_col(row, ("type", "obj_type", "otype")) or "自定义天体"
                try:
                    maj_f = max(1.0, float(maj_s)) if maj_s is not None else 12.0
                except ValueError:
                    maj_f = 12.0
                try:
                    min_f = max(1.0, float(min_s)) if min_s is not None else maj_f
                except ValueError:
                    min_f = maj_f
                try:
                    pa_f = float(pa_s) if pa_s is not None else 0.0
                except ValueError:
                    pa_f = 0.0
                try:
                    mag_f = float(mag_s) if mag_s is not None else 12.0
                except ValueError:
                    mag_f = 12.0

                conn.execute(
                    """
                    INSERT OR REPLACE INTO dso
                    (oid, catalog, cn_name, ra_deg, dec_deg, major_arcmin, minor_arcmin, pa_deg, mag, obj_type)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (oid, cat, cn, ra_f, dec_f, maj_f, min_f, pa_f, mag_f, otype),
                )
                imported += 1

        conn.commit()
    finally:
        conn.close()

    return {
        "imported": imported,
        "skipped": skipped,
        "kind": k_norm,
        "catalog_name": cat,
        "stats": get_catalog_db_stats(path),
    }


def clear_custom_catalog(catalog_name: str = "custom", db_path: Path | None = None) -> dict[str, Any]:
    """Delete user-imported entries matching catalog_name (never touches built-in catalogs)."""
    cat = (catalog_name or "custom").strip() or "custom"
    if cat.lower() in ("builtin", "messier", "caldwell_ngc", "sharpless", "barnard"):
        raise ValueError(f"禁止删除内置基础星表: {cat}")
    path = ensure_catalog_db(db_path)
    conn = _connect(path)
    try:
        cur_s = conn.execute("DELETE FROM stars WHERE source = ?", (cat,))
        cur_d = conn.execute("DELETE FROM dso WHERE catalog = ?", (cat,))
        deleted_stars = cur_s.rowcount
        deleted_dso = cur_d.rowcount
        conn.commit()
    finally:
        conn.close()
    return {
        "catalog_name": cat,
        "deleted_stars": int(deleted_stars),
        "deleted_dso": int(deleted_dso),
        "stats": get_catalog_db_stats(path),
    }
