from datetime import date, datetime, timedelta
import requests
import sys
import csv
from pathlib import Path
from collections import defaultdict
import random as rd

BASE_URL = "https://data-pipeline-from-zero-to-hero-visitor.onrender.com/visitors"

cols =[
    "date", 
    "hour", 
    "id_capteur", 
    "id_magasin" , 
    "value", 
    "unit"
]

def is_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False

def request_api_externe(session: requests.Session, date: date, max_hour: int = 23) -> list[dict]:
    """Call our API root /visitors for all hours of a given date."""
    row : list[dict] = []
    for hour in range(max_hour + 1):
        response = session.get(
            BASE_URL,
            params={"date": date, "hour": hour},
            timeout=10
        )
        response.raise_for_status()
        data = response.json()
        row.append(
            {
                "date": date.isoformat(),
                "hour": hour,
                "id_capteur": f"CAP-VIS-{rd.randint(1, 5):02d}",
                "id_magasin": f"MAG-PARIS-{rd.randint(1, 5):02d}",
                "value": data.get("visitors", data),
                "unit": "Visiteurs",
            }
        )
    return row

def inject_data_degrade(row: list[dict]) -> list[dict]:
    """Add a degraded sample to test data quality downstream."""
    if not row:
        return row

    copie = [dict(r) for r in row]
    # row 1 : sensor missing
    copie[0]["id_capteur"] = None
    # Following row : unit incoherent
    if len(copie) > 1:
        copie[1]["unit"] = "POTATOES_FLYING"
    # Additional row : negative / aberrant value
    if len(copie) > 2:
        copie[2]["value"] = -999
    return copie

def create_csv_per_month(row: list[dict], output_dir: Path = Path("data/raw")) -> list[Path]:
    """Write one CSV per month in data/raw, merging with existing files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    per_month: dict[str, list[dict]] = defaultdict(list)

    for r in row:
        month = str(r["date"])[:7]  # "YYYY-MM"
        per_month[month].append(r)

    files_written: list[Path] = []
    for month, rows in sorted(per_month.items()):
        pathname = output_dir / f"{month}.csv"
        merged = list(rows)
        if pathname.exists():
            with pathname.open("r", newline="", encoding="utf-8") as f:
                merged = list(csv.DictReader(f)) + merged

        seen: set[tuple] = set()
        deduped: list[dict] = []
        for r in merged:
            key = (
                str(r.get("date", "")),
                str(r.get("hour", "")),
                str(r.get("id_capteur", "")),
                str(r.get("id_magasin", "")),
                str(r.get("value", "")),
                str(r.get("unit", "")),
            )
            if key not in seen:
                seen.add(key)
                deduped.append({k: r.get(k, "") for k in cols})

        with pathname.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=cols)
            writer.writeheader()
            writer.writerows(deduped)
        files_written.append(pathname)

    return files_written

def main()->None:
    """Main function to call the API for a range of dates and write CSV files."""

    if not is_date(sys.argv[1]):
        print("Dates must be in YYYY-MM-DD format.")
        sys.exit(1)
    now = datetime.now()
    today = now.date()
    if date.fromisoformat(sys.argv[1]) > today:
        print("Date cannot be in the future.")
        sys.exit(1)
    start_date = date.fromisoformat(sys.argv[1])
    end_date = today

    all_rows: list[dict] = []
    with requests.Session() as session:
        for single_date in (start_date + timedelta(n) for n in range((end_date - start_date).days + 1)):
            max_hour = now.hour if single_date == today else 23
            rows = request_api_externe(session, single_date, max_hour=max_hour)
            all_rows.extend(rows)

    # Inject degraded data for testing
    all_rows = inject_data_degrade(all_rows)

    # Create CSV files per month
    create_csv_per_month(all_rows)
if __name__ == "__main__":
    main()