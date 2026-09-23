"""A compliance matrix for the cost and price volume.

Before anyone prices anything, somebody reads the solicitation and writes down
every instruction the price volume has to satisfy, every factor it will be
evaluated on, and where in the submission each one is answered. That document
is the compliance matrix, and a price volume that skips it gets found
non-responsive for a reason that has nothing to do with the price.

This builds one against a representative professional services RFP structure:
Section L for instructions, Section M for evaluation factors, and the FAR
clauses that actually govern a cost proposal. Each row points at the artefact
in this repository that answers it, so the matrix doubles as a map of what was
built and why.

The solicitation is representative, not a real one. The clause references,
the Table 15-2 element order and the Section L/M mechanics are real.

Output: reports/compliance_matrix.xlsx, reports/compliance_matrix.md
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

# reference, requirement, where it is answered, status
REQUIREMENTS: list[tuple[str, str, str, str, str]] = [
    (
        "L.3.2",
        "Instructions",
        "Submit a separate Cost/Price Volume. Page limits do not apply to it.",
        "reports/pricing_model.xlsx is the priced submission; the narrative "
        "cross-references it by sheet.",
        "Complete",
    ),
    (
        "L.3.3",
        "Instructions",
        "Price all contract line items for the base period and each option "
        "period. Option pricing is required for award.",
        "Cost build-up sheet prices the base year and all "
        f"{C.PERIOD_OF_PERFORMANCE_YEARS - 1} option years as separate columns.",
        "Complete",
    ),
    (
        "L.3.4",
        "Instructions",
        "Provide a cost element breakdown consistent with FAR 15.408 Table 15-2: "
        "direct labor, indirect costs, other direct costs, and profit or fee.",
        "Cost build-up sheet follows the Table 15-2 element order row by row. "
        "src/costmodel.py documents the sequence and the base for each rate.",
        "Complete",
    ),
    (
        "L.3.5",
        "Instructions",
        "Identify proposed labor categories, hours by category and period, and "
        "fully burdened rates.",
        "Labor basis sheet: category, base rate, FTEs, hours per FTE, and the "
        "escalated rate for each contract year. Wrap rates on Cost build-up.",
        "Complete",
    ),
    (
        "L.3.6",
        "Instructions",
        "State all escalation assumptions and the basis for each. Escalation "
        "applied without support may be disallowed.",
        "Assumptions sheet carries Escalation_Assumed as a named input. The "
        "Register sheet gives its basis, and reports/backtest_summary.md is the "
        "supporting analysis.",
        "Complete",
    ),
    (
        "L.3.7",
        "Instructions",
        "Identify the indirect rate structure, the base for each rate, and "
        "whether rates are subject to a forward pricing rate agreement.",
        "Assumptions sheet names each rate and its base. The Read me sheet "
        "explains why the G&A base is value-added and excludes subcontractor "
        "cost.",
        "Complete",
    ),
    (
        "L.3.8",
        "Instructions",
        "Support proposed travel with the applicable GSA per diem rates for the "
        "locations proposed.",
        "Travel is priced from the GSA per diem API for five client sites and "
        "applies the FTR 301-11.101 first and last day rule. See "
        "reports/data_quality_report.md for the rates pulled.",
        "Complete",
    ),
    (
        "L.3.9",
        "Instructions",
        "Identify proposed subcontractors, the dollar value of each, and the "
        "handling or G&A treatment applied to subcontract costs.",
        "Cost build-up carries subcontractor cost and handling as separate "
        "lines outside the G&A base.",
        "Partial. One subcontractor is priced in aggregate; a live proposal "
        "would name each and attach consent to subcontract.",
    ),
    (
        "L.3.10",
        "Instructions",
        "Provide a cost narrative explaining the methodology and the basis of "
        "estimate for each element.",
        "reports/memo.pdf is the one-page narrative; the Register sheet is the "
        "element-by-element basis of estimate.",
        "Complete",
    ),
    (
        "M.2.1",
        "Evaluation",
        "Price will be evaluated for reasonableness. Total evaluated price is "
        "the sum of the base period and all option periods.",
        "Cost build-up totals every element across the full period of "
        "performance in the Total column.",
        "Complete",
    ),
    (
        "M.2.2",
        "Evaluation",
        "Price will be evaluated for realism. A price materially below the "
        "cost of performance may indicate a lack of understanding and may be "
        "assessed as performance risk.",
        "This is the requirement the project is about. reports/ptw_curve.csv "
        "quantifies the probability that the bid fails to cover realized cost "
        "under each escalation assumption.",
        "Complete",
    ),
    (
        "M.2.3",
        "Evaluation",
        "The realism assessment will consider whether proposed escalation is "
        "consistent with published economic indices.",
        "The escalation assumption is settled against BLS ECI over 17 bid "
        "years in reports/backtest.csv, with intervals in "
        "reports/bootstrap.csv.",
        "Complete",
    ),
    (
        "M.2.4",
        "Evaluation",
        "Unbalanced pricing across periods or line items may be grounds for "
        "rejection.",
        "Wrap rates are reported per contract year on Cost build-up. They move "
        "only with escalation, so no period carries a disproportionate share.",
        "Complete",
    ),
    (
        "FAR 15.403-4",
        "Clause",
        "Certified cost or pricing data is required above the threshold unless "
        "an exception applies.",
        "Out of scope. The model produces the data; the certification is a "
        "contracting action, not a modelling one.",
        "Not applicable",
    ),
    (
        "FAR 15.404-4",
        "Clause",
        "Profit or fee must be within the statutory limitation for the "
        "contract type.",
        f"Fee is a named input, set at {C.FEE_RATE:.1%} and documented on the "
        "Register sheet as within the ceiling.",
        "Complete",
    ),
    (
        "FAR 31.203",
        "Clause",
        "Indirect costs must be accumulated in logical cost groupings and "
        "allocated on a base that is causally or beneficially related.",
        "Each rate's base is stated on the Assumptions sheet and implemented "
        "in one place, costmodel.build_up, with a unit test asserting the "
        "G&A base excludes subcontractor cost.",
        "Complete",
    ),
    (
        "FAR 52.222-43",
        "Clause",
        "Fair Labor Standards Act and Service Contract Act price adjustment "
        "for multiple year contracts.",
        "Out of scope. This model prices professional services exempt from "
        "SCA. A model covering SCA-covered categories would need wage "
        "determination revisions as a separate escalation path.",
        "Not applicable",
    ),
]


def to_frame() -> pd.DataFrame:
    return pd.DataFrame(
        REQUIREMENTS,
        columns=["Reference", "Type", "Requirement", "Where it is answered", "Status"],
    )


def write_xlsx(df: pd.DataFrame, path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Compliance matrix"

    ink = "17241B"
    green = "146339"
    rule = Side(style="thin", color="C9D2C0")
    box = Border(left=rule, right=rule, top=rule, bottom=rule)

    ws["A1"] = "Cost and price volume compliance matrix"
    ws["A1"].font = Font(size=16, bold=True, color=ink)
    ws["A2"] = (
        "Representative professional services solicitation. Clause references, "
        "the FAR 15.408 Table 15-2 element order and the Section L/M structure "
        "are real; the solicitation itself is not."
    )
    ws["A2"].font = Font(size=10, italic=True, color="5A6B5E")

    widths = {"A": 14, "B": 13, "C": 58, "D": 58, "E": 18}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w

    head = 4
    for j, col in enumerate(df.columns, start=1):
        cell = ws.cell(row=head, column=j, value=col)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=green)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = box

    status_fill = {
        "Complete": PatternFill("solid", fgColor="E6F0E6"),
        "Not applicable": PatternFill("solid", fgColor="EFEFEA"),
    }
    for i, (_, row) in enumerate(df.iterrows(), start=head + 1):
        for j, col in enumerate(df.columns, start=1):
            cell = ws.cell(row=i, column=j, value=row[col])
            cell.font = Font(size=10, color=ink)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            cell.border = box
        status = row["Status"]
        fill = status_fill.get(
            status, PatternFill("solid", fgColor="FFF3D6")  # Partial
        )
        ws.cell(row=i, column=5).fill = fill
        ws.row_dimensions[i].height = 56

    ws.freeze_panes = f"A{head + 1}"
    ws.auto_filter.ref = f"A{head}:E{head + len(df)}"
    wb.save(path)


def write_md(df: pd.DataFrame, path: Path) -> str:
    lines = [
        "# Cost and price volume compliance matrix",
        "",
        "Representative professional services solicitation. The clause "
        "references, the FAR 15.408 Table 15-2 element order and the Section "
        "L/M structure are real; the solicitation itself is not.",
        "",
        "| Reference | Type | Requirement | Where it is answered | Status |",
        "|---|---|---|---|---|",
    ]
    for _, r in df.iterrows():
        cells = [str(r[c]).replace("|", "\\|") for c in df.columns]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    counts = df["Status"].str.split(".").str[0].value_counts()
    lines.append(
        "Summary: "
        + ", ".join(f"{n} {k.lower()}" for k, n in counts.items())
        + f", {len(df)} requirements tracked."
    )
    lines.append("")
    text = "\n".join(lines)
    path.write_text(text, encoding="utf-8")
    return text


def main() -> int:
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    df = to_frame()
    write_xlsx(df, C.REPORTS / "compliance_matrix.xlsx")
    write_md(df, C.REPORTS / "compliance_matrix.md")

    counts = df["Status"].str.split(".").str[0].value_counts()
    print(f"Wrote {C.REPORTS / 'compliance_matrix.xlsx'}")
    print(f"Wrote {C.REPORTS / 'compliance_matrix.md'}")
    print(f"  {len(df)} requirements: " + ", ".join(f"{n} {k.lower()}" for k, n in counts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
