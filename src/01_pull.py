"""Pull the three public sources this analysis stands on.

    BLS         Employment Cost Index and CPI, 2002 to present. The escalation
                the bid is judged against.
    GSA         Per diem lodging and M&IE rates. Real travel cost for the ODC
                line rather than a placeholder.
    USAspending Federal professional services awards. Contract size and period
                of performance, so the contract being priced is calibrated to
                the market rather than invented.

Every response is written to data/raw as parquet alongside a manifest naming
the endpoint, the parameters, and the row count, so a reviewer can tell what
was pulled and when without rerunning it.

Usage:  python src/01_pull.py [--skip-usaspending]
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

try:
    from dotenv import load_dotenv

    load_dotenv(C.ROOT / ".env")
except ImportError:  # dotenv is convenience, not a requirement
    pass

import os  # noqa: E402

TIMEOUT = 60
MANIFEST: list[dict] = []


def note(source: str, detail: str, rows: int) -> None:
    MANIFEST.append(
        {
            "source": source,
            "detail": detail,
            "rows": rows,
            "pulled_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    )
    print(f"  {source:<14} {detail:<46} {rows:>7,} rows")


# ---------------------------------------------------------------------------
# BLS
# ---------------------------------------------------------------------------


def bls_fetch(series_ids: list[str], start: int, end: int) -> list[dict]:
    """One BLS request. The unregistered tier caps the span at 10 years."""
    payload = {"seriesid": series_ids, "startyear": str(start), "endyear": str(end)}
    key = os.environ.get("BLS_API_KEY")
    if key:
        payload["registrationkey"] = key

    resp = requests.post(
        C.BLS_API, json=payload, headers={"Content-Type": "application/json"}, timeout=TIMEOUT
    )
    resp.raise_for_status()
    body = resp.json()
    if body.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError(f"BLS request failed: {body.get('message')}")
    return body["Results"]["series"]


def pull_bls(series_map: dict[str, str], start: int, end: int, label: str) -> pd.DataFrame:
    """Fetch a set of series across a span, chunking to respect the 10-year cap."""
    inverse = {v: k for k, v in series_map.items()}
    rows: list[dict] = []

    spans = []
    y = start
    while y <= end:
        spans.append((y, min(y + C.BLS_MAX_SPAN_YEARS - 1, end)))
        y += C.BLS_MAX_SPAN_YEARS

    for lo, hi in spans:
        for series in bls_fetch(list(series_map.values()), lo, hi):
            name = inverse[series["seriesID"]]
            for point in series["data"]:
                period = point["period"]
                # Q01-Q04 for ECI, M01-M12 and M13 (annual average) for CPI.
                if period.startswith("Q"):
                    quarter = int(period[1:])
                    if quarter > 4:
                        continue
                    month = quarter * 3
                elif period.startswith("M"):
                    month = int(period[1:])
                    if month > 12:  # M13 is the annual average, recomputed below
                        continue
                else:
                    continue
                # BLS returns "-" for periods that exist in the calendar but
                # have not been published yet.
                try:
                    value = float(point["value"])
                except (TypeError, ValueError):
                    continue
                rows.append(
                    {
                        "series": name,
                        "series_id": series["seriesID"],
                        "year": int(point["year"]),
                        "period": period,
                        "month": month,
                        "value": value,
                    }
                )
        time.sleep(0.4)  # courtesy pause between requests

    df = pd.DataFrame(rows).drop_duplicates(subset=["series", "year", "period"])
    df = df.sort_values(["series", "year", "month"]).reset_index(drop=True)
    note("BLS", label, len(df))
    return df


# ---------------------------------------------------------------------------
# GSA per diem
# ---------------------------------------------------------------------------


def pull_perdiem() -> pd.DataFrame:
    """Lodging and M&IE by city. DEMO_KEY works and is rate limited; a real
    key in GSA_API_KEY is faster but not required."""
    key = os.environ.get("GSA_API_KEY", "DEMO_KEY")
    rows: list[dict] = []

    for city, state in C.PERDIEM_CITIES:
        url = C.PERDIEM_API.format(city=city, state=state, year=C.PERDIEM_YEAR)
        try:
            resp = requests.get(url, params={"api_key": key}, timeout=TIMEOUT)
            resp.raise_for_status()
            body = resp.json()
        except Exception as exc:  # noqa: BLE001 - one city failing is not fatal
            print(f"  ! per diem {city}, {state}: {exc}")
            continue

        for rate in body.get("rates") or []:
            for entry in rate.get("rate") or []:
                months = (entry.get("months") or {}).get("month") or []
                lodging = [m["value"] for m in months if m.get("value") is not None]
                if not lodging:
                    continue
                rows.append(
                    {
                        "city": city,
                        "state": state,
                        "fiscal_year": C.PERDIEM_YEAR,
                        "county": entry.get("county"),
                        "lodging_low": min(lodging),
                        "lodging_high": max(lodging),
                        "lodging_mean": sum(lodging) / len(lodging),
                        "mie": float(entry.get("meals") or 0.0),
                    }
                )
        time.sleep(0.3)

    df = pd.DataFrame(rows)
    note("GSA", f"per diem, FY{C.PERDIEM_YEAR}, {len(C.PERDIEM_CITIES)} cities", len(df))
    return df


# ---------------------------------------------------------------------------
# USAspending
# ---------------------------------------------------------------------------


def pull_usaspending(pages: int = 5, page_size: int = 100) -> pd.DataFrame:
    """Prime contract awards in the federal professional services NAICS codes.

    Used only to calibrate the size and period of performance of the contract
    being priced, and to state how much money sits on multi-year vehicles. No
    finding depends on it.
    """
    rows: list[dict] = []

    for fy in C.USASPENDING_FY:
        for page in range(1, pages + 1):
            payload = {
                "filters": {
                    "award_type_codes": ["A", "B", "C", "D"],
                    "time_period": [
                        {"start_date": f"{fy - 1}-10-01", "end_date": f"{fy}-09-30"}
                    ],
                    "naics_codes": C.NAICS_CODES,
                },
                "fields": [
                    "Award ID",
                    "Recipient Name",
                    "Award Amount",
                    "Start Date",
                    "End Date",
                    "Awarding Agency",
                    "Contract Award Type",
                ],
                "limit": page_size,
                "page": page,
                "sort": "Award Amount",
                "order": "desc",
            }
            try:
                resp = requests.post(C.USASPENDING_API, json=payload, timeout=TIMEOUT)
                resp.raise_for_status()
                results = resp.json().get("results") or []
            except Exception as exc:  # noqa: BLE001
                print(f"  ! usaspending FY{fy} page {page}: {exc}")
                break
            if not results:
                break
            for r in results:
                rows.append(
                    {
                        "fiscal_year": fy,
                        "award_id": r.get("Award ID"),
                        "recipient": r.get("Recipient Name"),
                        "amount": r.get("Award Amount"),
                        "start_date": r.get("Start Date"),
                        "end_date": r.get("End Date"),
                        "agency": r.get("Awarding Agency"),
                        "award_type": r.get("Contract Award Type"),
                    }
                )
            time.sleep(0.3)

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.drop_duplicates(subset=["award_id", "fiscal_year"])
        for col in ("start_date", "end_date"):
            df[col] = pd.to_datetime(df[col], errors="coerce")
        df["pop_days"] = (df["end_date"] - df["start_date"]).dt.days
        df["pop_years"] = df["pop_days"] / 365.25
    note("USAspending", f"FY{min(C.USASPENDING_FY)}-{max(C.USASPENDING_FY)} awards", len(df))
    return df


# ---------------------------------------------------------------------------


def wanted(name: str, argv: list[str]) -> bool:
    """Whether to pull ``name`` this run.

    With no --only flag every source is pulled. A source whose parquet is
    already on disk is skipped unless --force is given, so refreshing one
    slow source does not mean refetching the others. USAspending takes about
    twenty seconds a page and is the reason this exists.
    """
    only = [a.split("=", 1)[1] for a in argv if a.startswith("--only=")]
    if only and name not in only[0].split(","):
        return False
    if f"--skip-{name}" in argv:
        return False
    if "--force" in argv:
        return True
    return not (C.DATA_RAW / f"{name}.parquet").exists()


def merge_manifest(new_rows: list[dict]) -> pd.DataFrame:
    """Keep manifest lines for sources this run skipped."""
    path = C.REPORTS / "pull_manifest.csv"
    fresh = pd.DataFrame(new_rows)
    if not path.exists() or fresh.empty:
        return fresh if not fresh.empty else pd.DataFrame(columns=["source", "detail", "rows"])
    old = pd.read_csv(path)
    keep = old[~old["source"].isin(fresh["source"])]
    return pd.concat([keep, fresh], ignore_index=True).sort_values("source")


def main() -> int:
    argv = sys.argv[1:]
    C.DATA_RAW.mkdir(parents=True, exist_ok=True)
    print(f"Pulling to {C.DATA_RAW}")

    if wanted("eci", argv):
        eci = pull_bls(
            {**C.ECI_SERIES, **C.ECI_PCT_SERIES},
            C.ECI_START_YEAR,
            C.ECI_END_YEAR,
            f"ECI levels and 12-month changes, {C.ECI_START_YEAR}-{C.ECI_END_YEAR}",
        )
        eci.to_parquet(C.DATA_RAW / "eci.parquet", index=False)

    if wanted("cpi", argv):
        cpi = pull_bls(
            C.CPI_SERIES, C.ECI_START_YEAR, C.ECI_END_YEAR, "CPI-U all items, monthly"
        )
        cpi.to_parquet(C.DATA_RAW / "cpi.parquet", index=False)

    if wanted("perdiem", argv):
        perdiem = pull_perdiem()
        if not perdiem.empty:
            perdiem.to_parquet(C.DATA_RAW / "perdiem.parquet", index=False)

    if wanted("awards", argv):
        awards = pull_usaspending()
        if not awards.empty:
            awards.to_parquet(C.DATA_RAW / "awards.parquet", index=False)

    manifest = merge_manifest(MANIFEST)
    manifest.to_csv(C.REPORTS / "pull_manifest.csv", index=False)
    print(f"\nManifest: {C.REPORTS / 'pull_manifest.csv'}")
    return 0


if __name__ == "__main__":
    C.REPORTS.mkdir(parents=True, exist_ok=True)
    raise SystemExit(main())
