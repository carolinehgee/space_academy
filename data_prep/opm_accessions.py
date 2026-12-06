"""Load and clean OPM Federal Workforce Data (FWD) accessions files from local disk.

Reads new-layout data.opm.gov monthly files, e.g. accessions_202610_1_2026-12-08.txt
(pipe-delimited, 68 snake_case columns).

Key behaviours:
  * Monthly files OVERLAP: a later file re-sends some earlier-dated actions. There is no
    employee ID, so rows are de-duplicated by full-row hash using the MAX multiplicity
    seen in any one file (not the sum). Slight undercount is possible if two genuinely
    identical actions exist in different files.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

NEW_HIRE_CODES = {"AC", "AD", "AE"}      # competitive, excepted, SES new hires
TRANSFER_CODES = {"AA", "AB"}            # individual / mass transfers in

# (department_code, yyyymm) -> note.  Edit as OPM releases updates.
KNOWN_ISSUES = {
    ("DOD", "202609"): "OPM banner: DoD component submissions for Sept 2026 incomplete",
    ("DOD", "202610"): "OPM banner: DoD processing change still affecting submissions",
}

KEEP = [
    "accession_category_code", "department", "department_code", "agency",
    "agency_code", "agency_subelement", "agency_subelement_code", "education_level",
    "education_level_code", "length_of_service_years", "occupational_series",
    "occupational_series_code", "occupational_group", "pathways_group",
    "personnel_action_effective_date_yyyymm", "stem_occupation", "stem_occupation_type",
    "appointment_type", "appointment_type_code",
]


BACHELORS_OR_HIGHER = {
    "BACHELOR'S DEGREE", "POST-BACHELOR'S", "MASTER'S DEGREE", "POST-MASTER'S",
    "FIRST PROFESSIONAL", "POST-FIRST PROFESSIONAL", "DOCTORATE DEGREE", "POST-DOCTORATE",
    "SIXTH-YEAR DEGREE", "POST-SIXTH YEAR",
}
EARLY_CAREER_MAX_LOS = 1.0   # years of creditable federal service; filters out experienced/bulk-onboarded hires


# ----------------------------------------------------------------------------- reading
def _read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, sep="|", dtype=str, encoding="utf-8", encoding_errors="replace",
                       keep_default_na=False, na_values=[""])


def read_fwd_file(path: str | Path) -> pd.DataFrame:
    """One new-layout monthly file -> cleaned frame (with row hash for de-duplication)."""
    path = Path(path)
    raw = _read(path)
    missing = [c for c in KEEP if c not in raw.columns]
    if missing:
        raise ValueError(f"{path.name}: expected FWD columns missing: {missing}")
    h = pd.util.hash_pandas_object(raw.fillna("<NA>"), index=False)   # hash ALL columns
    df = raw[KEEP].copy()
    df["_hash"] = h.values
    m = re.search(r"accessions_(\d{6})", path.name)
    df["file_period"] = m.group(1) if m else None
    df["source_file"] = path.name
    return df


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    for c in KEEP:
        df[c] = df[c].astype("string").str.strip().str.upper()
    df = df.replace("REDACTED", pd.NA)
    ym = pd.to_numeric(df["personnel_action_effective_date_yyyymm"], errors="coerce")
    df["eff_month"] = ym.astype("Int64").astype("string")
    yr, mo = ym // 100, ym % 100
    df["fiscal_year"] = (yr + (mo >= 10).astype(int)).astype("Int64")
    df["is_new_hire"] = df["accession_category_code"].isin(NEW_HIRE_CODES)
    df["is_transfer_in"] = df["accession_category_code"].isin(TRANSFER_CODES)
    df["is_pathways"] = df["pathways_group"].notna()
    df["stem_flag"] = (df["stem_occupation"].map(
        lambda v: pd.NA if pd.isna(v) else ("STEM" if v == "STEM OCCUPATIONS" else "non-STEM"))
    ).fillna("unknown")
    return df


def load_accessions(data_dir: str | Path = "data"):
    """Read every accessions file under data/opm/accessions, de-duplicate, return (df, report dict)."""
    new_files = sorted((Path(data_dir) / "opm" / "accessions").glob("accessions_*.txt"))
    if not new_files:
        raise FileNotFoundError(f"No accessions files found under {Path(data_dir) / 'opm' / 'accessions'}")

    report: dict = {"new_files": [p.name for p in new_files]}
    df = pd.concat([read_fwd_file(p) for p in new_files], ignore_index=True)

    # --- cross-file de-duplication (max multiplicity per identical row) ----------------
    report["rows_new_before_dedup"] = len(df)
    counts = df.groupby(["_hash", "source_file"]).size().rename("c").reset_index()
    best = (counts.sort_values(["_hash", "c", "source_file"], ascending=[True, False, False])
                  .drop_duplicates("_hash")[["_hash", "source_file"]])
    df = df.merge(best, on=["_hash", "source_file"], how="inner")
    report["rows_new_after_dedup"] = len(df)
    report["rows_dropped_as_cross_file_duplicates"] = report["rows_new_before_dedup"] - report["rows_new_after_dedup"]

    df = _clean(df)
    report["total_rows"] = len(df)
    report["file_periods"] = sorted(set(df["file_period"].dropna()))
    return df.drop(columns=["_hash"]), report


# ----------------------------------------------------------------------------- space tagging
def load_org_map(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str).fillna("")


def tag_space(df: pd.DataFrame, org_map: pd.DataFrame) -> pd.DataFrame:
    """Add space_org / space_sector / space_tier using space_org_map.csv (first match wins)."""
    out = df.copy()
    for col in ("space_org", "space_sector", "space_tier"):
        out[col] = pd.NA
    for _, r in org_map.iterrows():
        mask = out[r.match_field].eq(r.match_value) & out["space_org"].isna()
        out.loc[mask, ["space_org", "space_sector", "space_tier"]] = [r.org_label, r.sector, r.tier]
    return out


def add_known_issue_flags(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["known_issue"] = [KNOWN_ISSUES.get((d, m)) for d, m in zip(out["department_code"], out["eff_month"])]
    return out


# ----------------------------------------------------------------------------- entry-level definitions
def entry_masks(df: pd.DataFrame) -> dict[str, pd.Series]:
    """Boolean masks, one per entry-level definition (all are proxies; OPM has no 'entry-level' flag)."""
    nh = df["is_new_hire"]
    los = pd.to_numeric(df["length_of_service_years"], errors="coerce")
    early = nh & (los <= EARLY_CAREER_MAX_LOS)
    return {
        "all_new_hires": nh,
        "early_career_new_hires": early,
        "early_career_bachelors_plus": early & df["education_level"].isin(BACHELORS_OR_HIGHER),
        "pathways_flagged": df["is_pathways"],
        "transfers_in": df["is_transfer_in"],
    }


def summarize_space(df: pd.DataFrame, tiers=("core", "combatant_command"), data_range_note=True) -> pd.DataFrame:
    """Counts by fiscal_year x org x tier x definition x stem_flag, with coverage columns."""
    d = add_known_issue_flags(df[df["space_tier"].isin(tiers)])
    rows = []
    for name, mask in entry_masks(d).items():
        g = (d[mask].groupby(["fiscal_year", "space_org", "space_sector", "space_tier", "stem_flag"], dropna=False)
                    .size().rename("value").reset_index())
        g["definition"] = name
        rows.append(g)
    out = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    if len(out):
        out["known_issue_months"] = out["fiscal_year"].map(_issue_months_by_fy(d))
    return out


def _issue_months_by_fy(d: pd.DataFrame) -> dict:
    iss = d[d["known_issue"].notna()]
    return {fy: ", ".join(sorted(set(g["eff_month"]))) for fy, g in iss.groupby("fiscal_year")}


def coverage_report(df: pd.DataFrame) -> pd.DataFrame:
    """Per fiscal year (full Oct..Sep): which monthly files you have vs. expected.
    Months you have not downloaded (including future months of the current FY) are listed as missing,
    so any FY with missing_months is undercounted."""
    periods = sorted(set(df["file_period"].dropna()))
    if not periods:
        return pd.DataFrame()
    have = set(periods)
    fys = sorted({int(p[:4]) + (int(p[4:]) >= 10) for p in periods})
    recs = []
    for fy in fys:
        exp = [f"{fy - 1}{m:02d}" for m in (10, 11, 12)] + [f"{fy}{m:02d}" for m in range(1, 10)]
        exp = [m for m in exp if m <= periods[-1]]      # months after the latest file are not yet published, not missing
        miss = [m for m in exp if m not in have]
        recs.append({"fiscal_year": fy, "months_expected": len(exp), "months_have_file": len(exp) - len(miss),
                     "missing_months": ", ".join(miss)})
    return pd.DataFrame(recs)
