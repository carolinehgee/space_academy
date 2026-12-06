"""Parse DoD 'Population Representation in the Military Services' (PopRep) PDFs from local disk.

Tables parsed (located by TITLE, not page number - page numbers differ between reports):
  * Appendix B, Table B-30: Active Component officer gains by SOURCE OF COMMISSION, service, sex
    (one fiscal year per report; FY2022 and FY2023 verified).
  * Appendix D, Table D-16: officer gains and officer corps by service, FY1973-latest.

IMPORTANT: 'officer gains' = any addition to the officer ranks, including moves from another
component or returns. A Space Force gain sourced from 'Academy' may be an Air Force officer who
transferred in. Gains are NOT the same as new commissions.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pdfplumber

SERVICES = ["ARMY", "NAVY", "MARINE CORPS", "AIR FORCE", "SPACE FORCE", "TOTAL DOD"]
B30_SOURCES = ["academy", "rotc_scholarship", "rotc_nonscholarship", "ocs_ots_plc",
               "direct_appointment", "other", "unknown"]
_SEX = {"MALE": "male", "MEN": "male", "FEMALE": "female", "WOMEN": "female", "TOTAL": "total"}
_B30_ROW = re.compile(r"^(Male|Men|Female|Women|TOTAL)\s+((?:[\d,]+\s+){7}[\d,]+)$")


def _num(tok: str) -> int:
    return int(tok.replace(",", ""))


def parse_b30(pdf_path: str | Path) -> pd.DataFrame:
    """Table B-30 (counts only). Returns columns: fiscal_year, service, sex, source, value."""
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            lines = (page.extract_text() or "").split("\n")
            title = next((l for l in lines[:4] if l.startswith("Table B-30.")), None)
            if not title or not any(l.startswith("Number") for l in lines[:5]):
                continue
            fy = 2000 + int(re.search(r"FY(\d\d)", title).group(1))
            service = None
            for line in lines:
                s = line.strip()
                if s in SERVICES:
                    service = s.title().replace("Dod", "DoD")
                    continue
                m = _B30_ROW.match(s)
                if m and service:
                    vals = [_num(t) for t in m.group(2).split()]
                    parts, total = vals[:7], vals[7]
                    if sum(parts) != total:
                        raise ValueError(f"B-30 FY{fy} {service}: sources sum {sum(parts)} != total {total}")
                    for src, v in zip(B30_SOURCES, parts):
                        rows.append((fy, service, _SEX[m.group(1).upper()], src, v))
    if not rows:
        raise ValueError(f"No Table B-30 'Number' page found in {Path(pdf_path).name}")
    return pd.DataFrame(rows, columns=["fiscal_year", "service", "sex", "source", "value"])


def parse_d16(pdf_path: str | Path) -> pd.DataFrame:
    """Table D-16. Returns: fiscal_year, series ('gains'|'corps'), service, value, pct."""
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            lines = (page.extract_text() or "").split("\n")
            if not any("Table D-16" in l for l in lines[:4]):
                continue
            block = "gains" if any("GAINS SERVICE" in l for l in lines) else (
                "corps" if any("CORPS SERVICE" in l for l in lines) else None)
            if block is None:
                continue
            for line in lines:
                m = re.match(r"^(\d{4})\s+(.+)$", line.strip())
                if not m:
                    continue
                toks = m.group(2).split()
                if len(toks) % 2:
                    continue
                pairs = list(zip(toks[::2], toks[1::2]))
                if len(pairs) == 5:
                    names = ["Army", "Navy", "Marine Corps", "Air Force", "Total DoD"]
                elif len(pairs) == 6:
                    names = ["Army", "Navy", "Marine Corps", "Air Force", "Space Force", "Total DoD"]
                else:
                    continue
                for n, (c, p) in zip(names, pairs):
                    rows.append((int(m.group(1)), block, n, _num(c), float(p)))
    if not rows:
        raise ValueError(f"No Table D-16 rows found in {Path(pdf_path).name}")
    return pd.DataFrame(rows, columns=["fiscal_year", "series", "service", "value", "pct"])


def find_poprep_pdfs(data_dir: str | Path = "data"):
    """Classify PDFs in data/poprep/ by content: returns ({fy: path} for B-30, [paths] for D-16)."""
    b30, d16 = {}, []
    for p in sorted((Path(data_dir) / "poprep").glob("*.pdf")):
        with pdfplumber.open(p) as pdf:
            first = " ".join((pg.extract_text() or "")[:400] for pg in pdf.pages[:2])
            if "Table D-16" in first:
                d16.append(p)
            elif "Appendix B" in first:
                m = re.search(r"Fiscal Year (\d{4})", first)
                b30[int(m.group(1)) if m else p.name] = p
    return b30, d16
