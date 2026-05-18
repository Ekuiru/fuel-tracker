import json
from datetime import datetime
from db.mongo import db

def load_demo_data():
    with open("data/demo_fuel_prices.json", "r", encoding="utf-8") as f:
        records = json.load(f)

    prepared = []
    inserted = 0
    skipped = 0

    for item in records:
        timestamp = datetime.fromisoformat(item["timestamp"])

        doc = {
            "timestamp": timestamp,
            "metadata": item["metadata"],
            "price": float(item["price"]),
            "currency": item["currency"],
            "unit": item["unit"],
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

    if prepared:
        result = db.fuel_prices.insert_many(prepared)
        inserted = len(result.inserted_ids)

    db.etl_runs.insert_one({
        "source": "demo",
        "inserted": inserted,
        "skipped": skipped,
        "run_at": datetime.utcnow()
    })

    return {
        "inserted": inserted,
        "skipped": skipped
    }