from db.mongo import db

def init_db():
    existing = db.list_collection_names()

    if "fuel_prices" not in existing:
        db.create_collection(
            "fuel_prices",
            timeseries={
                "timeField": "timestamp",
                "metaField": "metadata",
                "granularity": "hours"
            }
        )

    if "etl_runs" not in existing:
        db.create_collection("etl_runs")

    if "countries" not in existing:
        db.create_collection("countries")