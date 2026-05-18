from datetime import datetime
import uuid
import requests
from db.mongo import db

FUEL_API_URL = "https://openvan.camp/api/fuel/prices?source=fuel-tracker"
RATES_API_URL = "https://openvan.camp/api/currency/rates?source=fuel-tracker"

ALLOWED_FUEL_TYPES = ["gasoline", "diesel", "lpg"]
GALLON_TO_LITER = 3.78541

def convert_to_rub_per_liter(price, currency, unit, rates):
    if currency not in rates:
        raise ValueError(f"Нет курса для валюты: {currency}")

    if "RUB" not in rates:
        raise ValueError("Нет курса RUB в ответе currency/rates")

    rub_value = (price / rates[currency]) * rates["RUB"]

    if unit == "gallon":
        rub_value = rub_value / GALLON_TO_LITER

    return rub_value

def load_real_source_openvan():
    batch_id = str(uuid.uuid4())

    fuel_response = requests.get(FUEL_API_URL, timeout=30)
    fuel_response.raise_for_status()
    fuel_payload = fuel_response.json()

    if not fuel_payload.get("success"):
        raise ValueError("OpenVan fuel API returned success=false")

    rates_response = requests.get(RATES_API_URL, timeout=30)
    rates_response.raise_for_status()
    rates_payload = rates_response.json()

    rates = rates_payload.get("rates")
    if not rates:
        raise ValueError("OpenVan currency API did not return rates")

    data = fuel_payload.get("data", {})

    prepared = []
    inserted = 0
    skipped = 0

    for country_code, country_data in data.items():
        country_name = country_data.get("country_name")
        region = country_data.get("region")
        currency = country_data.get("currency")
        unit = country_data.get("unit")
        fetched_at = country_data.get("fetched_at")
        prices = country_data.get("prices", {})
        sources = country_data.get("sources", [])
        is_excluded = country_data.get("is_excluded", False)

        if not country_name or not fetched_at or not currency or not unit:
            continue

        timestamp = datetime.fromisoformat(fetched_at)

        for fuel_type in ALLOWED_FUEL_TYPES:
            price_value = prices.get(fuel_type)

            if price_value is None:
                continue

            try:
                price_rub = convert_to_rub_per_liter(
                    price=float(price_value),
                    currency=currency,
                    unit=unit,
                    rates=rates
                )
            except Exception:
                continue

            doc = {
                "batch_id": batch_id,
                "timestamp": timestamp,
                "metadata": {
                    "country": country_name,
                    "country_code": country_code,
                    "fuel_type": fuel_type,
                    "source": "openvan"
                },
                "region": region,
                "price": round(price_rub, 3),
                "price_original": float(price_value),
                "price_rub": round(price_rub, 3),
                "currency": currency,
                "unit": "liter",
                "original_unit": unit,
                "rub_rate": rates["RUB"],
                "loaded_at": datetime.utcnow(),
                "api_sources": sources,
                "is_excluded": is_excluded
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
        "batch_id": batch_id,
        "source": "openvan",
        "filename": "api_fuel_prices_rub",
        "inserted": inserted,
        "skipped": skipped,
        "errors_count": 0,
        "run_at": datetime.utcnow(),
        "note": "Цены нормализованы в RUB за liter"
    })

    return {
        "message": "Данные OpenVan API успешно загружены и переведены в RUB/liter",
        "inserted": inserted,
        "skipped": skipped,
        "batch_id": batch_id
    }