# Assessing the Necessity and Viability of Proposed US Space Academy
# By Caroline Gee
# December 2026
#
# Main analysis script for INTA 8803 Space Policy final paper. Run from the repository root:  python main.py
# Prints a full log of inputs, definitions and results (also saved to output/analysis_log.txt); every figure is saved
# as its own PNG in output/figures/; every table is saved as a CSV in output/.
#
# AI disclosure: Claude Sonnet 5.5 supported the development of these scripts.
import importlib
import io
import os
import subprocess
import sys

import pandas as pd

import gap_model as gm
import plots
from data_prep import opm_accessions as oa
from data_prep import opm_workforce as ow
from data_prep.clean_projections import load_projections
from data_prep.space_roles import ALL_SPACE_SOCS, GROUP_LABELS, SOC_BY_GROUP, filter_by_group

for _m in (gm, plots):          # pick up edits when run from a long-lived notebook kernel
    importlib.reload(_m)

os.makedirs("output/figures", exist_ok=True)
pd.set_option("display.width", 200, "display.max_columns", 30)


class Tee(io.TextIOBase):
    """Print to the console and to output/analysis_log.txt."""
    def __init__(self, path):
        self.f, self.out = open(path, "w", encoding="utf-8"), sys.stdout

    def write(self, s):
        self.out.write(s)
        return self.f.write(s)

    def flush(self):
        self.out.flush()
        self.f.flush()


_stdout = sys.stdout
sys.stdout = Tee("output/analysis_log.txt")


def section(title):
    print("\n" + "=" * 100 + f"\n{title}\n" + "=" * 100)


def save(df, name, index=False):
    df.to_csv(f"output/{name}.csv", index=index)


try:
    # =========================================================================================================
    section("STEP 1  Projected workforce growth (BLS Employment Projections 2025-35)")
    # =========================================================================================================
    print("""Definitions
  Economy = all 831 detailed occupations in the file.
  STEM    = SOC major groups 15 (computer/math), 17 (architecture/engineering), 19 (life/physical/social science).
  Space   = the 27 unique SOC codes behind the 51 SpaceNexus space-industry roles (data_prep/space_roles.py). These are
            ALL-INDUSTRY occupation totals, not space-sector headcount, and include non-STEM occupations.
  Growth is employment-weighted: sum(2035) / sum(2025) - 1 over the occupations in each set.""")
    STEM_GROUPS = {"15", "17", "19"}

    def growth(d):
        a, b = d["employment_2025"].sum(), d["employment_2035"].sum()
        return {"jobs_2025_k": a, "jobs_2035_k": b, "pct_growth": (b / a - 1) * 100,
                "cagr_pct": ((b / a) ** 0.1 - 1) * 100, "n_occupations": len(d)}

    df, _ = load_projections("data/bls/Employment_Projections.csv")
    main = pd.DataFrame({
        "Space-industry roles": growth(df[df["code"].isin(ALL_SPACE_SOCS)]),
        "STEM (SOC 15/17/19)": growth(df[df["major_group"].isin(STEM_GROUPS)]),
        "Overall economy": growth(df),
    }).T
    by_group = pd.DataFrame({GROUP_LABELS[g]: growth(filter_by_group(df, g)) for g in SOC_BY_GROUP}).T.sort_values("pct_growth")
    print(f"\nOccupations in file: {len(df)}; space SOC codes found: {int(main.loc['Space-industry roles', 'n_occupations'])} of {len(ALL_SPACE_SOCS)}")
    print("\nGrowth, 2025-2035 (jobs in thousands):\n", main.round(2))
    print("\nSpace-role groups (a SOC code can appear in more than one group):\n", by_group.round(2))
    save(main, "bls_growth_summary", index=True)
    save(by_group, "bls_growth_by_space_group", index=True)
    plots.growth_overview(main)
    plots.growth_by_group(by_group, main.loc["Overall economy", "pct_growth"])

    fastest = by_group["cagr_pct"].idxmax()
    bls_cagr = {"low": main.loc["Overall economy", "cagr_pct"] / 100,
                "base": main.loc["Space-industry roles", "cagr_pct"] / 100,
                "high": by_group.loc[fastest, "cagr_pct"] / 100}
    print("\nBLS growth rates carried into Step 4 (CAGR 2025-35): " + ", ".join(f"{k} {v:.2%}" for k, v in bls_cagr.items())
          + f"  (low = whole economy, base = space roles, high = fastest group: {fastest})")

    # =========================================================================================================
    section("STEP 2  Current entry pathways into federal space roles (SUPPLY)")
    # =========================================================================================================
    if not os.path.exists("output/space_entry_pipelines.csv"):
        print("output/space_entry_pipelines.csv not found - building the dataset from data/ ...")
        subprocess.run([sys.executable, "-m", "data_prep.build_dataset", "--data", "data", "--out", "output"], check=True)
    pathways = pd.read_csv("output/space_entry_pipelines.csv")
    print("""Sources
  Civilians: OPM Federal Workforce Data accessions (monthly files, Oct 2023 - Oct 2026), de-duplicated across overlapping
             files, tagged to space organizations with space_org_map.csv (NASA, Space Force units, NRO, US Space Command
             civilians). OPM has no 'entry-level' flag, so entry is proxied by early-career new hires (<= 1 year of
             creditable federal service), which excludes experienced or bulk-onboarded hires (e.g. NASA's mid-2026 spike).
             NASA Pathways interns are counted, not subtracted (paid internship, not scholarship-for-service).
  Military:  DoD Population Representation (PopRep) Table B-30, officer gains by commissioning source; only FY2022 and
             FY2023 report Space Force. 'Gains' include transfers from other components, so they overstate new commissions.
  Scope:     federal civilian and uniformed roles only; no contractors or FFRDCs.""")
    print("\n--- Dataset build log (output/qa_report.txt) ---\n" + open("output/qa_report.txt").read())

    CIV_FYS = [2024, 2025, 2026]   # FY2026 provisional (DoD Sept 2026 incomplete)
    EARLY = "Civil service early-career new hires (<=1 yr service)"
    org_map = oa.load_org_map("space_org_map.csv")
    ussf_orgs = gm.ussf_orgs()
    SHORT = {"National Reconnaissance Office": "NRO", "US Space Command (Air Force element)": "US Space Command"}
    org_group = lambda e: "NASA" if e == "NASA" else ("Space Force civilians" if e in ussf_orgs else SHORT.get(e, e))

    mil_by_source = pathways[pathways["additive_group"].str.startswith("poprep_b30_USSF", na=False)]
    civ_early = pathways[(pathways["source_id"] == "opm_fwd") & (pathways["pipeline"] == EARLY)
                         & pathways["fiscal_year"].isin(CIV_FYS)].copy()
    civ_early["org_group"] = civ_early["employer"].map(org_group)

    # Entry-definition comparison (documents how much each filter removes). Nested definitions - never sum across rows.
    ctx = pathways[(pathways.source_id == "opm_fwd") & pathways.fiscal_year.isin(CIV_FYS)
                   & pathways.space_flag.isin(["core", "combatant_command"])]
    defs = ctx.pivot_table(index="pipeline", columns="fiscal_year", values="value", aggfunc="sum")
    print("\nCivilian entry by definition, all space organizations (rows are NESTED subsets or alternative flows; do not sum):\n", defs)
    save(defs, "civilian_entry_by_definition", index=True)

    civ_by_org = civ_early.pivot_table(index="fiscal_year", columns="org_group", values="value", aggfunc="sum")
    civ_by_stem = civ_early.groupby(["fiscal_year", "stem_flag"])["value"].sum().unstack(fill_value=0)
    mil_table = mil_by_source.pivot_table(index="fiscal_year", columns="pipeline", values="value", aggfunc="sum")
    print("\nEarly-career civilian new hires by organization group:\n", civ_by_org)
    print("\nEarly-career civilian new hires by STEM category:\n", civ_by_stem)
    print("\nSpace Force officer gains by commissioning source (PopRep B-30):\n", mil_table.T)
    save(civ_by_org, "supply_civilian_by_org", index=True)
    save(civ_by_stem, "supply_civilian_by_stem", index=True)
    save(mil_table, "supply_ussf_officer_gains_by_source", index=True)
    plots.officer_gains_by_source(mil_table)
    plots.civ_hires_by_org(civ_by_org)
    plots.civ_hires_by_stem(civ_by_stem)

    # =========================================================================================================
    section("STEP 3  Workforce size and attrition, measured from OPM (DEMAND side inputs)")
    # =========================================================================================================
    print("""Method
  Attrition rate = separations in the fiscal year / average of the September headcount snapshots that bracket it
  (FY2025 uses Sep 2024 + Sep 2025; FY2026 uses Sep 2025 + Sep 2026; FY2024 uses Sep 2024 only).
  'Excluding one-off' removes early-out retirements, reductions in force, deferred-resignation (DRP) separations and mass
  transfers, which are one-time 2025-26 workforce actions rather than steady-state turnover. Low/base/high = min/mean/max
  of the FY2024-26 excluding-one-off rates. FY2026 is provisional (DoD Sept 2026 data incomplete).
  Officer attrition is NOT measured (OPM covers civilians only); rates in gap_model.ASSUMPTIONS.""")
    wf = gm.measured_workforce()
    groups = {"Space Force": ussf_orgs, **gm.OTHER_GROUPS}
    att = wf["attrition"]
    print("\nMeasured separations, headcount and rates by organization and fiscal year:\n", att.round(3).to_string(index=False))
    pooled = {g: ow.pooled_rates(att, orgs) for g, orgs in groups.items()}
    rates = pd.DataFrame({g: p.set_index("fiscal_year").rate_ex_oneoff for g, p in pooled.items()}).T
    print("\nPooled attrition by employer, excluding one-off actions:\n", rates.round(3))
    print("\nAttrition cases used (annual rate; low / base / high):",
          {g: tuple(round(v, 3) for v in d.values()) for g, d in wf["group_attrition"].items()})
    st = ow.load_stock("data")
    hc = ow.headcount_by_group(st, org_map, groups)
    print("\nCivilian headcount at each September snapshot:\n", hc.round(0))
    save(att, "attrition_by_org_fy")
    save(rates, "attrition_by_employer", index=True)
    save(hc, "headcount_by_employer", index=True)
    plots.headcount(hc)
    plots.attrition_by_employer(rates)
    plots.one_off_effect({g: pooled[g] for g in ("Space Force", "NASA")})

    # =========================================================================================================
    section("STEP 4  Gap between need and supply, and what a Space Academy would close (SCENARIOS, not forecasts)")
    # =========================================================================================================
    A = gm.A
    print("Assumptions (gap_model.ASSUMPTIONS):")
    for k, v in A.items():
        print(f"  {k}: {v}")
    print("""
Logic
  Space Force: required entrants(t) = planned growth(t) + attrition x stock(t); gap = max(0, required - baseline supply).
  Other employers (NASA, NRO, US Space Command civilians): growth follows the BLS rates above applied to the measured
  Sept 2025 headcount; attrition is each employer's own measured rate.
  Baseline supply is held flat at the recent average (officers: latest PopRep year; civilians: FY2024-25 average).
  Only the early-career, bachelor's+ share of civilian hiring counts as addressable by an Academy.
  Academy output(t) = intake(t - 4) x completion rate x share entering federal space roles; no graduates before 2032.""")
    res = gm.run(pathways, bls_cagr)
    base, gap, other, tot, acad, summary = (res[k] for k in ("baseline", "gap", "other_gap", "total_gap", "academy", "summary"))
    print(f"\nBaseline supply held flat: Space Force officers {base['officer_baseline']:.0f}/yr (FY{base['officer_baseline_fy']} gains); "
          f"Space Force civilians {base['civ_baseline']:.0f}/yr, of which {100 * base['civ_addressable_share']:.0f}% early-career bachelor's+.")
    print(f"Officer corps at start: {base['officer_stock_start']:.0f} (PopRep D-16, FY{base['officer_stock_fy']}; latest public year).")
    print(f"Space Force civilian headcount at start (Sept 2025): {res['workforce']['stock']['Space Force']:.0f}; goal {A['civ_stock_goal']:,}.")

    show_cols = ["year", "officer_required", "officer_gap", "civ_required", "civ_gap_all", "civ_gap_addressable", "total_gap_addressable"]
    print("\nSpace Force demand and gap, base case:\n", gap[gap.case == "base"][show_cols].round(0).to_string(index=False))
    print("\nOther employers, base case:\n",
          other[other.case == "base"][["group", "year", "stock", "required", "baseline", "gap_all", "gap_addressable"]].round(0).to_string(index=False))
    print("\nTotal annual addressable gap, all federal space (rows = year):\n", tot.round(0))
    sm = summary[(summary.class_size == A["academy_base_size"]) & (summary.yield_ == A["academy_base_yield"])]
    print("\nAcademy (target class %d, %.0f%% enter space roles) vs cumulative FY2026-35 gap:\n"
          % (A["academy_base_size"], 100 * A["academy_base_yield"]),
          sm[["scope", "case", "cumulative_gap_2026_35", "gap_during_growth_window", "academy_output_during_growth_window",
              "gap_closed", "pct_of_cumulative_gap_closed", "surplus_output"]].to_string(index=False))
    print("\nSensitivity: % of cumulative gap closed, all federal space, base case:\n",
          summary[(summary.scope == "all_federal_space") & (summary.case == "base")]
          .pivot_table(index="class_size", columns="yield_", values="pct_of_cumulative_gap_closed"))
    first_grad = A["academy_first_intake"] + A["academy_program_years"]
    print(f"\nFirst possible graduating class: {first_grad} (intake {A['academy_first_intake']} + {A['academy_program_years']}-year program); "
          f"the Space Force growth window ({A['mil_growth_window'][0]}-{A['mil_growth_window'][1]}) is largely over by then.")

    for name, d, idx in (("gap_scenarios", gap, False), ("gap_other_agencies", other, False), ("gap_total", tot, True),
                         ("academy_scenarios", acad, False), ("academy_summary", summary, False)):
        save(d, name, index=idx)

    parts = {"Space Force": gap[gap.case == "base"].set_index("year")["total_gap_addressable"]}
    parts.update({g: d.set_index("year")["gap_addressable"] for g, d in other[other.case == "base"].groupby("group")})
    plots.gap_by_employer(parts, A["mil_growth_window"])
    plots.gap_scenarios(tot, A["mil_growth_window"])
    plots.academy_vs_gap(tot["base"], acad, A["academy_class_sizes"], A["academy_base_yield"], first_grad)
    plots.pct_gap_closed(summary, "all_federal_space", "base")

    # How the gap is built, base case: required entrants (replace attrition + planned growth) vs flat baseline supply
    g0 = gap[gap.case == "base"]
    o0 = other[(other.case == "base") & (other.group == "NASA")]
    print("\nGap construction, base case (Space Force officers):\n",
          g0[["year", "officer_replacement", "officer_growth", "officer_required", "officer_baseline", "officer_gap"]].round(0).to_string(index=False))
    print("\nGap construction, base case (Space Force civilians, all hires; x addressable share for the Academy-addressable gap):\n",
          g0[["year", "civ_replacement", "civ_growth", "civ_required", "civ_baseline", "civ_gap_all"]].round(0).to_string(index=False))
    print("\nGap construction, base case (NASA civilians):\n",
          o0[["year", "replacement_need", "growth_need", "required", "baseline", "gap_all"]].round(0).to_string(index=False))
    plots.need_vs_supply(g0, "officer_growth", "officer_replacement", "officer_baseline",
                         "How the Space Force officer gap is calculated (base case)", "officers per year",
                         "13_gap_construction_ussf_officers",
                         f"Required entrants = planned growth ({A['officer_share_of_growth']:.0%} of {A['force_growth_total']:,} over {A['mil_growth_window'][0]}-{A['mil_growth_window'][1]}) "
                         f"+ attrition ({A['officer_attrition']['base']:.0%}, assumed) x officer corps. Baseline = FY{base['officer_baseline_fy']} officer gains (PopRep). "
                         "Gap = required minus baseline. Scenario, not a forecast.")
    plots.need_vs_supply(g0, "civ_growth", "civ_replacement", "civ_baseline",
                         "How the Space Force civilian gap is calculated (base case)", "civilians per year",
                         "14_gap_construction_ussf_civilians",
                         f"Required entrants = planned growth (to {A['civ_stock_goal']:,} civilians by {A['civ_growth_window'][1]}) + measured attrition "
                         f"({res['workforce']['group_attrition']['Space Force']['base']:.1%}) x headcount. Baseline = FY2024-25 average civilian hires. "
                         f"Only the early-career bachelor's+ share ({base['civ_addressable_share']:.0%}) of this gap is counted as Academy-addressable.")
    plots.need_vs_supply(o0.rename(columns={"growth_need": "g", "replacement_need": "r"}), "g", "r", "baseline",
                         "How the NASA civilian gap is calculated (base case)", "civilians per year",
                         "15_gap_construction_nasa",
                         f"Required entrants = BLS space-role growth ({bls_cagr['base']:.2%}/yr) x headcount + measured attrition "
                         f"({res['workforce']['group_attrition']['NASA']['base']:.1%}) x headcount. Baseline = FY2024-25 average civilian hires. "
                         "Only the early-career bachelor's+ share of this gap is counted as Academy-addressable.")

    section("DONE")
    print("Tables: output/*.csv   Figures: output/figures/*.png   Log: output/analysis_log.txt")
finally:
    sys.stdout.f.close()
    sys.stdout = _stdout
