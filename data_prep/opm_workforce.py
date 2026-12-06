"""OPM separations (flows out) and employment (stock) for space organizations -> measured attrition.

Files (all local, pipe-delimited, new data.opm.gov layout):
  data/opm/separations/separations_YYYYMM_*.txt   monthly; overlap like accessions -> same de-dup rule
  data/opm/employment/employment_YYYYMM_*.txt     point-in-time snapshots (large, ~1.8 GB each)

Employment files are streamed in chunks and reduced to headcount by (snapshot, department, agency, sub-element);
the reduced table is cached to data/opm/employment_summary.csv (delete it to rebuild).

Attrition rate(org, FY) = separations(FY) / average of the Sept snapshots that bracket the FY
  (FY2025 -> Sep24 & Sep25; FY2026 -> Sep25 & Sep26; FY2024 -> Sep24 only, end-of-year stock).
Two versions: "all" (every separation) and "ex_oneoff" (drops early-out retirements, RIFs, DRP, mass transfers
= one-time 2025-26 workforce actions, not steady-state turnover).
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from . import opm_accessions as oa

SEP_KEEP = ["separation_category", "separation_category_code", "drp_indicator", "department", "department_code",
            "agency", "agency_code", "agency_subelement", "agency_subelement_code", "length_of_service_years",
            "personnel_action_effective_date_yyyymm", "education_level", "stem_occupation"]
ONE_OFF_CODES = {"SE", "SH", "SB"}          # early-out retirement, RIF, mass transfer out
STOCK_KEYS = ["snapshot_yyyymm", "department", "department_code", "agency", "agency_code",
              "agency_subelement", "agency_subelement_code"]


def load_separations(data_dir: str | Path = "data"):
    files = sorted((Path(data_dir) / "opm" / "separations").glob("separations_*.txt"))
    if not files:
        raise FileNotFoundError("no files in data/opm/separations")
    parts = []
    for p in files:
        raw = oa._read(p)
        h = pd.util.hash_pandas_object(raw.fillna("<NA>"), index=False).values
        d = raw[SEP_KEEP].copy()
        d["_hash"] = h
        d["file_period"] = re.search(r"separations_(\d{6})", p.name).group(1)
        d["source_file"] = p.name
        parts.append(d)
    df = pd.concat(parts, ignore_index=True)
    n0 = len(df)
    c = df.groupby(["_hash", "source_file"]).size().rename("c").reset_index()
    best = c.sort_values(["_hash", "c", "source_file"], ascending=[True, False, False]).drop_duplicates("_hash")[["_hash", "source_file"]]
    df = df.merge(best, on=["_hash", "source_file"], how="inner").drop(columns="_hash")
    for col in SEP_KEEP:
        df[col] = df[col].astype("string").str.strip().str.upper()
    df = df.replace("REDACTED", pd.NA)
    ym = pd.to_numeric(df["personnel_action_effective_date_yyyymm"], errors="coerce")
    df["eff_month"] = ym.astype("Int64").astype("string")
    df["fiscal_year"] = ((ym // 100) + (ym % 100 >= 10).astype(int)).astype("Int64")
    df["one_off"] = df["separation_category_code"].isin(ONE_OFF_CODES) | df["drp_indicator"].fillna("").str.startswith("Y")
    rep = {"files": len(files), "rows_before": n0, "rows_after": len(df), "periods": sorted(set(df.file_period))}
    return df, rep


def load_stock(data_dir: str | Path = "data", rebuild: bool = False, chunk: int = 500_000) -> pd.DataFrame:
    base = Path(data_dir) / "opm"
    cache = base / "employment_summary.csv"
    if cache.exists() and not rebuild:
        return pd.read_csv(cache, dtype={"snapshot_yyyymm": str})
    files = sorted((base / "employment").glob("employment_*.txt"))
    if not files:
        raise FileNotFoundError("no files in data/opm/employment")
    out = []
    for p in files:
        for ch in pd.read_csv(p, sep="|", dtype=str, usecols=STOCK_KEYS + ["count"], chunksize=chunk,
                              encoding_errors="replace", keep_default_na=False, na_values=[""]):
            ch["count"] = pd.to_numeric(ch["count"], errors="coerce").fillna(1)
            out.append(ch.groupby(STOCK_KEYS, dropna=False)["count"].sum().reset_index())
    st = pd.concat(out).groupby(STOCK_KEYS, dropna=False)["count"].sum().reset_index()
    for c in STOCK_KEYS[1:]:
        st[c] = st[c].astype("string").str.strip().str.upper()
    st.to_csv(cache, index=False)
    return st


def _fy_stock(stock: pd.DataFrame) -> pd.DataFrame:
    """Headcount per org at each Sept snapshot -> columns by fiscal year (Sept of FY = end of FY)."""
    s = stock.copy()
    s["fiscal_year"] = s["snapshot_yyyymm"].str[:4].astype(int)
    return s.pivot_table(index="space_org", columns="fiscal_year", values="count", aggfunc="sum")


def attrition_table(sep: pd.DataFrame, stock: pd.DataFrame, org_map: pd.DataFrame,
                    tiers=("core", "combatant_command")) -> pd.DataFrame:
    """Measured separations, stock and rate by org and fiscal year."""
    sp = oa.tag_space(sep, org_map)
    sp = sp[sp.space_tier.isin(tiers)]
    st = oa.tag_space(stock, org_map)
    st = st[st.space_tier.isin(tiers)]
    stk = _fy_stock(st)
    rows = []
    for (org, fy), g in sp.groupby(["space_org", "fiscal_year"]):
        fy = int(fy)
        have = [stk.loc[org, y] for y in (fy - 1, fy) if org in stk.index and y in stk.columns and pd.notna(stk.loc[org, y])]
        if not have:
            continue
        denom = sum(have) / len(have)
        n_all, n_ex = len(g), int((~g.one_off).sum())
        rows.append(dict(space_org=org, fiscal_year=fy, separations_all=n_all, separations_ex_oneoff=n_ex,
                         stock_used=round(denom), stock_points=len(have),
                         rate_all=n_all / denom, rate_ex_oneoff=n_ex / denom,
                         retirement_share=float(g.separation_category.str.startswith("RETIREMENT", na=False).mean()),
                         quit_share=float((g.separation_category_code == "SC").mean())))
    return pd.DataFrame(rows).sort_values(["space_org", "fiscal_year"]).reset_index(drop=True)


def pooled_rates(att: pd.DataFrame, orgs: list[str]) -> pd.DataFrame:
    """Pool several orgs (sum separations / sum stock) per fiscal year."""
    a = att[att.space_org.isin(orgs)].copy()
    g = a.groupby("fiscal_year")[["separations_all", "separations_ex_oneoff", "stock_used"]].sum()
    g["rate_all"] = g.separations_all / g.stock_used
    g["rate_ex_oneoff"] = g.separations_ex_oneoff / g.stock_used
    return g.reset_index()


def headcount_by_group(stock: pd.DataFrame, org_map: pd.DataFrame, groups: dict[str, list[str]]) -> pd.DataFrame:
    """Headcount at each snapshot (rows, labelled 'Sept YYYY') by employer group (columns)."""
    st = oa.tag_space(stock, org_map)
    out = {}
    for g, orgs in groups.items():
        out[g] = st[st.space_org.isin(orgs)].groupby("snapshot_yyyymm")["count"].sum()
    hc = pd.DataFrame(out)
    hc.index = [f"{pd.Timestamp(str(s) + '01').strftime('%b %Y')}" for s in hc.index]
    return hc
