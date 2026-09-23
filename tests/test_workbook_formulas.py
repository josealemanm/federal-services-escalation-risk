"""Evaluate the workbook's formulas and check they agree with the pipeline.

openpyxl writes formulas but never runs them, so a build that "succeeds" can
still ship a workbook full of #REF!. This test loads reports/pricing_model.xlsx
into an actual Excel formula engine, recalculates the whole dependency chain,
and compares the recalculated totals against the values the Python model wrote
into the reconciliation block.

If this passes, the Cost build-up sheet really does compute its own price from
the Assumptions sheet, and the workbook and the analysis agree.

The evaluation takes a while, so the test is marked slow and skipped when the
`formulas` package or the built workbook is missing.
"""

from __future__ import annotations

import re
import warnings
from pathlib import Path

import pytest
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
WORKBOOK = ROOT / "reports" / "pricing_model.xlsx"

formulas = pytest.importorskip("formulas", reason="formulas engine not installed")
pytestmark = pytest.mark.skipif(
    not WORKBOOK.exists(), reason="run `make xlsx` first"
)

RECONCILIATION_ROWS = ("Total price", "Total cost", "Total direct labor", "Total fee")


def _addresses() -> dict[str, tuple[str, str]]:
    """Locate the reconciliation block by its row labels, not by row number."""
    wb = load_workbook(WORKBOOK)
    ws = wb["Cost build-up"]
    found: dict[str, tuple[str, str]] = {}
    for row in ws.iter_rows(min_col=1, max_col=1):
        label = row[0].value
        if isinstance(label, str) and label in RECONCILIATION_ROWS:
            r = row[0].row
            found[label] = (f"B{r}", f"C{r}")
    return found


@pytest.fixture(scope="module")
def solution():
    warnings.filterwarnings("ignore")
    model = formulas.ExcelModel().loads(str(WORKBOOK)).finish()
    return model.calculate()


def _value(solution, sheet: str, cell: str) -> float:
    """Pull one cell out of the solution, whatever case the engine keys it in."""
    # The engine upper-cases sheet names but leaves the file name as it found it.
    pattern = re.compile(
        rf"^'\[{re.escape(WORKBOOK.name)}\]{re.escape(sheet.upper())}'!"
        rf"{re.escape(cell.upper())}$",
        re.IGNORECASE,
    )
    for key, val in solution.items():
        if pattern.match(key):
            raw = getattr(val, "value", val)
            while hasattr(raw, "__len__") and not isinstance(raw, (str, bytes)):
                if len(raw) == 0:
                    raise AssertionError(f"{sheet}!{cell} evaluated empty")
                raw = raw[0]
            return float(raw)
    raise AssertionError(f"{sheet}!{cell} not found in the calculated model")


def test_reconciliation_block_agrees(solution):
    """Every line of the reconciliation block: Excel's answer equals Python's."""
    addresses = _addresses()
    assert set(addresses) == set(RECONCILIATION_ROWS), (
        f"reconciliation block is missing rows: "
        f"{set(RECONCILIATION_ROWS) - set(addresses)}"
    )

    for label, (excel_cell, python_cell) in sorted(addresses.items()):
        excel_value = _value(solution, "Cost build-up", excel_cell)
        python_value = _value(solution, "Cost build-up", python_cell)
        assert excel_value == pytest.approx(python_value, abs=0.01), (
            f"{label}: workbook recalculated {excel_value:,.2f} but the pipeline "
            f"wrote {python_value:,.2f}"
        )


def test_price_is_positive_and_sane(solution):
    """A smoke check that the chain produced a real number, not a zero or a NaN."""
    addresses = _addresses()
    price = _value(solution, "Cost build-up", addresses["Total price"][0])
    cost = _value(solution, "Cost build-up", addresses["Total cost"][0])
    assert price > cost > 0
    margin = (price - cost) / price
    assert 0.0 < margin < 0.25, f"implied margin {margin:.2%} is not plausible"
