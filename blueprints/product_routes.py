"""
==========================================================
MODULE: product_routes.py
==========================================================
Modul ini menangani seluruh proses pengelolaan data produk
untuk sistem toko dan gudang. Fungsionalitas utama:
- Validasi login & role admin
- Mengambil daftar produk toko
- Rekap total stok produk berdasarkan judul
- Mengambil daftar kategori unik untuk dropdown UI

Struktur keamanan:
- Setiap route memverifikasi token login.
- Akses admin hanya melalui fungsi `check_admin`.
- Input disanitasi menggunakan markupsafe.escape.

==========================================================
Author  : Iyan / Team Kapita
Created : November 2025
==========================================================
"""

# ==========================================================
# IMPORTS
# ==========================================================
from flask import Blueprint, request, jsonify, g, redirect, url_for
from markupsafe import escape
from common.mongodb_connection import MongoConnection
from common.session_manager import SessionManager
import traceback
from config import (
    MONGODB_CONNECTION_STRING,
    MONGODB_DATABASE_NAME,
    MONGODB_COLLECTION_PRODUCTS,
    MONGODB_COLLECTION_PRODUCT_GUDANG
)

# ==========================================================
# INISIALISASI BLUEPRINT & KONEKSI DATABASE
# ==========================================================
product_bp = Blueprint("product_bp", __name__)

mongo = MongoConnection(MONGODB_CONNECTION_STRING, MONGODB_DATABASE_NAME)
session_manager = SessionManager()


# ==========================================================
# MIDDLEWARE: VALIDASI LOGIN & ROLE
# ==========================================================
def check_login():
    """
    Middleware untuk memverifikasi token login dari cookie.

    Token diverifikasi menggunakan SessionManager.
    Jika token tidak valid, user diarahkan ke halaman login.

    Returns
    -------
    None | Response
        None jika login valid,
        redirect ke halaman login jika token tidak ada atau invalid.
    """
    try:
        token = request.cookies.get("token")
        if not token:
            return redirect(url_for("auth_bp.login_page"))

        session_data = session_manager.verify_token(token)
        if not session_data:
            return redirect(url_for("auth_bp.login_page"))

        # Simpan user info di global context Flask (g)
        g.user = session_data
        return None
    except Exception as e:
        print(f"[ERROR check_login]: {traceback.format_exc()}")
        return jsonify({"error": "Kesalahan saat memverifikasi login"}), 500


def check_admin():
    """
    Middleware untuk memastikan hanya admin yang bisa mengakses route tertentu.

    Proses:
    -------
    1. Periksa token login via `check_login`
    2. Cek apakah `g.user['role']` adalah "admin"
    3. Jika bukan admin → kembalikan HTTP 403 Forbidden

    Returns
    -------
    None | Response
        None jika role valid, atau JSON error 403 jika bukan admin.
    """
    try:
        auth = check_login()
        if auth:
            return auth

        if g.user.get("role") != "admin":
            return jsonify({"error": "Butuh akses admin!"}), 403
        return None
    except Exception as e:
        print(f"[ERROR check_admin]: {traceback.format_exc()}")
        return jsonify({"error": "Kesalahan saat memverifikasi peran admin"}), 500


# ==========================================================
# ROUTE: AMBIL SEMUA PRODUK DI TOKO
# ==========================================================
@product_bp.route("/api/products", methods=["GET"])
def get_products():
    """
    Mengambil seluruh data produk dari collection `products`.

    Returns
    -------
    JSON
        {
            "status": True,
            "data": [ {...}, {...} ]
        }
    """
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        products = mongo.find(MONGODB_COLLECTION_PRODUCTS, {}, multi=True)
        return jsonify(products)
    except Exception:
        print(f"[ERROR get_products]: {traceback.format_exc()}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat mengambil data produk"
        }), 500


# ==========================================================
# ROUTE: REKAP TOTAL STOK PER PRODUK (GABUNGAN)
# ==========================================================
@product_bp.route("/api/total_stock", methods=["GET"])
def warehouse_summary():
    try:
        pipeline = [
            {
                "$group": {
                    "_id": "$title",
                    "warehouse_id": {"$first": "$warehouse_id"},
                    "total_stock": {"$sum": "$stock_toko"},
                    "author": {"$first": "$author"},
                    "category": {"$first": "$category"},
                    "price": {"$first": "$price"}
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "title": "$_id",
                    "warehouse_id": 1,
                    "author": 1,
                    "category": 1,
                    "price": 1,
                    "total_stock": 1
                }
            },
            {"$sort": {"title": 1}}
        ]

        result = list(mongo.db[MONGODB_COLLECTION_PRODUCTS].aggregate(pipeline))
        return jsonify({
            "status": True,
            "message": "Data stok berhasil direkap",
            "data": result
        })

    except Exception:
        print(f"[ERROR warehouse_summary]: {traceback.format_exc()}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat mengambil data stok gudang"
        }), 500


# ==========================================================
# ROUTE: AMBIL SEMUA KATEGORI UNIK
# ==========================================================
@product_bp.route("/api/category", methods=["GET"])
def get_all_categories():
    """
    Mengambil daftar kategori unik dari koleksi produk di gudang.

    Tujuan:
    -------
    Digunakan sebagai sumber data dropdown (richselect)
    pada form input produk di front-end.

    Returns
    -------
    JSON
        [
            {"id": "Teknologi", "value": "Teknologi"},
            {"id": "Bisnis", "value": "Bisnis"},
            {"id": "Novel", "value": "Novel"}
        ]
    """
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        result = mongo.find(MONGODB_COLLECTION_PRODUCT_GUDANG, {}, multi=True)

        # Ambil semua kategori unik
        categories = set()
        for item in result.get("data", []):
            cat = item.get("category")
            if cat and isinstance(cat, str):
                categories.add(escape(cat.strip()))

        # Format untuk Webix richselect
        response = [{"id": c, "value": c} for c in sorted(categories)]
        return jsonify(response)
    except Exception:
        print(f"[ERROR get_all_categories]: {traceback.format_exc()}")
        return jsonify({
            "status": False,
            "message": "Gagal mengambil kategori"
        }), 500
