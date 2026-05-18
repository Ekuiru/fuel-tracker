from datetime import datetime
from flask import Flask, jsonify, request, render_template
from db.init_db import init_db
from db.mongo import db
from config import Config
from services.stats import get_summary_stats, build_query
from services.csv_loader import load_csv_data
from services.real_source_loader import load_real_source_openvan

app = Flask(__name__)
app.config.from_object(Config)

init_db()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/api/load-real-source", methods=["POST"])
def load_real_source():
    try:
        result = load_real_source_openvan()
        return jsonify(result)
    except Exception as e:
        db.etl_runs.insert_one({
            "source": "openvan",
            "filename": "api_fuel_prices",
            "inserted": 0,
            "skipped": 0,
            "errors_count": 1,
            "error_message": str(e),
            "run_at": datetime.utcnow()
        })
        return jsonify({"error": str(e)}), 500

@app.route("/api/upload-csv", methods=["POST"])
def upload_csv():
    if "file" not in request.files:
        return jsonify({"error": "Файл не передан"}), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"error": "Файл не выбран"}), 400

    if not file.filename.lower().endswith(".csv"):
        return jsonify({"error": "Разрешен только CSV"}), 400

    result = load_csv_data(file)
    return jsonify(result)

@app.route("/api/delete/all", methods=["POST"])
def delete_all():
    prices_result = db.fuel_prices.delete_many({})
    etl_result = db.etl_runs.delete_many({})
    countries_result = db.countries.delete_many({})

    return jsonify({
        "deleted_prices": prices_result.deleted_count,
        "deleted_etl_runs": etl_result.deleted_count,
        "deleted_countries": countries_result.deleted_count
    })

@app.route("/api/countries")
def get_countries():
    countries = db.fuel_prices.distinct("metadata.country")
    countries = sorted([c for c in countries if c])
    return jsonify(countries)

@app.route("/api/prices")
def get_prices():
    country = request.args.get("country")
    fuel_type = request.args.get("fuel_type")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    query = build_query(country, fuel_type, date_from, date_to)

    docs = list(
        db.fuel_prices.find(query, {"_id": 0})
        .sort("timestamp", -1)
        .limit(200)
    )

    for doc in docs:
        doc["timestamp"] = doc["timestamp"].isoformat()
        doc["loaded_at"] = doc["loaded_at"].isoformat()

    return jsonify(docs)

@app.route("/api/stats/summary")
def stats_summary():
    country = request.args.get("country")
    fuel_type = request.args.get("fuel_type")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    return jsonify(
        get_summary_stats(
            country=country,
            fuel_type=fuel_type,
            date_from=date_from,
            date_to=date_to
        )
    )

@app.route("/api/stats/trends")
def stats_trends():
    country = request.args.get("country")
    fuel_type = request.args.get("fuel_type")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    query = build_query(country, fuel_type, date_from, date_to)

    pipeline = [
        {"$match": query},
        {"$sort": {"timestamp": 1}},
        {
            "$project": {
                "_id": 0,
                "timestamp": 1,
                "price": 1,
                "country": "$metadata.country",
                "fuel_type": "$metadata.fuel_type"
            }
        }
    ]

    docs = list(db.fuel_prices.aggregate(pipeline))

    for doc in docs:
        doc["timestamp"] = doc["timestamp"].isoformat()

    return jsonify(docs)

@app.route("/api/stats/by-country")
def stats_by_country():
    fuel_type = request.args.get("fuel_type")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    query = build_query(country=None, fuel_type=fuel_type, date_from=date_from, date_to=date_to)

    pipeline = [
        {"$match": query},
        {
            "$group": {
                "_id": "$metadata.country",
                "avg_price": {"$avg": "$price"},
                "min_price": {"$min": "$price"},
                "max_price": {"$max": "$price"},
                "records_count": {"$sum": 1}
            }
        },
        {"$sort": {"avg_price": -1}},
        {"$limit": 10}
    ]

    docs = list(db.fuel_prices.aggregate(pipeline))

    result = []
    for doc in docs:
        result.append({
            "country": doc["_id"],
            "avg_price": round(doc["avg_price"], 3),
            "min_price": round(doc["min_price"], 3),
            "max_price": round(doc["max_price"], 3),
            "records_count": doc["records_count"]
        })

    return jsonify(result)

@app.route("/api/etl/runs")
def etl_runs():
    docs = list(
        db.etl_runs.find({}, {"_id": 0})
        .sort("run_at", -1)
        .limit(20)
    )

    for doc in docs:
        if "run_at" in doc:
            doc["run_at"] = doc["run_at"].isoformat()

    return jsonify(docs)

@app.route("/api/delete/batch", methods=["POST"])
def delete_batch():
    data = request.get_json(silent=True) or {}
    batch_id = data.get("batch_id")

    if not batch_id:
        return jsonify({"error": "Не указан batch_id"}), 400

    prices_result = db.fuel_prices.delete_many({"batch_id": batch_id})
    etl_result = db.etl_runs.delete_many({"batch_id": batch_id})

    return jsonify({
        "deleted_prices": prices_result.deleted_count,
        "deleted_etl_runs": etl_result.deleted_count
    })

if __name__ == "__main__":
    app.run(debug=Config.FLASK_DEBUG)