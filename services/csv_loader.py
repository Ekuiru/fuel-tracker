import csv
import io
import uuid
from datetime import datetime
from db.mongo import db

ALLOWED_FUEL_TYPES = {"gasoline", "diesel", "lpg"}

def normalize_fuel_type(value: str) -> str:
    if not value:
        return ""
    value = value.strip().lower()

    mapping = {
        "gasoline": "gasoline",
        "petrol": "gasoline",
        "benzine": "gasoline",
        "diesel": "diesel",
        "lpg": "lpg"
    }

    return mapping.get(value, value)

def load_csv_data(file_storage):
    batch_id = str(uuid.uuid4())

    content = file_storage.read().decode("utf-8-sig")
    stream = io.StringIO(content)
    reader = csv.DictReader(stream)

    prepared = []
    inserted = 0
    skipped = 0
    errors = []

    for index, row in enumerate(reader, start=2):
        try:
            country = (row.get("country") or "").strip()
            country_code = (row.get("country_code") or "").strip()
            fuel_type = normalize_fuel_type(row.get("fuel_type", ""))
            source = (row.get("source") or "csv_upload").strip()
            currency = (row.get("currency") or "EUR").strip()
            unit = (row.get("unit") or "liter").strip()
            price_raw = (row.get("price") or "").strip()
            timestamp_raw = (row.get("timestamp") or "").strip()

            if not country:
                raise ValueError("country is required")

            if fuel_type not in ALLOWED_FUEL_TYPES:
                raise ValueError("fuel_type must be one of: gasoline, diesel, lpg")

            if not price_raw:
                raise ValueError("price is required")

            if not timestamp_raw:
                raise ValueError("timestamp is required")

            price = float(price_raw)
            timestamp = datetime.fromisoformat(timestamp_raw)

            doc = {
                "batch_id": batch_id,
                "timestamp": timestamp,
                "metadata": {
                    "country": country,
                    "country_code": country_code,
                    "fuel_type": fuel_type,
                    "source": source
                },
                "price": price,
                "currency": currency,
                "unit": unit,
                "loaded_at": datetime.utcnow()
            }

            existing = db.fuel_prices.find_one({
                "timestamp": doc["timestamp"],
                "metadata.country": doc["metadata"]["country"],
                "metadata.fuel_type": doc["metadata"]["fuel_type"],
                "metadata.source": doc["metadata"]["source"]
            })

            if existing:
                skipped += 1
                continue

            prepared.append(doc)

        except Exception as e:
            errors.append({
                "row": index,
                "error": str(e)
            })

    if prepared:
        result = db.fuel_prices.insert_many(prepared)
        inserted = len(result.inserted_ids)

    db.etl_runs.insert_one({
        "batch_id": batch_id,
        "source": "csv_upload",
        "filename": getattr(file_storage, "filename", "unknown.csv"),
        "inserted": inserted,
        "skipped": skipped,
        "errors_count": len(errors),
        "run_at": datetime.utcnow()
    })

    return {
        "inserted": inserted,
        "skipped": skipped,
        "errors_count": len(errors),
        "errors": errors[:10],
        "batch_id": batch_id
    }