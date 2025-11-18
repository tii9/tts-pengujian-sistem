"""
==========================================================
MODULE: warehouse_routes.py
==========================================================
"""

from flask import Blueprint, jsonify, request, g, redirect, url_for, render_template
from markupsafe import escape
from common.mongodb_connection import MongoConnection
from common.session_manager import SessionManager
import datetime
from config import (
    MONGODB_CONNECTION_STRING,
    MONGODB_DATABASE_NAME,
    MONGODB_COLLECTION_PRODUCT_GUDANG,
    MONGODB_COLLECTION_PRODUK_MASUK,
    MONGODB_COLLECTION_PRODUCTS
)

warehouse_bp = Blueprint("warehouse_bp", __name__)

mongo = MongoConnection(MONGODB_CONNECTION_STRING, MONGODB_DATABASE_NAME)
session_manager = SessionManager()


# ==========================================================
# LOGIN & ADMIN CHECK
# ==========================================================
def check_login():
    try:
        token = request.cookies.get("token")
        if not token:
            return redirect(url_for("auth_bp.login_page"))

        session_data = session_manager.verify_token(token)
        if not session_data:
            return redirect(url_for("auth_bp.login_page"))

        g.user = session_data
        return None
    except Exception as e:
        print(f"[ERROR check_login]: {e}")
        return jsonify({"error": "Kesalahan server saat validasi login"}), 500


def check_admin():
    try:
        login_check = check_login()
        if login_check:
            return login_check

        if g.user.get("role") != "admin":
            return render_template(
                "akses_admin.html",
                username=g.user.get("username", ""),
                role=g.user.get("role", "")
            )
        return None
    except Exception as e:
        print(f"[ERROR check_admin]: {e}")
        return jsonify({"error": "Kesalahan saat validasi role"}), 500


# ==========================================================
# HALAMAN GUDANG
# ==========================================================
@warehouse_bp.route("/gudang")
def warehouse_page():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        admin_check = check_admin()
        if admin_check:
            return admin_check

        return render_template(
            "warehouse.html",
            username=g.user["username"],
            role=g.user["role"]
        )
    except Exception as e:
        print(f"[ERROR warehouse_page]: {e}")
        return jsonify({"status": False, "message": "Gagal memuat halaman gudang"}), 500


# ==========================================================
# GET DATA GUDANG
# ==========================================================
@warehouse_bp.route("/api/stock_gudang", methods=["GET"])
def get_warehouse_stock():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        stock_data = mongo.find(MONGODB_COLLECTION_PRODUCT_GUDANG, {}, multi=True)
        return jsonify(stock_data)
    except Exception as e:
        print(f"[ERROR get_warehouse_stock]: {e}")
        return jsonify({"status": False, "message": "Kesalahan saat mengambil data stok gudang"}), 500


# ==========================================================
# REKAP TOTAL STOK GUDANG
# ==========================================================
@warehouse_bp.route("/api/total_stock", methods=["GET"])
def warehouse_summary():
    try:
        pipeline = [
            {"$group": {
                "_id": "$title",
                "warehouse_id": {"$first": "$warehouse_id"},
                "total_stock": {"$sum": "$stock_gudang"},
                "author": {"$first": "$author"},
                "category": {"$first": "$category"},
                "price": {"$first": "$price"}
            }},
            {"$project": {
                "_id": 0,
                "warehouse_id": 1,
                "title": "$_id",
                "author": 1,
                "category": 1,
                "price": 1,
                "total_stock": 1
            }},
            {"$sort": {"title": 1}}
        ]

        result = list(mongo.db[MONGODB_COLLECTION_PRODUCT_GUDANG].aggregate(pipeline))
        return jsonify({
            "status": True,
            "message": "Data stok gudang berhasil direkap",
            "data": result
        })
    except Exception as e:
        print("[ERROR warehouse_summary]:", e)
        return jsonify({"status": False, "message": "Terjadi kesalahan saat mengambil data"}), 500


# ==========================================================
# TAMBAH PRODUK KE GUDANG
# ==========================================================
@warehouse_bp.route("/api/products", methods=["POST"])
def add_product():
    try:
        auth_check = check_admin()
        if auth_check:
            return auth_check

        data = request.get_json(silent=True)
        if not data:
            return jsonify({"status": False, "message": "Body request kosong"}), 400

        required = ["title", "category", "author", "price", "stock"]
        for f in required:
            if not data.get(f):
                return jsonify({"status": False, "message": f"Field '{f}' wajib diisi"}), 400

        try:
            data["price"] = int(data["price"])
            data["stock"] = int(data["stock"])
        except:
            return jsonify({"status": False, "message": "Price/stock harus berupa angka"}), 400

        # Log produk masuk
        masuk_data = {
            "warehouse_id": "wh001",
            "title": escape(data["title"]),
            "category": escape(data["category"]),
            "author": escape(data["author"]),
            "price": data["price"],
            "stock_masuk": data["stock"],
            "added_at": datetime.datetime.utcnow().strftime("%Y-%m-%d")
        }
        mongo.insert(MONGODB_COLLECTION_PRODUK_MASUK, masuk_data)

        # Cek apakah produk sudah ada
        existing = mongo.find(
            MONGODB_COLLECTION_PRODUCT_GUDANG,
            {
                "title": data["title"],
                "author": data["author"],
                "price": data["price"]
            }
        )

        # Jika sudah ada → update stok_gudang
        if existing.get("status") and existing.get("data"):
            prod = existing["data"]
            old = int(prod.get("stock_gudang", 0))
            new = old + data["stock"]

            mongo.update(
                MONGODB_COLLECTION_PRODUCT_GUDANG,
                {"_id": prod["_id"]},
                {"$set": {"stock_gudang": new}}
            )

            return jsonify({
                "status": True,
                "message": f"Stok '{data['title']}' diperbarui ({old} → {new})",
                "updated_id": prod["_id"]
            }), 200

        # ID baru
        latest = mongo.find(MONGODB_COLLECTION_PRODUCT_GUDANG, {}, sort=[("_id", -1)], limit=1)
        latest_id = None
        if latest.get("data"):
            df = latest["data"]
            latest_id = df[0]["_id"] if isinstance(df, list) else df["_id"]

        max_id = int(latest_id[3:]) if latest_id else 0
        new_id = f"PRD{max_id + 1:03d}"

        new_product = {
            "_id": new_id,
            "warehouse_id": "wh001",
            "title": escape(data["title"]),
            "category": escape(data["category"]),
            "author": escape(data["author"]),
            "price": data["price"],
            "stock_gudang": data["stock"],
            "added_at": datetime.datetime.utcnow().strftime("%Y-%m-%d")
        }

        mongo.insert(MONGODB_COLLECTION_PRODUCT_GUDANG, new_product)

        return jsonify({
            "status": True,
            "message": f"Produk baru '{data['title']}' berhasil ditambahkan",
            "inserted_id": new_id
        }), 201

    except Exception as e:
        print(f"[ERROR add_product]: {e}")
        return jsonify({"status": False, "message": "Terjadi kesalahan saat menambah produk"}), 500


# ==========================================================
# DELETE PRODUK GUDANG
# ==========================================================
@warehouse_bp.route("/api/products/<product_id>", methods=["DELETE"])
def delete_product(product_id):
    try:
        auth_check = check_admin()
        if auth_check:
            return auth_check

        product_id = escape(product_id)
        result = mongo.delete(MONGODB_COLLECTION_PRODUCT_GUDANG, {"_id": product_id})
        return jsonify(result), (200 if result.get("status") else 404)
    except Exception as e:
        print(f"[ERROR delete_product]: {e}")
        return jsonify({"status": False, "message": "Kesalahan saat menghapus produk"}), 500


# ==========================================================
# UPDATE PRODUK GUDANG
# ==========================================================
@warehouse_bp.route("/api/products/<product_id>", methods=["PUT"])
def update_product(product_id):
    try:
        auth_check = check_admin()
        if auth_check:
            return auth_check

        data = request.get_json(silent=True)
        if not data:
            return jsonify({"status": False, "message": "Body request kosong"}), 400

        try:
            data["price"] = int(data["price"])
            data["stock_gudang"] = int(data["stock_gudang"])
        except:
            return jsonify({"status": False, "message": "Price/stock harus angka"}), 400

        update_data = {
            "$set": {
                "_id": escape(data["_id"]),
                "warehouse_id": "wh001",
                "title": escape(data["title"]),
                "category": escape(data["category"]),
                "author": escape(data["author"]),
                "price": data["price"],
                "stock_gudang": data["stock_gudang"]
            }
        }

        result = mongo.update(
            MONGODB_COLLECTION_PRODUCT_GUDANG,
            {"_id": escape(product_id)},
            update_data
        )
        return jsonify(result)

    except Exception as e:
        print(f"[ERROR update_product]: {e}")
        return jsonify({"status": False, "message": "Kesalahan saat update produk"}), 500


# ==========================================================
# LOW STOCK GUDANG
# ==========================================================
@warehouse_bp.route("/api/data_gudang/low_stock")
def wh_low_stock_products_data():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        result = mongo.find(MONGODB_COLLECTION_PRODUCT_GUDANG, {}, multi=True)
        data = result.get("data", [])

        low_stock = [
            p for p in data
            if isinstance(p.get("stock_gudang", 0), (int, float)) and p["stock_gudang"] < 5
        ]

        return jsonify(low_stock)

    except Exception as e:
        print(f"[ERROR wh_low_stock_products_data]: {e}")
        return jsonify({"status": False, "message": "Kesalahan saat mengambil data stok rendah"}), 500
