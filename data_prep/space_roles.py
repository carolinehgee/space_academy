"""Space-industry roles -> BLS SOC codes, grouped, for filtering the projections df.

Source: https://spacenexus.us/guide/space-industry-salaries (51 roles; BLS OEWS May 2025,
national, all industries; page updated Oct 11, 2026). Wages are annual USD, rounded to
the nearest $1k as published. Several roles share one SOC code (e.g. 17-2011), so use
SOC_BY_GROUP / SOC_INFO for code-level work and ROLES for role-level work.

Usage:
    from data_prep.clean_projections import load_projections
    from data_prep.space_roles import ALL_SPACE_SOCS, filter_by_group
    df, _ = load_projections("data/bls/Employment_Projections.csv")
    filter_by_group(df, "engineering", "emerging")
    df[df["code"].isin(ALL_SPACE_SOCS)]
"""
from collections import defaultdict

GROUP_LABELS = {'engineering': 'Engineering', 'mission_operations': 'Mission operations', 'manufacturing_technicians': 'Manufacturing and technicians', 'science_research': 'Science and research', 'business_program': 'Business and program', 'emerging': 'Emerging roles', 'executive': 'Executive'}

# SOC code -> BLS occupation name (as the article labels it)
SOC_NAMES = {
    '15-1243': 'Database Architects',
    '15-1252': 'Software Developers',
    '17-2011': 'Aerospace Engineers',
    '17-2072': 'Electronics Engineers, Except Computer',
    '17-2199': 'Engineers, All Other',
    '17-2071': 'Electrical Engineers',
    '17-2141': 'Mechanical Engineers',
    '11-9041': 'Architectural and Engineering Managers',
    '17-3021': 'Aerospace Engineering and Operations Technologists and Technicians',
    '17-2112': 'Industrial Engineers',
    '51-1011': 'First-Line Supervisors of Production and Operating Workers',
    '51-2011': 'Aircraft Structure, Surfaces, Rigging, and Systems Assemblers',
    '51-4041': 'Machinists',
    '15-1221': 'Computer and Information Research Scientists',
    '19-2011': 'Astronomers',
    '19-2099': 'Physical Scientists, All Other',
    '15-2051': 'Data Scientists',
    '19-2032': 'Materials Scientists',
    '19-2021': 'Atmospheric and Space Scientists',
    '11-2021': 'Marketing Managers',
    '23-1011': 'Lawyers',
    '11-2032': 'Public Relations Managers',
    '11-3071': 'Transportation, Storage, and Distribution Managers',
    '13-2051': 'Financial and Investment Analysts',
    '13-1111': 'Management Analysts',
    '15-1212': 'Information Security Analysts',
    '11-1011': 'Chief Executives',
}

# One dict per role: role, group, soc, then BLS wage percentiles (USD)
ROLES = [
    {'role': 'Data Engineer (Space Analytics)', 'group': 'engineering', 'soc': '15-1243', 'p10': 86000, 'p25': 109000, 'median': 140000, 'p75': 169000, 'p90': 204000},
    {'role': 'Software Engineer (Flight/Ground)', 'group': 'engineering', 'soc': '15-1252', 'p10': 82000, 'p25': 105000, 'median': 136000, 'p75': 172000, 'p90': 215000},
    {'role': 'Systems Engineer', 'group': 'engineering', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Propulsion Engineer', 'group': 'engineering', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Thermal Engineer', 'group': 'engineering', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Structures Engineer', 'group': 'engineering', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'ADCS/GNC Engineer', 'group': 'engineering', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Avionics Engineer', 'group': 'engineering', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'ECLSS/Life Support Engineer', 'group': 'engineering', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Integration & Test Engineer', 'group': 'engineering', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'RF & Communications Engineer', 'group': 'engineering', 'soc': '17-2072', 'p10': 82000, 'p25': 102000, 'median': 130000, 'p75': 168000, 'p90': 207000},
    {'role': 'Optical/Photonics Engineer', 'group': 'engineering', 'soc': '17-2199', 'p10': 67000, 'p25': 91000, 'median': 123000, 'p75': 158000, 'p90': 190000},
    {'role': 'Power Systems Engineer', 'group': 'engineering', 'soc': '17-2071', 'p10': 77000, 'p25': 93000, 'median': 121000, 'p75': 153000, 'p90': 184000},
    {'role': 'Mechanical Engineer', 'group': 'engineering', 'soc': '17-2141', 'p10': 74000, 'p25': 84000, 'median': 104000, 'p75': 133000, 'p90': 164000},
    {'role': 'Satellite Fleet Manager', 'group': 'mission_operations', 'soc': '11-9041', 'p10': 121000, 'p25': 139000, 'median': 171000, 'p75': 213000, 'p90': 263000},
    {'role': 'Mission Manager', 'group': 'mission_operations', 'soc': '11-9041', 'p10': 121000, 'p25': 139000, 'median': 171000, 'p75': 213000, 'p90': 263000},
    {'role': 'Flight Dynamics Analyst', 'group': 'mission_operations', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Launch Operations Engineer', 'group': 'mission_operations', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Satellite Operations Analyst', 'group': 'mission_operations', 'soc': '17-3021', 'p10': 59000, 'p25': 68000, 'median': 83000, 'p75': 111000, 'p90': 125000},
    {'role': 'Test Engineer', 'group': 'manufacturing_technicians', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Quality Assurance Engineer', 'group': 'manufacturing_technicians', 'soc': '17-2112', 'p10': 74000, 'p25': 84000, 'median': 102000, 'p75': 129000, 'p90': 160000},
    {'role': 'Additive Manufacturing Engineer', 'group': 'manufacturing_technicians', 'soc': '17-2112', 'p10': 74000, 'p25': 84000, 'median': 102000, 'p75': 129000, 'p90': 160000},
    {'role': 'Spacecraft Integration Technician', 'group': 'manufacturing_technicians', 'soc': '17-3021', 'p10': 59000, 'p25': 68000, 'median': 83000, 'p75': 111000, 'p90': 125000},
    {'role': 'Production Supervisor', 'group': 'manufacturing_technicians', 'soc': '51-1011', 'p10': 47000, 'p25': 59000, 'median': 74000, 'p75': 92000, 'p90': 109000},
    {'role': 'Manufacturing Technician', 'group': 'manufacturing_technicians', 'soc': '51-2011', 'p10': 47000, 'p25': 59000, 'median': 65000, 'p75': 83000, 'p90': 108000},
    {'role': 'CNC Machinist', 'group': 'manufacturing_technicians', 'soc': '51-4041', 'p10': 39000, 'p25': 48000, 'median': 59000, 'p75': 68000, 'p90': 80000},
    {'role': 'AI/ML Scientist', 'group': 'science_research', 'soc': '15-1221', 'p10': 82000, 'p25': 104000, 'median': 140000, 'p75': 189000, 'p90': 231000},
    {'role': 'Astrodynamicist / Orbital Mechanics Analyst', 'group': 'science_research', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Astrophysicist / Research Scientist', 'group': 'science_research', 'soc': '19-2011', 'p10': 78000, 'p25': 100000, 'median': 129000, 'p75': 166000, 'p90': 195000},
    {'role': 'Earth Observation / Remote Sensing Analyst', 'group': 'science_research', 'soc': '19-2099', 'p10': 67000, 'p25': 87000, 'median': 123000, 'p75': 162000, 'p90': 195000},
    {'role': 'Data Scientist / ML Engineer', 'group': 'science_research', 'soc': '15-2051', 'p10': 67000, 'p25': 86000, 'median': 120000, 'p75': 159000, 'p90': 199000},
    {'role': 'Materials Scientist (Space)', 'group': 'science_research', 'soc': '19-2032', 'p10': 67000, 'p25': 90000, 'median': 118000, 'p75': 151000, 'p90': 197000},
    {'role': 'Space Weather Scientist', 'group': 'science_research', 'soc': '19-2021', 'p10': 53000, 'p25': 73000, 'median': 99000, 'p75': 130000, 'p90': 162000},
    {'role': 'Program Manager', 'group': 'business_program', 'soc': '11-9041', 'p10': 121000, 'p25': 139000, 'median': 171000, 'p75': 213000, 'p90': 263000},
    {'role': 'Business Development Manager', 'group': 'business_program', 'soc': '11-2021', 'p10': 90000, 'p25': 123000, 'median': 167000, 'p75': 216000, 'p90': 294000},
    {'role': 'Marketing Manager', 'group': 'business_program', 'soc': '11-2021', 'p10': 90000, 'p25': 123000, 'median': 167000, 'p75': 216000, 'p90': 294000},
    {'role': 'Product Manager', 'group': 'business_program', 'soc': '11-2021', 'p10': 90000, 'p25': 123000, 'median': 167000, 'p75': 216000, 'p90': 294000},
    {'role': 'Space Regulatory Counsel', 'group': 'business_program', 'soc': '23-1011', 'p10': 78000, 'p25': 103000, 'median': 160000, 'p75': 221000, 'p90': 352000},
    {'role': 'Government Relations Manager', 'group': 'business_program', 'soc': '11-2032', 'p10': 82000, 'p25': 107000, 'median': 147000, 'p75': 205000, 'p90': 285000},
    {'role': 'Supply Chain Manager', 'group': 'business_program', 'soc': '11-3071', 'p10': 65000, 'p25': 82000, 'median': 107000, 'p75': 147000, 'p90': 195000},
    {'role': 'Financial Analyst (Space Programs)', 'group': 'business_program', 'soc': '13-2051', 'p10': 64000, 'p25': 79000, 'median': 103000, 'p75': 133000, 'p90': 181000},
    {'role': 'Strategy Analyst', 'group': 'business_program', 'soc': '13-1111', 'p10': 61000, 'p25': 78000, 'median': 102000, 'p75': 133000, 'p90': 172000},
    {'role': 'In-Space Servicing Engineer', 'group': 'emerging', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Lunar / Mars Habitat Engineer', 'group': 'emerging', 'soc': '17-2011', 'p10': 87000, 'p25': 106000, 'median': 135000, 'p75': 170000, 'p90': 206000},
    {'role': 'Space Cybersecurity Engineer', 'group': 'emerging', 'soc': '15-1212', 'p10': 75000, 'p25': 98000, 'median': 129000, 'p75': 164000, 'p90': 200000},
    {'role': 'Chief Executive Officer', 'group': 'executive', 'soc': '11-1011', 'p10': 76000, 'p25': 130000, 'median': 214000, 'p75': 356000, 'p90': 508000},
    {'role': 'Chief Technology Officer', 'group': 'executive', 'soc': '11-1011', 'p10': 76000, 'p25': 130000, 'median': 214000, 'p75': 356000, 'p90': 508000},
    {'role': 'Chief Operating Officer', 'group': 'executive', 'soc': '11-1011', 'p10': 76000, 'p25': 130000, 'median': 214000, 'p75': 356000, 'p90': 508000},
    {'role': 'VP of Engineering', 'group': 'executive', 'soc': '11-9041', 'p10': 121000, 'p25': 139000, 'median': 171000, 'p75': 213000, 'p90': 263000},
    {'role': 'Director of Programs', 'group': 'executive', 'soc': '11-9041', 'p10': 121000, 'p25': 139000, 'median': 171000, 'p75': 213000, 'p90': 263000},
    {'role': 'VP / Director of Business Development', 'group': 'executive', 'soc': '11-2021', 'p10': 90000, 'p25': 123000, 'median': 167000, 'p75': 216000, 'p90': 294000},
] 

# group -> sorted unique SOC codes
_g = defaultdict(set)
for _r in ROLES:
    _g[_r["group"]].add(_r["soc"])
SOC_BY_GROUP = {g: sorted(_g[g]) for g in GROUP_LABELS}

# soc -> {"name", "groups": [...], "roles": [...]}
SOC_INFO = {}
for _r in ROLES:
    _d = SOC_INFO.setdefault(_r["soc"], {"name": SOC_NAMES[_r["soc"]], "groups": set(), "roles": []})
    _d["groups"].add(_r["group"])
    _d["roles"].append(_r["role"])
for _d in SOC_INFO.values():
    _d["groups"] = sorted(_d["groups"])

ALL_SPACE_SOCS = sorted(SOC_INFO)


def filter_by_group(df, *groups):
    """Rows of the projections df whose code is in any of the given groups."""
    codes = {c for g in groups for c in SOC_BY_GROUP[g]}
    return df[df["code"].isin(codes)]
