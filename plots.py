"""All figures for the analysis. One function per figure; every figure is its own standalone PNG (no subplots),
sized for pasting into a Word document (6.5in wide at 200 dpi).

Colors follow a fixed categorical order (one hue per entity, same hue in every figure) plus a blue ramp for ordered
series (years, low/base/high cases).  Values are labeled directly; legends appear only for 2+ series.
"""
from __future__ import annotations

import os
import textwrap

import matplotlib.pyplot as plt
import pandas as pd

FIG_DIR = "output/figures"
W, H = 6.5, 4.0
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
CATEGORICAL = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]
RAMP = ["#9dc8f7", "#257de0", "#0e3d7e"]                       # light -> dark: ordered series (years, low/base/high)
ENTITY = {"Space Force": BLUE, "Space Force civilians": BLUE, "NASA": ORANGE, "NRO": AQUA, "US Space Command": MAGENTA}

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 9, "text.color": INK, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": "#c2c2c2", "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.grid": True, "axes.axisbelow": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "legend.frameon": False, "legend.fontsize": 8,
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
})


def _fig(title: str, ylabel: str = "", xlabel: str = "", grid_axis: str = "y", size=(W, H)):
    fig, ax = plt.subplots(figsize=size)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.set_xlabel(xlabel)
    ax.grid(axis=grid_axis)
    ax.grid(axis="x" if grid_axis == "y" else "y", visible=False)
    ax.spines[["top", "right"]].set_visible(False)
    return fig, ax


def _save(fig, name: str, source: str) -> str:
    os.makedirs(FIG_DIR, exist_ok=True)
    note = textwrap.fill(source, 125)
    n_lines = note.count("\n") + 1
    fig.text(0.01, 0.005, note, fontsize=6.5, color=MUTED, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.012 + 0.022 * n_lines, 1, 1))
    path = f"{FIG_DIR}/{name}.png"
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def _stacked_bars(ax, table: pd.DataFrame, colors: dict | list):
    """Stacked vertical bars with a thin surface-colored gap between segments."""
    bottom = pd.Series(0.0, index=table.index)
    x = range(len(table))
    cols = colors if isinstance(colors, list) else [colors[c] for c in table.columns]
    for c, col in zip(table.columns, cols):
        ax.bar(x, table[c], bottom=bottom, color=col, edgecolor="white", linewidth=0.8, label=str(c), width=0.6)
        bottom += table[c]
    ax.set_xticks(list(x), [str(i) for i in table.index])
    for i, tot in enumerate(bottom):
        ax.text(i, tot, f"{tot:,.0f}", ha="center", va="bottom", fontsize=8, color=INK)


def hc_top(table: pd.DataFrame) -> float:
    return float(table.max().max()) * 4


# ----------------------------------------------------------------------------- Step 1: BLS growth
def growth_overview(main: pd.DataFrame) -> str:
    fig, ax = _fig("Projected employment growth, 2025-2035", "% change in employment")
    bars = ax.bar(main.index, main["pct_growth"], color=[BLUE, VIOLET, "#8b949e"], width=0.55)
    ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=9)
    ax.set_ylim(0, main["pct_growth"].max() * 1.2)
    return _save(fig, "01_growth_space_vs_stem_vs_economy",
                 "Source: BLS Employment Projections 2025-35. Space = 27 SOC occupations behind the SpaceNexus role list; "
                 "STEM = SOC groups 15/17/19. All-industry occupation totals, not space-sector headcount.")


def growth_by_group(by_group: pd.DataFrame, econ_pct: float) -> str:
    fig, ax = _fig("Projected growth by space-role group", "", "% change in employment, 2025-2035",
                   grid_axis="x", size=(W, 3.8))
    bars = ax.barh(by_group.index, by_group["pct_growth"], color=BLUE, height=0.6)
    ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=8)
    ax.axvline(econ_pct, color="#8b949e", ls="--", lw=1)
    ax.text(8, 0.02, f"Dashed line: whole economy ({econ_pct:.1f}%)", color=MUTED, fontsize=8, va="bottom",
            transform=ax.get_xaxis_transform())
    ax.set_xlim(0, by_group["pct_growth"].max() * 1.15)
    return _save(fig, "02_growth_by_space_role_group",
                 "Source: BLS Employment Projections 2025-35; employment-weighted within each group.")


# ----------------------------------------------------------------------------- Step 2: current supply
def officer_gains_by_source(table: pd.DataFrame) -> str:
    """table: rows = fiscal year, columns = commissioning source (Space Force officer gains)."""
    fig, ax = _fig("Space Force officer gains by commissioning source", "officer gains")
    table = table.rename(columns=lambda c: c.replace(", officer gains", ""))
    _stacked_bars(ax, table, CATEGORICAL)
    ax.set_ylim(0, table.sum(axis=1).max() * 1.15)
    ax.legend(loc="upper left", fontsize=7)
    return _save(fig, "03_ussf_officer_gains_by_source",
                 "Source: DoD Population Representation in the Military Services, Table B-30 (FY2022, FY2023). "
                 "Gains include transfers from other components.")


def civ_hires_by_org(table: pd.DataFrame) -> str:
    fig, ax = _fig("Early-career civilian hires into federal space organizations", "hires per fiscal year")
    _stacked_bars(ax, table, [ENTITY.get(c, "#8b949e") for c in table.columns])
    ax.set_ylim(0, table.sum(axis=1).max() * 1.15)
    ax.legend(loc="upper right", fontsize=8)
    return _save(fig, "04_civilian_early_career_hires_by_org",
                 "Source: OPM Federal Workforce Data, accessions. Early-career = new hire with <=1 year of federal service. "
                 "FY2026 provisional (DoD Sept 2026 incomplete).")


def civ_hires_by_stem(table: pd.DataFrame) -> str:
    fig, ax = _fig("Early-career civilian space hires: STEM vs non-STEM occupations", "hires per fiscal year")
    _stacked_bars(ax, table, [BLUE, ORANGE])
    ax.set_ylim(0, table.sum(axis=1).max() * 1.15)
    ax.legend(loc="upper right")
    return _save(fig, "05_civilian_early_career_hires_by_stem",
                 "Source: OPM Federal Workforce Data, accessions (OPM STEM occupation flag). FY2026 provisional.")


# ----------------------------------------------------------------------------- Step 3: workforce stock and attrition (measured)
def headcount(table: pd.DataFrame) -> str:
    """table: rows = snapshot label, columns = employer group."""
    fig, ax = _fig("Civilian workforce in federal space organizations", "employees (September snapshot)")
    n = len(table.columns)
    width = 0.8 / n
    for j, c in enumerate(table.columns):
        xs = [i - 0.4 + width * (j + 0.5) for i in range(len(table))]
        bars = ax.bar(xs, table[c], width=width * 0.92, color=ENTITY.get(c, "#8b949e"), label=c)
        ax.bar_label(bars, labels=[f"{v:,.0f}" for v in table[c]], padding=2, fontsize=6.5, rotation=0)
    ax.set_xticks(range(len(table)), table.index)
    ax.set_yscale("log")
    ax.set_ylabel("employees (September snapshot, log scale)")
    ax.set_ylim(top=hc_top(table))
    ax.legend(loc="upper center", ncol=4)
    return _save(fig, "06_civilian_headcount_by_employer",
                 "Source: OPM Federal Workforce Data, employment snapshots. Sept 2026 DoD data incomplete. "
                 "'Space Force' = Air Force space unit codes in space_org_map.csv.")


def attrition_by_employer(rates: pd.DataFrame) -> str:
    """rates: index = employer group, columns = fiscal years (ex one-off separation rate, fraction)."""
    fig, ax = _fig("Civilian attrition by employer, excluding one-off workforce actions", "annual separation rate")
    n = len(rates.columns)
    width = 0.8 / n
    for j, fy in enumerate(rates.columns):
        xs = [i - 0.4 + width * (j + 0.5) for i in range(len(rates))]
        bars = ax.bar(xs, rates[fy], width=width * 0.92, color=RAMP[j % 3], label=f"FY{fy}")
        ax.bar_label(bars, labels=[f"{v:.1%}" for v in rates[fy]], padding=2, fontsize=7)
    ax.set_xticks(range(len(rates)), rates.index)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_ylim(0, rates.max().max() * 1.2)
    ax.legend(loc="upper left", ncol=3)
    return _save(fig, "07_civilian_attrition_by_employer",
                 "Source: OPM separations / average September headcount. Excludes early-out retirements, RIFs, DRP and mass "
                 "transfers. FY2026 provisional.")


def one_off_effect(pooled: dict) -> str:
    """pooled: {employer: DataFrame(fiscal_year, rate_all, rate_ex_oneoff)} -> solid = ex one-off, dashed = all separations."""
    fig, ax = _fig("Effect of one-off workforce actions on measured attrition", "annual separation rate")
    for emp, d in pooled.items():
        c = ENTITY[emp]
        ax.plot(d.fiscal_year, d.rate_ex_oneoff, color=c, lw=2, marker="o", ms=5, label=f"{emp}, excl. one-off")
        ax.plot(d.fiscal_year, d.rate_all, color=c, lw=1.5, ls="--", marker="o", ms=4, mfc="white", label=f"{emp}, all separations")
    ax.set_xticks(sorted({int(y) for d in pooled.values() for y in d.fiscal_year}))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_ylim(0, None)
    ax.legend(loc="upper left", fontsize=7)
    return _save(fig, "08_attrition_one_off_effect",
                 "Source: OPM separations and employment files. One-off = early-out retirement, RIF, DRP-flagged, mass transfer.")


# ----------------------------------------------------------------------------- Step 4: gap and Academy
def gap_by_employer(parts: dict, window: tuple[int, int]) -> str:
    """parts: {employer: Series(year -> annual addressable gap)} for the base case."""
    fig, ax = _fig("Annual gap in early-career entrants, base case", "entrants per year (gap over baseline supply)")
    zero = [k for k, v in parts.items() if v.sum() == 0]
    parts = {k: v for k, v in parts.items() if k not in zero}
    years = list(next(iter(parts.values())).index)
    ax.stackplot(years, *parts.values(), colors=[ENTITY[k] for k in parts], labels=list(parts), edgecolor="white", linewidth=0.6)
    ax.axvspan(window[0], window[1], color="#8b949e", alpha=0.12, lw=0)
    ax.text(window[0] + 0.05, ax.get_ylim()[1] * 0.97, "Space Force growth window", fontsize=7, color=MUTED, va="top")
    ax.set_xticks(years)
    ax.legend(loc="upper right", fontsize=8)
    return _save(fig, "09_annual_gap_by_employer",
                 "Scenario, not a forecast. Gap = required entrants (growth + attrition) minus baseline hiring, restricted to the "
                 "early-career bachelor's+ share. Inputs in gap_model.ASSUMPTIONS."
                 + (f" No gap in the base case for: {', '.join(zero)} (baseline hiring exceeds need)." if zero else ""))


def gap_scenarios(tot: pd.DataFrame, window: tuple[int, int]) -> str:
    fig, ax = _fig("Annual gap, all federal space employers: low / base / high", "entrants per year")
    for c, col in zip(("low", "base", "high"), RAMP):
        ax.plot(tot.index, tot[c], color=col, lw=2, marker="o", ms=4)
        ax.text(tot.index[-1] + 0.15, tot[c].iloc[-1], c, color=INK, fontsize=8, va="center")
    ax.axvspan(window[0], window[1], color="#8b949e", alpha=0.12, lw=0)
    ax.set_xticks(list(tot.index))
    ax.set_xlim(tot.index[0] - 0.3, tot.index[-1] + 1)
    ax.set_ylim(0, None)
    return _save(fig, "10_gap_scenarios_total",
                 "Scenario, not a forecast. Low/base/high vary attrition (measured range) and BLS growth rates; shaded = Space Force growth window.")


def academy_vs_gap(tot_base: pd.Series, acad: pd.DataFrame, sizes: list, yield_: float, first_grad_year: int) -> str:
    fig, ax = _fig(f"Academy graduates vs. annual gap ({yield_:.0%} enter space roles)", "per year")
    ax.fill_between(tot_base.index, tot_base, color="#8b949e", alpha=0.3, lw=0)
    ax.text(tot_base.index[0] + 0.1, tot_base.iloc[0] * 1.03, "Annual gap, all federal space (base case)", color=MUTED, fontsize=8)
    for size, col in zip(sizes, RAMP):
        a = acad[(acad.class_size == size) & (acad.yield_ == yield_)]
        ax.plot(a.year, a.graduates_into_space_roles, color=col, lw=2, marker="o", ms=4)
        ax.text(a.year.iloc[-1] + 0.15, a.graduates_into_space_roles.iloc[-1], f"{size}/yr class", fontsize=8, va="center")
    ax.axvline(first_grad_year, color=INK, ls="--", lw=0.8)
    ax.text(first_grad_year + 0.1, ax.get_ylim()[1] * 0.97, "first possible graduating class", fontsize=7, color=MUTED, va="top")
    ax.set_xticks(list(tot_base.index))
    ax.set_xlim(tot_base.index[0] - 0.3, tot_base.index[-1] + 1.4)
    ax.set_ylim(0, None)
    return _save(fig, "11_academy_output_vs_gap",
                 "Scenario, not a forecast. Graduates = intake x completion (89%) x share entering federal space roles; "
                 "class size ramps up 2028-2031.")


def pct_gap_closed(summary: pd.DataFrame, scope: str, case: str) -> str:
    s = summary[(summary.scope == scope) & (summary.case == case)]
    sizes, yields = sorted(s.class_size.unique()), sorted(s.yield_.unique())
    fig, ax = _fig("Share of FY2026-35 gap an Academy would close", "% of cumulative gap closed")
    width = 0.8 / len(yields)
    for j, y in enumerate(yields):
        vals = [float(s[(s.class_size == c) & (s.yield_ == y)].pct_of_cumulative_gap_closed.iloc[0]) for c in sizes]
        xs = [i - 0.4 + width * (j + 0.5) for i in range(len(sizes))]
        bars = ax.bar(xs, vals, width=width * 0.92, color=RAMP[j % 3], label=f"{y:.0%} enter space roles")
        ax.bar_label(bars, fmt="%.1f%%", padding=2, fontsize=7.5)
    ax.set_xticks(range(len(sizes)), [f"{c:,} per class" for c in sizes])
    ax.set_ylim(0, None)
    ax.legend(loc="upper left")
    return _save(fig, "12_pct_of_gap_closed_by_academy",
                 f"Scenario, not a forecast. Scope: {scope.replace('_', ' ')}; demand case: {case}. "
                 "No Academy graduates exist before the first class graduates (2032).")


# ----------------------------------------------------------------------------- how the gap is calculated (base case)
def need_vs_supply(d: pd.DataFrame, growth: str, replacement: str, baseline: str, title: str, ylabel: str,
                   name: str, note: str) -> str:
    """Stacked bars = required entrants (replacing attrition + planned growth); line = baseline supply; gap = bar above line."""
    d = d.set_index("year")
    fig, ax = _fig(title, ylabel)
    x = list(range(len(d)))
    ax.bar(x, d[replacement], color=BLUE, edgecolor="white", linewidth=0.8, width=0.62, label="Replace attrition")
    ax.bar(x, d[growth], bottom=d[replacement], color=ORANGE, edgecolor="white", linewidth=0.8, width=0.62, label="Planned growth")
    base = d[baseline].iloc[0]
    ax.hlines(base, -0.5, len(d) - 0.5, color=INK, ls="--", lw=1.4, label=f"Baseline supply ({base:,.0f}/yr, held flat)")
    top = (d[growth] + d[replacement])
    for i, (y, t) in enumerate(zip(d.index, top)):
        gap = max(0.0, t - base)
        if gap > 0:
            ax.text(i, t, f"gap {gap:,.0f}", ha="center", va="bottom", fontsize=7, color=INK)
    ax.set_xticks(x, [str(y) for y in d.index])
    ax.set_ylim(0, top.max() * 1.3)
    ax.legend(loc="upper center", ncol=3, fontsize=8)
    return _save(fig, name, note)
