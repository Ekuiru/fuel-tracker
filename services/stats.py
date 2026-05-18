from datetime import datetime, timedelta
from db.mongo import db

def build_query(country=None, fuel_type=None, date_from=None, date_to=None):
    query = {}

    if country:
        query["metadata.country"] = country

    if fuel_type:
        query["metadata.fuel_type"] = fuel_type

    if date_from or date_to:
        query["timestamp"] = {}

        if date_from:
            query["timestamp"]["$gte"] = datetime.fromisoformat(date_from)

        if date_to:
            query["timestamp"]["$lte"] = datetime.fromisoformat(date_to) + timedelta(days=1)

    return query

def get_summary_stats(country=None, fuel_type=None, date_from=None, date_to=None):
    query = build_query(country, fuel_type, date_from, date_to)

    total_records = db.fuel_prices.count_documents(query)

    countries = db.fuel_prices.distinct("metadata.country", query)
    fuel_types = db.fuel_prices.distinct("metadata.fuel_type", query)

    pipeline = [
        {"$match": query},
        {
            "$group": {
                "_id": None,
                "min_price": {"$min": "$price"},
                "max_price": {"$max": "$price"},
                "avg_price": {"$avg": "$price"}
            }
        }
    ]

    agg = list(db.fuel_prices.aggregate(pipeline))

    if agg:
        stats = agg[0]
        min_price = stats.get("min_price")
        max_price = stats.get("max_price")
        avg_price = stats.get("avg_price")
    else:
        min_price = None
        max_price = None
        avg_price = None

    latest = db.fuel_prices.find_one(query, sort=[("timestamp", -1)])

    return {
        "total_records": total_records,
        "countries_count": len(countries),
        "fuel_types_count": len(fuel_types),
        "min_price": min_price,
        "max_price": max_price,
        "avg_price": round(avg_price, 3) if avg_price is not None else None,
        "latest_timestamp": latest["timestamp"].isoformat() if latest else None
    }