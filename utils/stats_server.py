from flask import Flask, request, jsonify
import json

app = Flask(__name__)

@app.route("/restockstats", methods=["GET"])
def restock_stats():
    try:
        with open("restock_insights.json", "r") as f:
            data = json.load(f)

        top_stores = sorted(data["restocks_by_store"].items(), key=lambda x: x[1], reverse=True)[:3]
        top_products = sorted(data["restocks_by_product"].items(), key=lambda x: x[1], reverse=True)[:3]

        message = (
            f"📊 **Restock Stats**\n"
            f"Total Checks: {data['total_checks']}\n"
            f"Average Latency: {data['average_latency_ms']} ms\n\n"
            f"🏪 **Top Stores:**\n" +
            "\n".join([f"{store}: {count}" for store, count in top_stores]) +
            "\n\n📦 **Top Products:**\n" +
            "\n".join([f"{sku}: {count}" for sku, count in top_products])
        )

        return jsonify({"content": message})

    except Exception as e:
        return jsonify({"content": f"❌ Error loading stats: {str(e)}"}), 500

if __name__ == "__main__":
    app.run(port=5000)