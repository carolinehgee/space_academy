"""Clean the BLS Employment Projections CSV.

Fixes:
  * 'Occupation Title' packs the title plus alternate/"also called" names into one
    string ("Actors    * Actor Understudy* Actress* ...") -> split into `title`
    and a list `alt_titles`.
  * 'Occupation Code' is stored as an Excel-safe formula (=\"13-2011\") -> '13-2011'
    (kept as a string, since leading zeros / the dash matter), plus major group.
  * Numbers stored as strings with thousands separators ("1,595.2") -> floats.
  * Top-coded wages (">=559,030") -> numeric value + a `wage_top_coded` flag.
  * Blank categorical fields (NaN) -> None, with the paired numeric code kept.
  * Column names -> snake_case. Employment figures are in thousands of jobs.

Usage:
    from data_prep.clean_projections import load_projections
    df, by_code = load_projections("data/bls/Employment_Projections.csv")
    by_code["13-2011"]["alt_titles"]
"""
import re

import pandas as pd

COLUMN_MAP = {
    "Occupation Title": "raw_title",
    "Occupation Code": "code",
    "Employment 2025": "employment_2025",
    "Employment 2035": "employment_2035",
    "Employment Change, 2025-2035": "employment_change",
    "Employment Percent Change, 2025-2035": "employment_pct_change",
    "Occupational Openings, 2025-2035 Annual Average": "annual_openings",
    "Median Annual Wage 2025": "median_wage_2025",
    "Typical Entry-Level Education": "education",
    "Education Code": "education_code",
    "Work Experience in a Related Occupation": "work_experience",
    "Workex Code": "work_experience_code",
    "Typical on-the-job Training": "training",
    "trCode": "training_code",
}


def split_title(raw):
    """'Actors    * Actor Understudy* Actress' -> ('Actors', ['Actor Understudy', 'Actress'])"""
    if not isinstance(raw, str):
        return None, []
    main, *alts = raw.split("*")
    main = re.sub(r"\s+", " ", main).strip()
    alts = [re.sub(r"\s+", " ", a).strip() for a in alts]
    return main, [a for a in alts if a]


def clean_code(raw):
    """'="13-2011"' -> '13-2011'"""
    if not isinstance(raw, str):
        return None
    m = re.search(r"\d{2}-\d{4}", raw)
    return m.group(0) if m else raw.strip(' ="')


def to_number(series):
    """'1,595.2' -> 1595.2 ; unparseable -> NaN"""
    return pd.to_numeric(series.astype(str).str.replace(",", "", regex=False), errors="coerce")


def load_projections(path):
    df = pd.read_csv(path, dtype=str).rename(columns=COLUMN_MAP)
    df = df.apply(lambda s: s.str.strip())

    # titles + alternate names
    parsed = df["raw_title"].map(split_title)
    df["title"] = parsed.map(lambda t: t[0])
    df["alt_titles"] = parsed.map(lambda t: t[1])

    # occupation codes
    df["code"] = df["code"].map(clean_code)
    df["major_group"] = df["code"].str[:2]  # e.g. '13' = Business & Financial Operations

    # numeric columns
    for col in ["employment_2025", "employment_2035", "employment_change",
                "employment_pct_change", "annual_openings"]:
        df[col] = to_number(df[col])

    # wages: handle top-coded values like '>=559,030'
    wage = df["median_wage_2025"]
    df["wage_top_coded"] = wage.str.startswith(">=", na=False)
    df["median_wage_2025"] = to_number(wage.str.replace(">=", "", regex=False))

    # integer code columns
    for col in ["education_code", "work_experience_code", "training_code"]:
        df[col] = df[col].astype("int64")

    # blank categoricals -> None (the *_code columns already encode "none")
    for col in ["work_experience", "training"]:
        df[col] = df[col].where(df[col].notna(), None)

    df = df.drop(columns="raw_title")
    df = df[["code", "major_group", "title", "alt_titles",
             "employment_2025", "employment_2035", "employment_change",
             "employment_pct_change", "annual_openings",
             "median_wage_2025", "wage_top_coded",
             "education", "education_code",
             "work_experience", "work_experience_code",
             "training", "training_code"]]

    assert df["code"].is_unique, "duplicate occupation codes"

    # code -> record dict (NaN -> None so it's clean in plain Python / JSON)
    by_code = (df.astype(object).where(df.notna(), None)
                 .set_index("code", drop=False).to_dict(orient="index"))
    return df, by_code


if __name__ == "__main__":
    import json, sys
    src = sys.argv[1] if len(sys.argv) > 1 else "data/bls/Employment_Projections.csv"
    df, by_code = load_projections(src)
    print(df.head(), "\n")
    print(json.dumps(by_code["13-2011"], indent=2, default=str))
