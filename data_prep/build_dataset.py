"""Build the tidy 'entry pipelines into federal space roles' dataset from LOCAL files only.

    python -m data_prep.build_dataset --data data --out output

Reads:   data/opm/accessions/*.txt   (new-layout monthly files)
         data/poprep/*.pdf           (Appendix B FY reports, Table D-16)
         space_org_map.csv           (which OPM sub-elements count as 'space')
Writes:  output/space_entry_pipelines.csv   tidy long table (one row per figure)
         output/opm_hires_by_org.csv        detail behind the OPM rows
         output/qa_report.txt               coverage, dedup, warnings
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from . import opm_accessions as opm
from . import poprep

COLS = ["fiscal_year", "period_label", "pipeline", "employer", "sector", "metric_type", "value",
        "stem_flag", "space_flag", "additive_group", "source_id", "notes"]

B30_PIPELINE = {
    "academy": "Service academy (any), officer gains",
    "rotc_scholarship": "ROTC scholarship (any service), officer gains",
    "rotc_nonscholarship": "ROTC non-scholarship (any service), officer gains",
    "ocs_ots_plc": "OCS/OTS/PLC, officer gains",
    "direct_appointment": "Direct appointment, officer gains",
    "other": "Other source, officer gains",
    "unknown": "Unknown source, officer gains",
}
DEF_LABEL = {
    "all_new_hires": "Civil service new hires (all)",
    "early_career_new_hires": "Civil service early-career new hires (<=1 yr service)",
    "early_career_bachelors_plus": "Civil service early-career new hires, bachelor's+",
    "pathways_flagged": "Pathways-flagged civil service entrants",
    "transfers_in": "Civil service transfers in (from other agencies)",
}


def poprep_rows(data_dir, qa):
    rows = []
    b30_files, d16_files = poprep.find_poprep_pdfs(data_dir)
    if not b30_files:
        qa.append("WARNING: no PopRep Appendix B PDF found in data/poprep/")
    for key, path in sorted(b30_files.items(), key=lambda kv: str(kv[0])):
        b = poprep.parse_b30(path)
        qa.append(f"PopRep B-30 parsed: {Path(path).name} -> FY{[int(x) for x in sorted(b.fiscal_year.unique())]}")
        b = b[(b.sex == "total") & b.service.isin(["Air Force", "Space Force"])]
        for r in b.itertuples():
            emp = "USSF" if r.service == "Space Force" else "USAF"
            rows.append(dict(fiscal_year=r.fiscal_year, period_label=f"FY{r.fiscal_year}",
                             pipeline=B30_PIPELINE[r.source], employer=emp, sector="military",
                             metric_type="officer_gains", value=r.value, stem_flag="mixed",
                             space_flag="yes" if emp == "USSF" else "no",
                             additive_group=f"poprep_b30_{emp}_{r.fiscal_year}", source_id="poprep_b30",
                             notes="Gains include transfers from other components; source = original commissioning source"))
    if not d16_files:
        qa.append("WARNING: no PopRep Table D-16 PDF found in data/poprep/")
    for path in d16_files:
        d = poprep.parse_d16(path)
        qa.append(f"PopRep D-16 parsed: {Path(path).name} -> FY{int(d.fiscal_year.min())}-{int(d.fiscal_year.max())}")
        d = d[d.service.isin(["Air Force", "Space Force"]) & (d.fiscal_year >= 2010)]
        for r in d.itertuples():
            emp = "USSF" if r.service == "Space Force" else "USAF"
            kind = "officer_gains" if r.series == "gains" else "officer_corps_stock"
            rows.append(dict(fiscal_year=r.fiscal_year, period_label=f"FY{r.fiscal_year}",
                             pipeline="All sources, " + ("officer gains" if r.series == "gains" else "officer corps (end of FY)"),
                             employer=emp, sector="military", metric_type=kind, value=r.value,
                             stem_flag="mixed", space_flag="yes" if emp == "USSF" else "no",
                             additive_group=f"poprep_d16_{r.series}_{emp}_{r.fiscal_year}", source_id="poprep_d16",
                             notes="D-16 total; FY2023 counts only most recent accession" if r.fiscal_year == 2023 else "D-16 total"))
    return rows


def opm_rows(data_dir, org_map_path, qa):
    try:
        df, rep = opm.load_accessions(data_dir)
    except FileNotFoundError as e:
        qa.append(f"WARNING: {e}")
        return [], None
    qa.append(f"OPM accessions files: {len(rep['new_files'])}")
    qa.append(f"OPM rows before cross-file dedup: {rep['rows_new_before_dedup']:,}; after: {rep['rows_new_after_dedup']:,}; "
              f"dropped as duplicates: {rep['rows_dropped_as_cross_file_duplicates']:,}")
    df = opm.tag_space(df, opm.load_org_map(org_map_path))
    summ = opm.summarize_space(df)
    cov = opm.coverage_report(df)
    qa.append("\nFile coverage by fiscal year (monthly files you have vs expected):\n" + cov.to_string(index=False))
    gaps = cov[cov.missing_months != ""]
    if len(gaps):
        qa.append("WARNING: missing monthly files -> those fiscal years are UNDERCOUNTED (see missing_months).")
    cov_map = cov.set_index("fiscal_year").missing_months.to_dict()
    rows = []
    for r in summ.itertuples():
        miss = cov_map.get(r.fiscal_year, "no file coverage")
        notes = []
        if miss:
            notes.append(f"missing OPM monthly files: {miss}")
        if isinstance(r.known_issue_months, str) and r.space_sector in ("defense", "intel"):
            notes.append(f"OPM known issue months: {r.known_issue_months}")
        notes.append(f"tier={r.space_tier}")
        grp = "civ_entry_envelope" if r.definition == "all_new_hires" else "civ_subset_of_new_hires"
        if r.definition == "transfers_in":
            grp = "civ_transfers_not_additive"
        metric = "transfers_in" if r.definition == "transfers_in" else "hires"
        rows.append(dict(fiscal_year=int(r.fiscal_year), period_label=f"FY{int(r.fiscal_year)}",
                         pipeline=DEF_LABEL[r.definition], employer=r.space_org, sector="civilian",
                         metric_type=metric, value=int(r.value), stem_flag=r.stem_flag,
                         space_flag=r.space_tier, additive_group=f"{grp}_{r.space_org}_{int(r.fiscal_year)}",
                         source_id="opm_fwd", notes="; ".join(notes)))
    return rows, summ


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="output")
    ap.add_argument("--org-map", default=str(Path(__file__).resolve().parent.parent / "space_org_map.csv"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    qa: list[str] = []
    rows = poprep_rows(a.data, qa)
    o_rows, summ = opm_rows(a.data, a.org_map, qa)
    rows += o_rows
    df = pd.DataFrame(rows)[COLS]
    df.to_csv(out / "space_entry_pipelines.csv", index=False)
    if summ is not None:
        summ.to_csv(out / "opm_hires_by_org.csv", index=False)
    qa.append(f"\nWrote {len(df):,} rows to {out/'space_entry_pipelines.csv'}")
    (out / "qa_report.txt").write_text("\n".join(qa))
    print("\n".join(qa))


if __name__ == "__main__":
    main()
