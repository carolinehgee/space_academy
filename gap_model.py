"""Space Academy capacity-gap scenarios (Steps 3-4 of main.py).

Scope: federal civilian and uniformed space roles. Outputs are SCENARIOS, not forecasts.

Demand side
  * Space Force (officers + civilians): published growth plan (ASSUMPTIONS) plus replacement of attrition.
  * Other federal space employers (NASA, NRO, US Space Command civilians): no published plan, so demand grows at the
    BLS Employment Projections rates from Step 1 (low = whole economy, base = space-role set, high = fastest group).
Measured inputs (from OPM data): civilian attrition rates and Sept 2025 headcount (`measured_workforce`), baseline
supply, and the officer corps size (PopRep).  Officer attrition has no data in this project.

Logic
  required entrants(t) = planned growth(t) + attrition * stock(t)
  baseline supply      = what the status-quo pipelines delivered recently, held flat
  gap(t)               = max(0, required - baseline)
  Academy output(t)    = intake(t - program_years) * completion * yield   (additive to baseline)
"""
from __future__ import annotations

import os

import pandas as pd

from data_prep import opm_accessions as oa
from data_prep import opm_workforce as ow

ASSUMPTIONS = {
    "years": list(range(2026, 2036)),
    # ---- Space Force growth plan ----
    # 10,000 more Guardians in 5 years: https://www.defensenews.com/space/2026/09/15/us-space-force-to-add-10000-guardians-in-next-5-years/
    "force_growth_total": 10_000,
    "mil_growth_window": (2027, 2031),         # "next 5 fiscal years" from Sept 2026
    # FY2024 accession plan, 321 officers vs ~700 enlisted: https://www.militarytimes.com/news/your-military/2024/03/06/space-force-reimagines-training-operations-as-conflicts-intensify/
    "officer_share_of_growth": 321 / (321 + 700),
    # Civilian goal of 12,500: https://www.airandspaceforces.com/space-force-leaders-more-than-double-the-force-growth/
    "civ_stock_goal": 12_500,
    "civ_growth_window": (2027, 2031),         # goal year not stated in the source - assumed to match military growth window
    # ---- Officer attrition (assumed: OPM covers civilians only) ----
    "officer_attrition": {"low": 0.03, "base": 0.05, "high": 0.08},
    # ---- Baseline supply window (data-derived) ----
    "civ_baseline_fys": (2024, 2025),          # complete OPM years; FY2026 excluded (DoD Sept 2026 incomplete)
    # ---- Space Academy (program timeline from the project proposal; sizes/yield are scenario inputs) ----
    "academy_first_intake": 2028,              # interim operations begin 2028
    "academy_program_years": 4,
    "academy_ramp": {2028: 0.25, 2029: 0.50, 2030: 0.75, 2031: 1.00},  # share of target class; full size once campus opens (2031)
    "academy_class_sizes": [200, 500, 1000],
    "academy_completion": 0.89,                # USAFA bachelor's completion within 100% time (IPEDS DFR 2025, Fig. 12, 2016 cohort)
    "academy_yields": [1.0],                   # share of graduates entering federal space roles
    "academy_base_size": 500,
    "academy_base_yield": 1.0,
}
A = ASSUMPTIONS
CASES = ("low", "base", "high")
EARLY_BACH = "Civil service early-career new hires, bachelor's+"
ALL_HIRES = "Civil service new hires (all)"
OTHER_GROUPS = {   # employer labels in space_org_map.csv
    "NASA": ["NASA"],
    "NRO": ["National Reconnaissance Office"],
    "US Space Command": ["US Space Command (Air Force element)"],
}
BASE_YEAR = 2025   # BLS projection base year = Sept 2025 headcount snapshot


# ----------------------------------------------------------------------------- measured inputs
def ussf_orgs(org_map_path: str = "space_org_map.csv") -> list[str]:
    """Space Force civilian organizations = defense-sector, core-tier rows of space_org_map.csv."""
    m = pd.read_csv(org_map_path, dtype=str)
    return m[(m.sector == "defense") & (m.tier == "core")].org_label.tolist()


def measured_workforce(data_dir: str = "data", org_map_path: str = "space_org_map.csv",
                       out_dir: str = "output", rebuild: bool = False) -> dict:
    """Civilian attrition and headcount measured from OPM separations + employment files.

    Returns {'attrition': per-org/FY table, 'group_attrition': {group: {low, base, high}},
             'stock': {group: Sept-2025 headcount}}.
    low/base/high attrition = min/mean/max of the FY2024-26 ex-one-off rates, pooled across each group's orgs.
    """
    om = oa.load_org_map(org_map_path)
    cache = os.path.join(out_dir, "attrition_measured.csv")
    if os.path.exists(cache) and not rebuild:
        att = pd.read_csv(cache)
    else:
        sep, _ = ow.load_separations(data_dir)
        att = ow.attrition_table(sep, ow.load_stock(data_dir), om)
        att.to_csv(cache, index=False)
    att = att[att.fiscal_year.between(2024, 2026)]          # FY2027 rows are late-posted Oct 2026 actions only
    st = oa.tag_space(ow.load_stock(data_dir), om)
    st = st[st.snapshot_yyyymm == "202509"]
    groups = {"Space Force": ussf_orgs(org_map_path), **OTHER_GROUPS}
    group_att, stock = {}, {}
    for g, orgs in groups.items():
        r = ow.pooled_rates(att, orgs).set_index("fiscal_year").rate_ex_oneoff
        group_att[g] = {"low": float(r.min()), "base": float(r.mean()), "high": float(r.max())}
        stock[g] = float(st[st.space_org.isin(orgs)]["count"].sum())
    return {"attrition": att, "group_attrition": group_att, "stock": stock}


def baseline_from_data(pathways: pd.DataFrame, org_map_path: str = "space_org_map.csv") -> dict:
    """Status-quo supply and officer corps size, taken from the built dataset (no hand-typed numbers)."""
    b30 = pathways[pathways.additive_group.str.startswith("poprep_b30_USSF", na=False)]
    last_fy = int(b30.fiscal_year.max())
    corps = pathways[(pathways.metric_type == "officer_corps_stock") & (pathways.employer == "USSF")]
    corps_fy = int(corps.fiscal_year.max())
    orgs = ussf_orgs(org_map_path)
    fy0, fy1 = A["civ_baseline_fys"]
    o = pathways[(pathways.source_id == "opm_fwd") & pathways.employer.isin(orgs) & pathways.fiscal_year.between(fy0, fy1)]
    by = lambda lab: o[o.pipeline == lab].groupby("fiscal_year").value.sum()
    civ_all, civ_bach = by(ALL_HIRES), by(EARLY_BACH)
    return {
        "officer_baseline": float(b30[b30.fiscal_year == last_fy].value.sum()), "officer_baseline_fy": last_fy,
        "officer_stock_start": float(corps[corps.fiscal_year == corps_fy].value.sum()), "officer_stock_fy": corps_fy,
        "civ_baseline": float(civ_all.mean()),
        "civ_addressable_share": float(civ_bach.sum() / civ_all.sum()),
        "civ_all_by_fy": civ_all.to_dict(), "civ_bach_by_fy": civ_bach.to_dict(),
    }


# ----------------------------------------------------------------------------- Space Force demand
def _path(start: float, total_growth: float, window: tuple[int, int], years: list[int]) -> pd.DataFrame:
    n = window[1] - window[0] + 1
    g, stock, rows = total_growth / n, start, []
    for y in years:
        gy = g if window[0] <= y <= window[1] else 0.0
        rows.append((y, stock, gy))
        stock += gy
    return pd.DataFrame(rows, columns=["year", "stock_start", "growth"])


def gap_table(base: dict, wf: dict) -> pd.DataFrame:
    """Space Force required entrants and gap by year, for each case."""
    yrs, out = A["years"], []
    civ_start = wf["stock"]["Space Force"]
    for case in CASES:
        off_attr, civ_attr = A["officer_attrition"][case], wf["group_attrition"]["Space Force"][case]
        off = _path(base["officer_stock_start"], A["force_growth_total"] * A["officer_share_of_growth"],
                    A["mil_growth_window"], yrs)
        civ = _path(civ_start, A["civ_stock_goal"] - civ_start, A["civ_growth_window"], yrs)
        d = pd.DataFrame({"year": yrs, "case": case})
        d["officer_growth"] = off.growth.values
        d["officer_replacement"] = (off_attr * off.stock_start).values
        d["officer_required"] = d.officer_growth + d.officer_replacement
        d["officer_baseline"] = base["officer_baseline"]
        d["officer_gap"] = (d.officer_required - d.officer_baseline).clip(lower=0)
        d["civ_growth"] = civ.growth.values
        d["civ_replacement"] = (civ_attr * civ.stock_start).values
        d["civ_required"] = d.civ_growth + d.civ_replacement
        d["civ_baseline"] = base["civ_baseline"]
        d["civ_gap_all"] = (d.civ_required - d.civ_baseline).clip(lower=0)
        d["civ_gap_addressable"] = d.civ_gap_all * base["civ_addressable_share"]  # degree-holding early-career slice
        d["total_gap_addressable"] = d.officer_gap + d.civ_gap_addressable
        out.append(d)
    return pd.concat(out, ignore_index=True)


# ----------------------------------------------------------------------------- other employers (BLS growth)
def other_gap_table(pathways: pd.DataFrame, bls_cagr: dict, wf: dict) -> pd.DataFrame:
    """Gap for non-Space-Force employers.

    required(t) = (attrition + g) * stock(t), stock(t) = stock_2025 * (1+g)**(t-2025), where stock_2025 and attrition
    are measured from OPM. The Academy-addressable share is each group's observed share of hires that are
    early-career bachelor's+.
    """
    fy0, fy1 = A["civ_baseline_fys"]
    o = pathways[(pathways.source_id == "opm_fwd") & pathways.fiscal_year.between(fy0, fy1)]
    rows = []
    for case in CASES:
        g = bls_cagr[case]
        for grp, labels in OTHER_GROUPS.items():
            attr = wf["group_attrition"][grp][case]
            x = o[o.employer.isin(labels)]
            allh = x[x.pipeline == ALL_HIRES].groupby("fiscal_year").value.sum()
            bach = x[x.pipeline == EARLY_BACH].groupby("fiscal_year").value.sum()
            h0, share = float(allh.mean()), float(bach.sum() / allh.sum())
            for y in A["years"]:
                stock = wf["stock"][grp] * (1 + g) ** (y - BASE_YEAR)
                growth_need, replacement_need = g * stock, attr * stock
                req = growth_need + replacement_need
                gap_all = max(0.0, req - h0)
                rows.append(dict(case=case, group=grp, year=y, bls_growth=g, attrition=attr, stock=stock,
                                 growth_need=growth_need, replacement_need=replacement_need, required=req, baseline=h0, gap_all=gap_all, addressable_share=share,
                                 gap_addressable=gap_all * share))
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- Academy output and summary
def academy_output(size: int, yield_: float) -> pd.DataFrame:
    rows = []
    for y in A["years"]:
        intake_year = y - A["academy_program_years"]
        ramp = 0.0 if intake_year < A["academy_first_intake"] else A["academy_ramp"].get(intake_year, 1.0)
        rows.append((y, size * ramp * A["academy_completion"] * yield_))
    return pd.DataFrame(rows, columns=["year", "graduates_into_space_roles"]).assign(class_size=size, yield_=yield_)


def _summarize(gap_by_case: dict, acad: pd.DataFrame, scope: str) -> list[dict]:
    surge = A["mil_growth_window"]
    rows = []
    for case, g in gap_by_case.items():
        for (s, y), a in acad.groupby(["class_size", "yield_"]):
            a = a.set_index("year").graduates_into_space_roles
            closed = pd.concat([g, a], axis=1).min(axis=1)
            first = [yr for yr in A["years"] if g[yr] > 0 and a[yr] >= g[yr]]
            rows.append(dict(scope=scope, case=case, class_size=s, yield_=y,
                             first_graduating_year=int(a[a > 0].index.min()) if (a > 0).any() else None,
                             cumulative_gap_2026_35=round(g.sum()),
                             gap_during_growth_window=round(g.loc[surge[0]:surge[1]].sum()),
                             academy_output_during_growth_window=round(a.loc[surge[0]:surge[1]].sum()),
                             academy_output_2026_35=round(a.sum()), gap_closed=round(closed.sum()),
                             pct_of_cumulative_gap_closed=round(100 * closed.sum() / g.sum(), 1) if g.sum() else None,
                             surplus_output=round((a - g).clip(lower=0).sum()),
                             first_year_output_meets_gap=first[0] if first else None))
    return rows


def run(pathways: pd.DataFrame, bls_cagr: dict, org_map_path: str = "space_org_map.csv", data_dir: str = "data",
        out_dir: str = "output") -> dict:
    """Run every scenario. Returns dict of tables: workforce, baseline, gap, other_gap, total_gap, academy, summary."""
    wf = measured_workforce(data_dir, org_map_path, out_dir)
    base = baseline_from_data(pathways, org_map_path)
    gap = gap_table(base, wf)
    other = other_gap_table(pathways, bls_cagr, wf)
    acad = pd.concat([academy_output(s, y) for s in A["academy_class_sizes"] for y in A["academy_yields"]],
                     ignore_index=True)
    sf = {c: gap[gap.case == c].set_index("year").total_gap_addressable for c in CASES}
    tot = {c: sf[c] + other[other.case == c].groupby("year").gap_addressable.sum() for c in CASES}
    summary = pd.DataFrame(_summarize(sf, acad, "space_force") + _summarize(tot, acad, "all_federal_space"))
    return {"workforce": wf, "baseline": base, "gap": gap, "other_gap": other,
            "total_gap": pd.DataFrame(tot), "academy": acad, "summary": summary}
