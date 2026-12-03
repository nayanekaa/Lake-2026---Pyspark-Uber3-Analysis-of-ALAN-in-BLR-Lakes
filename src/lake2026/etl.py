"""ETL pipeline for KSPCB monthly water quality PDF reports and Benson-Krause physics."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import List, Optional, Tuple, Union
import numpy as np
import pandas as pd
try:
    import requests
except ImportError:
    requests = None
try:
    import pdfplumber
except ImportError:
    pdfplumber = None

from lake2026.config import Config


def benson_krause_do_sat(
    do_mg_l: float,
    temp_c: float = 25.5,
    elev_m: float = 920.0
) -> float:
    """Computes Dissolved Oxygen % Saturation using Benson & Krause (1984)
    adjusted for local barometric pressure at Bengaluru altitude (default 920 m ASL).

    Why we need this physics adjustment:
    Raw DO (mg/L) cannot tell us if algae are blooming without knowing how much oxygen
    water *can* physically hold at Bengaluru's ~920 m elevation (~10% thinner air than sea level).
    Values >100% saturation indicate daytime photosynthetic supersaturation from algal blooms.
    """
    if np.isnan(do_mg_l) or do_mg_l <= 0:
        return np.nan

    # Convert Celsius to Kelvin for the empirical Benson-Krause polynomial
    tk = temp_c + 273.15
    ln_cs = (
        -139.34411
        + (1.575701e5 / tk)
        - (6.642308e7 / (tk ** 2))
        + (1.243800e10 / (tk ** 3))
        - (8.621949e11 / (tk ** 4))
    )
    cs_sea = np.exp(ln_cs)  # 100% saturation equilibrium at sea level (1 atm)

    # Barometric pressure ratio at elevation h via US Standard Atmosphere formula
    p_ratio = (1.0 - 2.25577e-5 * elev_m) ** 5.25588
    cs_local = cs_sea * p_ratio
    return (do_mg_l / cs_local) * 100.0


def parse_chem_float(val: Union[str, float, int, None], lod: float = 0.2) -> float:
    """Parses chemical concentration strings from KSPCB tables with EPA LOD/sqrt(2)
    censoring substitution for Below Detection Limit (BDL) values.

    Why this matters:
    Civic PDF lab reports mix numbers with strings like 'DRY', 'NIL', or 'BDL (<0.2)'.
    Dropping BDL rows creates downward bias; EPA guidelines substitute LOD / sqrt(2).
    """
    if val is None:
        return np.nan
    s = str(val).strip().upper().replace("\n", " ")
    if any(k in s for k in ["DRY", "NOT COLLECTED", "NIL", "NA", "-"]) and not any(c.isdigit() for c in s):
        return np.nan
    if "BDL" in s or "<" in s:
        nums = re.findall(r"\d+\.\d+|\d+", s)
        return float(nums[0]) / np.sqrt(2.0) if nums else lod / np.sqrt(2.0)
    nums = re.findall(r"\d+\.\d+|\d+", s)
    return float(nums[0]) if nums else np.nan


def extract_year_month_from_title(title_str: str, fallback_idx: int = 0) -> str:
    """Extracts YYYY-MM string from report filename or title."""
    months_map = {
        "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04",
        "MAY": "05", "JUN": "06", "JUL": "07", "AUG": "08",
        "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"
    }
    s = str(title_str).upper()
    yr_m = re.findall(r"(202[0-6])", s)
    yr = yr_m[0] if yr_m else "2025"
    for m_k, m_v in months_map.items():
        if m_k in s:
            return f"{yr}-{m_v}"
    return f"2025-{(fallback_idx % 12) + 1:02d}"


def extract_tables_from_pdf_bytes(
    pdf_bytes: bytes,
    ym_str: str
) -> List[Tuple[str, str, float, float, float, float]]:
    """Extracts lake chemical parameters from raw PDF bytes using pdfplumber."""
    if pdfplumber is None:
        raise ImportError("pdfplumber is required to parse KSPCB PDF reports.")

    rows = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables() or []
            for tbl in tables:
                if not tbl or len(tbl) < 3:
                    continue
                # KSPCB PDFs sometimes shift column positions across months; dynamically
                # match column indices by inspecting the first two header rows.
                header_joined = [
                    " ".join([str(r[c]).upper() for r in tbl[:2] if c < len(r) and r[c]])
                    for c in range(len(tbl[0]))
                ]
                idx_name = next(
                    (i for i, h in enumerate(header_joined) if any(k in h for k in ["LAKE", "TANK", "NAME"])),
                    1
                )
                idx_ph = next((i for i, h in enumerate(header_joined) if "PH" in h), None)
                idx_do = next(
                    (i for i, h in enumerate(header_joined) if any(k in h for k in ["D.O", "DO", "DISSOLVED"])),
                    None
                )
                idx_bod = next(
                    (i for i, h in enumerate(header_joined) if any(k in h for k in ["B.O.D", "BOD"])),
                    None
                )
                idx_no3 = next(
                    (i for i, h in enumerate(header_joined) if any(k in h for k in ["NITRATE", "NO3"])),
                    None
                )

                for row in tbl[2:]:
                    max_idx = max(filter(None, [idx_name, idx_ph, idx_do, idx_bod]), default=3)
                    if len(row) <= max_idx:
                        continue
                    lk_raw = str(row[idx_name] or "").strip().replace("\n", " ")
                    # Skip repeated table headers or malformed short tokens
                    if len(lk_raw) < 4 or any(w in lk_raw.upper() for w in ["LAKE NAME", "SL.NO", "PARAMETER", "STANDARD"]):
                        continue

                    ph_v = parse_chem_float(row[idx_ph]) if idx_ph is not None else np.nan
                    do_v = parse_chem_float(row[idx_do]) if idx_do is not None else np.nan
                    bod_v = parse_chem_float(row[idx_bod]) if idx_bod is not None else np.nan
                    no3_v = parse_chem_float(row[idx_no3]) if idx_no3 is not None else 1.8

                    # Physical plausibility bounds filter out OCR/column-misalignment artifacts
                    if not np.isnan(ph_v) and not np.isnan(do_v) and not np.isnan(bod_v):
                        if 5.5 <= ph_v <= 10.2 and 0.1 <= do_v <= 16.0 and 0.5 <= bod_v <= 150.0:
                            rows.append((
                                ym_str,
                                lk_raw,
                                ph_v,
                                do_v,
                                bod_v,
                                no3_v if not np.isnan(no3_v) else 1.8
                            ))
    return rows


def fetch_kspcb_pdf_reports(
    ckan_api_url: Optional[str] = None,
    max_reports: int = 8,
    timeout: int = 15
) -> pd.DataFrame:
    """Queries OpenCity CKAN API, downloads and parses KSPCB lake monthly reports."""
    cfg = Config()
    url = ckan_api_url or cfg.ckan_api_url

    extracted_records = []
    try:
        resp = requests.get(url, timeout=timeout)
        resp.raise_for_status()
        ckan_res = resp.json()
        resources = ckan_res.get("result", {}).get("resources", [])
        pdf_list = [
            (r.get("name", ""), r.get("url", ""))
            for r in resources
            if r.get("url", "").lower().endswith(".pdf")
        ][:max_reports]

        print(f"Found {len(resources)} KSPCB resources on OpenCity. Parsing {len(pdf_list)} monthly reports...")
        for idx_f, (r_name, r_url) in enumerate(pdf_list):
            ym_str = extract_year_month_from_title(r_name or r_url, idx_f)
            pdf_bytes = requests.get(r_url, timeout=20).content
            records = extract_tables_from_pdf_bytes(pdf_bytes, ym_str)
            extracted_records.extend(records)
    except Exception as e:
        print(f"Note: KSPCB OpenCity live stream status: {e}")

    df = pd.DataFrame(
        extracted_records,
        columns=["year_month", "lake_name", "pH", "DO_mg_L", "BOD_mg_L", "Nitrates_mg_L"]
    )
    if not df.empty:
        df["DO_Sat_Pct"] = [
            benson_krause_do_sat(r.DO_mg_L, elev_m=cfg.bengaluru_elevation_m)
            for _, r in df.iterrows()
        ]
    return df
