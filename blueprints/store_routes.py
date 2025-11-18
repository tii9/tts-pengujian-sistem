"""
==========================================================
MODULE: store_routes.py
==========================================================
"""

from flask import Blueprint, jsonify, request, g, render_template
from markupsafe import escape
from common.mongodb_connection import MongoConnection
from common.session_manager import SessionManager
from config import (
    MONGO_COLLECTION_STORE,
    MONGODB_COLLECTION_PRODUCTS,
    MONGODB_CONNECTION_STRING,
    MONGODB_DATABASE_NAME
)

store_bp = Blueprint("store_bp", __name__)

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
        return jsonify({"error": "Kesalahan server saat validasi login"}), 500


# ==========================================================
# HALAMAN TOKO
# ==========================================================
@store_bp.route("/toko")
def store_page():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        return render_template(
            "toko.html",
            username=g.user.get("username", ""),
            role=g.user.get("role", "")
        )
    except Exception as e:
        print(f"[ERROR store_page]: {e}")
        return jsonify({
            "status": False,
            "message": "Gagal memuat halaman toko"
        }), 500


# ==========================================================
# AMBIL SEMUA TOKO
# ==========================================================
@store_bp.route("/api/toko", methods=["GET"])
def get_all_stores():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        result = mongo.find(MONGO_COLLECTION_STORE, {}, multi=True)
        data = result.get("data", [])

        clean_data = [
            {
                "id": escape(str(store.get("_id", ""))),
                "value": escape(str(store.get("name", "")))
            }
            for store in data
        ]
        return jsonify(clean_data)
    except Exception as e:
        print(f"[ERROR get_all_stores]: {e}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat mengambil data toko"
        }), 500


# ==========================================================
# DETAIL TOKO BY ID
# ==========================================================
@store_bp.route("/api/toko/<toko_id>", methods=["GET"])
def get_store_by_id(toko_id):
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        toko_id = escape(str(toko_id))
        result = mongo.find(MONGO_COLLECTION_STORE, {"_id": toko_id}, multi=True)
        return jsonify(result)
    except Exception as e:
        print(f"[ERROR get_store_by_id]: {e}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat mengambil data toko"
        }), 500


# ==========================================================
# PRODUK TOKO BY ID TOKO
# ==========================================================
@store_bp.route("/api/produk_toko/<toko_id>", methods=["GET"])
def get_store_products(toko_id):
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        toko_id = escape(str(toko_id))
        result = mongo.find(MONGODB_COLLECTION_PRODUCTS, {"toko_id": toko_id}, multi=True)
        return jsonify(result)
    except Exception as e:
        print(f"[ERROR get_store_products]: {e}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat mengambil data produk toko"
        }), 500


# ==========================================================
# DELETE PRODUK TOKO
# ==========================================================
@store_bp.route("/api/products_toko/<product_id>", methods=["DELETE"])
def delete_product(product_id):
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        product_id = escape(str(product_id))
        result = mongo.delete(MONGODB_COLLECTION_PRODUCTS, {"_id": product_id})
        status_code = 200 if result.get("status") else 404
        return jsonify(result), status_code
    except Exception as e:
        print(f"[ERROR delete_product]: {e}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat menghapus produk"
        }), 500


# ==========================================================
# UPDATE PRODUK TOKO
# ==========================================================
@store_bp.route("/api/products_toko/<product_id>", methods=["PUT"])
def update_product(product_id):
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        data = request.get_json(silent=True)
        if not data:
            return jsonify({"status": False, "message": "Body request kosong"}), 400

        try:
            data["price"] = int(data.get("price", 0))
            data["stock_toko"] = int(data.get("stock_toko", 0)) 
        except (ValueError, TypeError):
            return jsonify({
                "status": False,
                "message": "Price/Stock_toko harus berupa angka"
            }), 400

        update_data = {
            "$set": {
                "_id": escape(data.get("_id", "")),
                "warehouse_id": "wh001",
                "title": escape(data.get("title", "")),
                "category": escape(data.get("category", "")),
                "author": escape(data.get("author", "")),
                "price": data["price"],
                "stock_toko": data["stock_toko"]
            }
        }

        result = mongo.update(MONGODB_COLLECTION_PRODUCTS, {"_id": escape(str(product_id))}, update_data)
        return jsonify(result)
    except Exception as e:
        print(f"[ERROR update_product]: {e}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat memperbarui produk"
        }), 500


# ==========================================================
# HITUNG PRODUK LOW STOCK (<5)
# ==========================================================
@store_bp.route("/api/produk_toko/low_stock", methods=["GET"])
def get_low_stock_products():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        result = mongo.find(MONGODB_COLLECTION_PRODUCTS, {}, multi=True)
        data = result.get("data", [])

        low_stock_count = sum(
            1 for p in data
            if isinstance(p.get("stock_toko", 0), (int, float)) and p.get("stock_toko", 0) < 5
        )

        return jsonify(low_stock_count)
    except Exception as e:
        print(f"[ERROR get_low_stock_products]: {e}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat menghitung produk stok rendah"
        }), 500


# ==========================================================
# DATA PRODUK LOW STOCK (<5)
# ==========================================================
@store_bp.route("/api/produk_toko/data/low_stock", methods=["GET"])
def get_low_stock_products_data():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        result = mongo.find(MONGODB_COLLECTION_PRODUCTS, {}, multi=True)
        data = result.get("data", [])

        low_stock_data = [
            p for p in data
            if isinstance(p.get("stock_toko", 0), (int, float)) and p.get("stock_toko", 0) < 5
        ]

        return jsonify(low_stock_data)
    except Exception as e:
        print(f"[ERROR get_low_stock_products_data]: {e}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat mengambil data produk low stock"
        }), 500
