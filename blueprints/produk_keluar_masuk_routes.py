"""
==========================================================
MODULE: produk_keluar_masuk_routes.py
==========================================================
Modul ini mengelola data pergerakan produk:
- Produk keluar (barang dikirim ke toko)
- Produk masuk (barang diterima ke gudang)
- Penghapusan massal data produk masuk / keluar

Fitur utama:
------------
1. Validasi login berbasis token cookie.
2. Pengambilan data produk masuk / keluar.
3. Penghapusan seluruh data untuk reset sistem stok.

Keamanan:
----------
- Setiap endpoint diverifikasi dengan `check_login`.
- Token diverifikasi oleh SessionManager.
- Tidak ada manipulasi langsung tanpa autentikasi.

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
    MONGODB_COLLECTION_PRODUK_KELUAR,
    MONGODB_COLLECTION_PRODUK_MASUK,
    MONGODB_CONNECTION_STRING,
    MONGODB_DATABASE_NAME
)

# ==========================================================
# INISIALISASI BLUEPRINT & KONEKSI DATABASE
# ==========================================================
produk_keluar_masuk_bp = Blueprint("produk_keluar_masuk_bp", __name__)

# Koneksi ke database utama
mongo = MongoConnection(MONGODB_CONNECTION_STRING, MONGODB_DATABASE_NAME)
# Manajer token login
session_manager = SessionManager()


# ==========================================================
# MIDDLEWARE: VALIDASI LOGIN
# ==========================================================
def check_login():
    """
    Memastikan user sudah login dengan memverifikasi token dari cookie.

    Token diverifikasi menggunakan SessionManager. Jika token tidak valid,
    fungsi akan mengembalikan respons JSON 401 (Unauthorized).

    Returns
    -------
    None | Response
        None jika token valid, atau JSON error jika token tidak valid.
    """
    try:
        token = request.cookies.get("token")
        if not token:
            return jsonify({"error": "Unauthorized"}), 401

        session_data = session_manager.verify_token(token)
        if not session_data:
            return jsonify({"error": "Unauthorized"}), 401

        # Simpan user info di context Flask
        g.user = session_data
        return None
    except Exception:
        print(f"[ERROR check_login]: {traceback.format_exc()}")
        return jsonify({"error": "Kesalahan saat memverifikasi login"}), 500


# ==========================================================
# ROUTE: AMBIL DATA PRODUK KELUAR
# ==========================================================
@produk_keluar_masuk_bp.route("/api/produk_keluar", methods=["GET"])
def produk_keluar():
    """
    Mengambil seluruh data dari koleksi `produk_keluar`.

    Digunakan untuk menampilkan riwayat barang yang dikirim keluar
    dari gudang ke toko.

    Returns
    -------
    JSON
        {
            "status": True,
            "data": [
                {"_id": "OUT001", "title": "Buku A", "stock": 3, ...},
                ...
            ]
        }
    """
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        produk_keluar_data = mongo.find(MONGODB_COLLECTION_PRODUK_KELUAR, {}, multi=True)
        return jsonify(produk_keluar_data)
    except Exception:
        print(f"[ERROR produk_keluar]: {traceback.format_exc()}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat mengambil data produk keluar"
        }), 500


# ==========================================================
# ROUTE: AMBIL DATA PRODUK MASUK
# ==========================================================
@produk_keluar_masuk_bp.route("/api/produk_masuk", methods=["GET"])
def produk_masuk():
    """
    Mengambil seluruh data dari koleksi `produk_masuk`.

    Digunakan untuk menampilkan riwayat barang yang masuk ke gudang
    (misalnya hasil restock dari supplier).

    Returns
    -------
    JSON
        {
            "status": True,
            "data": [
                {"_id": "IN001", "title": "Buku B", "stock": 10, ...},
                ...
            ]
        }
    """
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        produk_masuk_data = mongo.find(MONGODB_COLLECTION_PRODUK_MASUK, {}, multi=True)
        return jsonify(produk_masuk_data)
    except Exception:
        print(f"[ERROR produk_masuk]: {traceback.format_exc()}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat mengambil data produk masuk"
        }), 500


# ==========================================================
# ROUTE: HAPUS SEMUA DATA PRODUK MASUK
# ==========================================================
@produk_keluar_masuk_bp.route("/api/hapus_produk_masuk", methods=["DELETE"])
def hapus_produk_masuk():
    """
    Menghapus seluruh data produk masuk dari koleksi `produk_masuk`.

    Biasanya digunakan untuk reset database setelah simulasi atau testing.

    Returns
    -------
    JSON
        {
            "status": True,
            "message": "Semua data produk masuk berhasil dihapus.",
            "result": {...}
        }
    """
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        result = mongo.delete(MONGODB_COLLECTION_PRODUK_MASUK, {})
        return jsonify({
            "status": True,
            "message": "Semua data produk masuk berhasil dihapus.",
            "result": result
        }), 200
    except Exception:
        print(f"[ERROR hapus_produk_masuk]: {traceback.format_exc()}")
        return jsonify({
            "status": False,
            "message": "Terjadi kesalahan saat menghapus data produk masuk."
        }), 500


# ==========================================================
# ROUTE: HAPUS SEMUA DATA PRODUK KELUAR
# ==========================================================
@produk_keluar_masuk_bp.route("/api/hapus_produk_keluar", methods=["DELETE"])
def hapus_produk_keluar():
    """
    Menghapus seluruh data produk keluar dari koleksi `produk_keluar`.

    Sama seperti `hapus_produk_masuk`, digunakan untuk reset sistem atau testing.

    Returns
    -------
    JSON
        {
            "status": True,
            "message": "Semua data produk keluar berhasil dihapus.",
            "deleted_count": 42
        }
    """
    try:
        auth_check = check_login()
        if auth_check:
            return auth_check

        result = mongo.db[MONGODB_COLLECTION_PRODUK_KELUAR].delete_many({})
        deleted_count = getattr(result, "deleted_count", 0)
        return jsonify({
            "status": True,
            "message": "Semua data produk keluar berhasil dihapus.",
            "deleted_count": deleted_count
        }), 200
    except Exception:
        print(f"[ERROR hapus_produk_keluar]: {traceback.format_exc()}")
        return jsonify({
            "status": False,
            "message": "Terjadi kesalahan saat menghapus data produk keluar."
        }), 500
