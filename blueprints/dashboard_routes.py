"""
==========================================================
MODULE: dashboard_routes.py
==========================================================
Modul ini menangani *data ringkasan (summary)* untuk tampilan dashboard admin
atau kasir. Fungsionalitas utama:
- Menampilkan total toko
- Menampilkan total produk di gudang
- Menghitung produk dengan stok rendah di toko maupun gudang
- Memverifikasi sesi login dengan token cookie (middleware)

Struktur keamanan:
- Setiap endpoint membutuhkan validasi login (`check_login`)
- Data diambil melalui wrapper MongoConnection
- Semua output dalam format JSON API

==========================================================
Author  : Iyan / Team Kapita
Created : November 2025
==========================================================
"""

# ==========================================================
# IMPORTS
# ==========================================================
from flask import Blueprint, jsonify, request, g
from markupsafe import escape
from common.mongodb_connection import MongoConnection
from common.session_manager import SessionManager
import traceback
from config import (
    MONGO_COLLECTION_STORE,
    MONGODB_COLLECTION_PRODUCTS,
    MONGODB_COLLECTION_PRODUCT_GUDANG,
    MONGODB_CONNECTION_STRING,
    MONGODB_DATABASE_NAME
)

# ==========================================================
# INISIALISASI BLUEPRINT & KONEKSI DATABASE
# ==========================================================
dashboard_bp = Blueprint("dashboard_bp", __name__)

# Inisialisasi koneksi ke MongoDB
mongo = MongoConnection(MONGODB_CONNECTION_STRING, MONGODB_DATABASE_NAME)

# Inisialisasi session/token manager
session_manager = SessionManager()


# ==========================================================
# MIDDLEWARE: VALIDASI LOGIN
# ==========================================================
def check_login():
    """
    Middleware untuk memeriksa apakah user sudah login.

    Validasi dilakukan berdasarkan token yang disimpan di cookie.
    Token diverifikasi melalui SessionManager.

    Returns
    -------
    None | (Response, int)
        None jika user valid dan login berhasil diverifikasi.
        Response JSON 401 jika tidak ada/invalid token.
    """
    try:
        token = request.cookies.get("token")
        if not token:
            return jsonify({"error": "Unauthorized"}), 401

        session_data = session_manager.verify_token(token)
        if not session_data:
            return jsonify({"error": "Unauthorized"}), 401

        # Simpan informasi user di context global Flask
        g.user = session_data
        return None
    except Exception:
        print(f"[ERROR check_login]: {traceback.format_exc()}")
        return jsonify({
            "error": "Kesalahan saat memverifikasi login"
        }), 500


# ==========================================================
# ROUTE: DATA STATISTIK DASHBOARD
# ==========================================================
@dashboard_bp.route("/api/dashboard_counts")
def dashboard_counts():
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        # Ambil data
        toko_data = mongo.find(MONGO_COLLECTION_STORE, {}, multi=True)
        gudang_data = mongo.find(MONGODB_COLLECTION_PRODUCT_GUDANG, {}, multi=True)
        toko_produk = mongo.find(MONGODB_COLLECTION_PRODUCTS, {}, multi=True)

        # Konversi data
        stores = toko_data.get("data", []) if toko_data.get("status") else []
        gudang_items = gudang_data.get("data", []) if gudang_data.get("status") else []
        toko_items = toko_produk.get("data", []) if toko_produk.get("status") else []

        # Hitung total
        total_toko = len(stores)
        total_produk_gudang = len(gudang_items)

        # Hitung low stock toko (<5) pakai stock_toko
        total_low_stock = len([
            item for item in toko_items
            if isinstance(item.get("stock_toko", 0), (int, float))
            and item.get("stock_toko", 0) < 5
        ])

        # Hitung low stock gudang (<5) pakai stock_gudang
        wh_low_stock = len([
            item for item in gudang_items
            if isinstance(item.get("stock_gudang", 0), (int, float))
            and item.get("stock_gudang", 0) < 5
        ])

        return jsonify({
            "total_toko": total_toko,
            "total_produk_gudang": total_produk_gudang,
            "total_low_stock": total_low_stock,
            "wh_low_stock": wh_low_stock
        })

    except Exception:
        print(f"[ERROR dashboard_counts]: {traceback.format_exc()}")
        return jsonify({
            "status": False,
            "message": "Terjadi kesalahan saat mengambil data dashboard"
        }), 500

