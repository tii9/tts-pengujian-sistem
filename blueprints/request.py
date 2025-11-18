"""
==========================================================
MODULE: request_routes.py
==========================================================
Modul ini mengatur proses *request stok produk* antara toko dan gudang.
==========================================================
"""

from flask import Blueprint, jsonify, request, g
from markupsafe import escape
from common.mongodb_connection import MongoConnection
from common.session_manager import SessionManager
import datetime
from config import (
    MONGODB_COLLECTION_REQUEST,
    MONGODB_CONNECTION_STRING,
    MONGODB_DATABASE_NAME
)

request_bp = Blueprint("request_bp", __name__)

mongo = MongoConnection(MONGODB_CONNECTION_STRING, MONGODB_DATABASE_NAME)
session_manager = SessionManager()


# ==========================================================
# LOGIN VALIDATION
# ==========================================================
def check_login():
    try:
        token = request.cookies.get("token")
        if not token:
            return jsonify({"error": "Unauthorized"}), 401

        session_data = session_manager.verify_token(token)
        if not session_data:
            return jsonify({"error": "Unauthorized"}), 401

        g.user = session_data
        return None
    except Exception as e:
        print(f"[ERROR check_login]: {e}")
        return jsonify({"error": "Kesalahan saat memverifikasi login"}), 500


# ==========================================================
# POST REQUEST STOCK
# ==========================================================
@request_bp.route("/api/req_product", methods=["POST"])
def add_product_request():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        data = request.get_json(silent=True)
        if not data:
            return jsonify({"status": False, "message": "Request body kosong"}), 400

        title = escape(str(data.get("title", ""))).strip()
        category = escape(str(data.get("category", ""))).strip()
        author = escape(str(data.get("author", ""))).strip()

        try:
            price = int(data.get("price", 0))
            req = int(data.get("req", 0))  # frontend masih kirim 'stock'
        except (ValueError, TypeError):
            return jsonify({
                "status": False,
                "message": "Nilai price dan req harus berupa angka"
            }), 400

        if price < 0 or req < 0:
            return jsonify({
                "status": False,
                "message": "Nilai price dan req tidak boleh negatif"
            }), 400

        # Ambil ID terakhir
        max_id = 0
        latest_product_result = mongo.find(
            MONGODB_COLLECTION_REQUEST,
            {},
            sort=[("_id", -1)],
            limit=1
        )

        latest_id_str = None
        if latest_product_result.get("status") and latest_product_result.get("data"):
            data_field = latest_product_result["data"]
            if isinstance(data_field, list) and len(data_field) > 0:
                latest_id_str = data_field[0].get("_id")
            elif isinstance(data_field, dict):
                latest_id_str = data_field.get("_id")

        if latest_id_str and isinstance(latest_id_str, str) and latest_id_str.startswith("REQ"):
            try:
                max_id = int(latest_id_str[3:])
            except ValueError:
                max_id = 0

        new_id = f"REQ{max_id + 1:03d}"

        new_request = {
            "_id": new_id,
            "warehouse_id": "wh001",
            "title": title,
            "category": category,
            "author": author,
            "price": price,
            "req": req,
            "added_at": datetime.datetime.utcnow().strftime("%Y-%m-%d")
        }

        try:
            insert_result = mongo.insert(MONGODB_COLLECTION_REQUEST, new_request)
            print("[INSERT Request Stock]:", insert_result)
        except Exception as e:
            print("[ERROR INSERT request_stock]:", e)
            return jsonify({
                "status": False,
                "message": "Gagal menyimpan data ke MongoDB."
            }), 500

        return jsonify({
            "status": True,
            "message": f"Request stok '{title}' berhasil ditambahkan.",
            "inserted_id": new_id
        }), 201

    except Exception as e:
        print(f"[ERROR add_product_request]: {e}")
        return jsonify({
            "status": False,
            "message": "Kesalahan server saat menambah request"
        }), 500


# ==========================================================
# GET ALL REQUESTS
# ==========================================================
@request_bp.route("/api/request_data", methods=["GET"])
def get_all_requests():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        data = mongo.find(MONGODB_COLLECTION_REQUEST, {}, multi=True)

        # Bersihkan data lama yang masih pakai 'stock'
        for item in data.get("data", []):
            if "stock" in item:
                item["req"] = item.pop("stock")

        return jsonify(data)

    except Exception as e:
        print(f"[ERROR get_all_requests]: {e}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat mengambil data request"
        }), 500
