"""
==========================================================
MODULE: store_suply_routes.py
==========================================================
"""

from flask import Blueprint, jsonify, request, g, render_template
from markupsafe import escape
from common.mongodb_connection import MongoConnection
from common.session_manager import SessionManager
import datetime
from config import (
    MONGO_COLLECTION_STORE,
    MONGODB_COLLECTION_PRODUCTS,
    MONGODB_COLLECTION_PRODUCT_GUDANG,
    MONGODB_COLLECTION_PRODUK_KELUAR,
    MONGODB_CONNECTION_STRING,
    MONGODB_DATABASE_NAME
)

store_suply_bp = Blueprint("store_suply_bp", __name__)

mongo = MongoConnection(MONGODB_CONNECTION_STRING, MONGODB_DATABASE_NAME)
session_manager = SessionManager()


# ==========================================================
# LOGIN & ROLE CHECK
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
        return jsonify({
            "status": False,
            "message": "Kesalahan saat validasi role"
        }), 500


# ==========================================================
# HALAMAN ADMIN
# ==========================================================
@store_suply_bp.route("/store_suply")
def store_suply_page():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        admin_check = check_admin()
        if admin_check:
            return render_template(
                "akses_admin.html",
                username=g.user["username"],
                role=g.user["role"]
            )

        return render_template(
            "store_suply.html",
            username=g.user["username"],
            role=g.user["role"]
        )
    except Exception as e:
        print(f"[ERROR store_suply_page]: {e}")
        return jsonify({
            "status": False,
            "message": "Gagal memuat halaman supply"
        }), 500


# ==========================================================
# SUPPLY PRODUK GUDANG → TOKO
# ==========================================================
@store_suply_bp.route("/api/suply_to_store/<_id>", methods=["POST"])
def suply_to_store(_id):
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        data = request.get_json(silent=True)
        if not data:
            return jsonify({"status": False, "message": "Body kosong atau bukan JSON"}), 400

        # === Validasi toko ===
        toko_id = escape(str(data.get("toko_id", "")).strip())
        if not toko_id:
            return jsonify({"status": False, "message": "ID toko wajib diisi"}), 400

        store = mongo.find(MONGO_COLLECTION_STORE, {"_id": toko_id})
        if not store or not store.get("data"):
            return jsonify({"status": False, "message": "Store tidak ditemukan"}), 404

        # === Validasi produk gudang ===
        produk_id = escape(str(data.get("_id", "")).strip())
        product_gudang = mongo.find(MONGODB_COLLECTION_PRODUCT_GUDANG, {"_id": produk_id})
        if not product_gudang or not product_gudang.get("data"):
            return jsonify({"status": False, "message": "Produk tidak ditemukan di gudang"}), 404

        product_data = product_gudang["data"]
        if isinstance(product_data, list):
            product_data = product_data[0]

        # === Validasi stok gudang ===
        try:
            current_stock = int(product_data.get("stock_gudang", 0))
            transfer_qty = int(data.get("qty", 0))  # FE masih kirim 'stock'
        except (ValueError, TypeError):
            return jsonify({"status": False, "message": "Stock harus berupa angka"}), 400

        if transfer_qty <= 0:
            return jsonify({"status": False, "message": "Jumlah stok harus > 0"}), 400

        if current_stock < transfer_qty:
            return jsonify({"status": False, "message": "Stok gudang tidak mencukupi"}), 400

        # === Catat transaksi ke produk_keluar ===
        product_keluar = {
            "title": escape(str(product_data.get("title", ""))).strip(),
            "author": escape(str(product_data.get("author", ""))).strip(),
            "category": escape(str(product_data.get("category", ""))).strip(),
            "price": int(product_data.get("price", 0)),
            "stock_keluar": transfer_qty,
            "toko_id": toko_id,
            "added_at": datetime.datetime.utcnow().strftime("%Y-%m-%d")
        }
        mongo.insert(MONGODB_COLLECTION_PRODUK_KELUAR, product_keluar)

        # === Kurangi stok gudang ===
        mongo.update(
            MONGODB_COLLECTION_PRODUCT_GUDANG,
            {"_id": produk_id},
            {"$inc": {"stock_gudang": -transfer_qty}}
        )

        # === Tambahkan ke stok toko ===
        existing_product = mongo.find(MONGODB_COLLECTION_PRODUCTS, {
            "title": product_data.get("title"),
            "author": product_data.get("author"),
            "category": product_data.get("category"),
            "price": product_data.get("price"),
            "toko_id": toko_id
        })

        if existing_product.get("status") and existing_product.get("data"):
            prod = existing_product["data"][0] if isinstance(existing_product["data"], list) else existing_product["data"]
            old_stock = int(prod.get("stock_toko", 0))
            new_stock = old_stock + transfer_qty
            mongo.update(MONGODB_COLLECTION_PRODUCTS, {"_id": prod["_id"]}, {"$set": {"stock_toko": new_stock}})

        else:
            # buat ID baru
            latest = mongo.find(MONGODB_COLLECTION_PRODUCTS, {}, sort=[("_id", -1)], limit=1)
            latest_id_str = None

            if latest.get("status") and latest.get("data"):
                data_field = latest["data"]
                latest_id_str = (
                    data_field[0].get("_id") if isinstance(data_field, list) and len(data_field) > 0
                    else data_field.get("_id") if isinstance(data_field, dict)
                    else None
                )

            max_id = int(latest_id_str[3:]) if latest_id_str and latest_id_str.startswith("PRD") else 0
            new_id = f"PRD{max_id + 1:03d}"

            new_product = {
                "_id": new_id,
                "title": escape(str(product_data.get("title", ""))).strip(),
                "author": escape(str(product_data.get("author", ""))).strip(),
                "category": escape(str(product_data.get("category", ""))).strip(),
                "price": int(product_data.get("price", 0)),
                "stock_toko": transfer_qty,
                "toko_id": toko_id,
                "added_at": datetime.datetime.utcnow().strftime("%Y-%m-%d")
            }
            mongo.insert(MONGODB_COLLECTION_PRODUCTS, new_product)

        return jsonify({
            "status": True,
            "message": "Pengiriman ke toko berhasil"
        }), 200

    except Exception as e:
        print(f"[ERROR suply_to_store]: {e}")
        return jsonify({
            "status": False,
            "message": "Terjadi kesalahan saat proses pengiriman"
        }), 500
