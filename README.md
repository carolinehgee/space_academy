# Space Academy workforce analysis

Reproducible analysis for *Assessing the Necessity and Viability of a Proposed US Space Academy* (INTA 8803).
Scope: federal civilian and uniformed space roles only (no contractors/FFRDCs). Outputs are **scenarios, not forecasts**.

## What it does
1. **Demand growth:** BLS 2025-35 projections for space-related roles vs. STEM vs. the whole economy.
2. **Current entry pathways:** OPM civilian hires into space organizations (NASA, Space Force units, NRO, US Space Command civilians) and DoD PopRep Space Force officer gains by commissioning source.
3. **Workforce size and attrition:** measured from OPM separations and employment snapshots.
4. **Gap and Academy scenarios:** required entrants (planned growth + attrition) vs. status-quo supply, and how much of the gap an Academy (class size x yield x timeline) would close.

## Run
```
pip install -r requirements.txt
python main.py        # prints a full log, writes tables to output/ and figures to output/figures/
```
`main.py` builds `output/space_entry_pipelines.csv` first if it is missing (or run `python -m data_prep.build_dataset --data data --out output`).
The first run reduces the large OPM employment files once (a few minutes); later runs reuse the cache. In a notebook, restart the kernel after editing modules.

## Layout
| Path | Purpose |
|---|---|
| `main.py` | Runs Steps 1-4; prints the method and results (also saved to `output/analysis_log.txt`) |
| `gap_model.py` | `ASSUMPTIONS`, measured attrition/headcount, gap and Academy scenario logic |
| `plots.py` | One function per figure (15 standalone PNGs, no subplots) |
| `space_org_map.csv` | Which OPM departments/sub-elements count as "space" (tiers: core, combatant_command, adjacent; adjacent is excluded) |
| `data_prep/` | Data building: `opm_accessions`, `opm_workforce`, `poprep`, `clean_projections`, `space_roles`, `build_dataset` |
| `data/` | Local inputs (below) |
| `output/` | Generated tables, figures and logs (committed so results can be inspected without the raw OPM files) |

## Outputs
- `output/figures/01-15_*.png`: growth comparisons, supply by pathway, headcount, attrition, annual gap, Academy output vs. gap, share of gap closed, and how the gap is calculated (13-15: required entrants vs. baseline supply for Space Force officers, Space Force civilians and NASA).
- `output/*.csv`: every table behind the figures (BLS growth, supply, attrition, headcount, gap scenarios, Academy scenarios and summary), plus `space_entry_pipelines.csv` (tidy dataset), `opm_hires_by_org.csv` and `qa_report.txt` (dataset build log).

## Data inputs and sourcing (`data/`)
Raw OPM files are **not in git** (6+ GB). To rebuild from scratch, download them from the sources below into the folders shown.

| Folder | What | Where to get it |
|---|---|---|
| `bls/` | `Employment_Projections.csv`, BLS Employment Projections 2025-35 | bls.gov/emp (occupational projections table) |
| `opm/accessions/` | monthly Accessions files, Oct 2023 - Oct 2026 | data.opm.gov, Federal Workforce Data, Accessions |
| `opm/separations/` | monthly Separations files, same months | data.opm.gov, Federal Workforce Data, Separations |
| `opm/employment/` | Employment snapshots for Sept 2024, Sept 2025, Sept 2026 (about 1.8 GB each; reduced once to `opm/employment_summary.csv`, delete it to rebuild) | data.opm.gov, Federal Workforce Data, Employment |
| `poprep/` | DoD Population Representation in the Military Services: FY2022 and FY2023 Appendix B, and Table D-16 | official PopRep reports (FY2022 and FY2023) |

OPM revises recent months, so downloads made later may differ slightly from the files used here (downloaded 2026-12-08; the date is in each file name). Keep the original file names: loaders match on `accessions_YYYYMM`, `separations_YYYYMM` and `employment_YYYYMM`.

## Method notes
- Monthly OPM files overlap; rows are de-duplicated by full-row hash. Fiscal year = Oct-Sep.
- Civilian supply uses early-career new hires (<=1 year of service), which excludes bulk or experienced onboarding such as NASA's mid-2026 spike. Pathways interns are counted, not subtracted.
- Civilian attrition = separations / average September headcount, **excluding one-off actions** (early-out retirements, RIFs, DRP, mass transfers). Low/base/high = min/mean/max of FY2024-26.
- Non-Space-Force employers grow at BLS rates (low = whole economy, base = space roles, high = fastest role group) on their measured headcount.
- Overlapping series (PopRep D-16 totals vs. B-30; nested OPM definitions) are never summed. See `additive_group` in the dataset.

## Known limitations
- **Officer attrition is assumed:** OPM covers civilians only.
- **Space Force plan figures come from news reports:** 10,000 Guardians, civilians to 12,500 by an assumed 2030, officer share. URLs are in `gap_model.ASSUMPTIONS`.
- **Academy yield (share of graduates entering space roles) is a scenario input**, not data.
- **FY2026 OPM data is provisional:** DoD September 2026 submissions are incomplete (OPM banner).
- **Military supply data is thin:** PopRep has only FY2022-23 for Space Force, and "gains" include transfers from other components. The officer corps size is FY2023.
- **"Space Force" civilians** means the Air Force unit codes in `space_org_map.csv`, which include Space Systems Command, the Space Development Agency and the National Space Intelligence Center.
