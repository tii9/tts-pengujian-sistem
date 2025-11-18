"""
==========================================================
MODULE: auth_routes.py
==========================================================
Modul ini menangani semua proses autentikasi untuk aplikasi Flask, 
meliputi:
- Halaman login
- API login (autentikasi user)
- Logout (menghapus token dan mengakhiri sesi)

Struktur keamanan:
- Menggunakan hash password (Werkzeug)
- Menggunakan cookie berbasis token (SessionManager)
- Input disanitasi menggunakan markupsafe.escape
- Setiap interaksi database dilakukan melalui MongoConnection

==========================================================
Author  : Iyan / Team Kapita
Created : November 2025
==========================================================
"""

# ==========================================================
# IMPORTS
# ==========================================================
from flask import (
    Blueprint, request, jsonify, redirect, url_for,
    render_template, make_response, flash
)
from werkzeug.security import check_password_hash
from markupsafe import escape
from common.mongodb_connection import MongoConnection
from common.session_manager import SessionManager
import traceback
from config import (
    MONGODB_COLLECTION_USER,
    MONGO_AUTH_DATABASE,
    MONGODB_CONNECTION_STRING
)

# ==========================================================
# INISIALISASI BLUEPRINT DAN KONEKSI DATABASE
# ==========================================================
auth_bp = Blueprint("auth_bp", __name__)

# Koneksi ke database autentikasi (MongoDB)
auth_mongo = MongoConnection(
    connection_string=MONGODB_CONNECTION_STRING,
    db_name=MONGO_AUTH_DATABASE
)

# Manajer sesi token
session_manager = SessionManager()

# ==========================================================
# UTILITAS INTERNAL
# ==========================================================
def _extract_single_doc(result):
    """
    Ambil satu dokumen dari hasil query MongoDB.

    Parameters
    ----------
    result : dict
        Hasil query dari MongoConnection.find().

    Returns
    -------
    dict | None
        Dokumen pertama jika hasil valid, None jika kosong atau gagal.
    """
    try:
        if not result or not result.get("status") or not result.get("data"):
            return None
        data = result["data"]
        return data[0] if isinstance(data, list) else data
    except Exception:
        print(f"[ERROR _extract_single_doc]: {traceback.format_exc()}")
        return None


def authenticate_user(username, password):
    """
    Melakukan autentikasi user berdasarkan username dan password.

    Tahapan:
    1. Sanitasi input (escape HTML & strip whitespace)
    2. Cari user di MongoDB
    3. Bandingkan password hash
    4. Kembalikan info user jika berhasil

    Parameters
    ----------
    username : str
        Nama pengguna.
    password : str
        Password dalam bentuk teks biasa.

    Returns
    -------
    dict | None
        Informasi user {'username', 'role'} jika valid, None jika gagal.
    """
    try:
        if not username or not password:
            return None

        username = escape(username.strip())
        password = password.strip()

        user_result = auth_mongo.find(MONGODB_COLLECTION_USER, {"username": username})
        user = _extract_single_doc(user_result)
        if not user:
            return None

        # Verifikasi password hash
        if check_password_hash(user["password"], password):
            return {
                "username": user["username"],
                "role": user.get("role", "kasir")
            }
        return None
    except Exception:
        print(f"[ERROR authenticate_user]: {traceback.format_exc()}")
        return None


# ==========================================================
# ROUTE: HALAMAN LOGIN
# ==========================================================
@auth_bp.route("/login")
def login_page():
    """
    Render halaman login (GET /login).

    Returns
    -------
    HTML | JSON
        Template login.html jika sukses,
        atau JSON error jika gagal.
    """
    try:
        return render_template("login.html")
    except Exception:
        print(f"[ERROR login_page]: {traceback.format_exc()}")
        return jsonify({
            "status": False,
            "message": "Gagal memuat halaman login"
        }), 500


# ==========================================================
# ROUTE: API LOGIN
# ==========================================================
@auth_bp.post("/api/login")
def login_api():
    """
    Endpoint untuk memproses autentikasi login.

    Request
    -------
    JSON atau FormData:
        {
            "username": "string",
            "password": "string"
        }

    Response
    --------
    200 OK:
        {
            "success": True,
            "role": "admin/kasir"
        }

    400 Bad Request:
        Jika username/password kosong.

    401 Unauthorized:
        Jika kredensial salah.

    500 Internal Server Error:
        Jika terjadi kesalahan internal.

    Alur:
    -----
    1. Ambil data dari request (JSON/Form)
    2. Sanitasi input
    3. Autentikasi user
    4. Buat token session
    5. Simpan token ke cookie
    """
    try:
        data = request.get_json(silent=True) or request.form
        username = escape((data.get("username") or "").strip())
        password = (data.get("password") or "").strip()

        # Validasi input kosong
        if not username or not password:
            return jsonify({
                "success": False,
                "message": "Username dan password wajib diisi"
            }), 400

        user = authenticate_user(username, password)
        if not user:
            return jsonify({
                "success": False,
                "message": "Username atau password salah"
            }), 401

        # Buat token session (JWT-like)
        token = session_manager.generate_token(**user)

        # Kirim token via cookie HTTP-only
        resp = jsonify({
            "success": True,
            "role": user.get("role", "kasir")
        })
        resp.set_cookie(
            "token",
            token,
            httponly=True,
            samesite="Lax",
            secure=False  # ubah ke True jika pakai HTTPS
        )

        print(f"[LOGIN OK] {username} -> Token generated and sent in cookie.")
        return resp, 200

    except Exception:
        print(f"[ERROR login_api]: {traceback.format_exc()}")
        return jsonify({
            "success": False,
            "message": "Terjadi kesalahan saat proses login"
        }), 500


# ==========================================================
# ROUTE: LOGOUT
# ==========================================================
@auth_bp.route("/logout")
def logout():
    """
    Logout user dan hapus sesi token.

    Langkah-langkah:
    1. Hapus token dari session manager
    2. Hapus cookie 'token' dari browser
    3. Redirect ke halaman login

    Returns
    -------
    Redirect ke /login atau JSON error.
    """
    try:
        flash("Logout berhasil!", "success")

        token = request.cookies.get("token")
        if token:
            session_manager.remove_token(token)

        resp = make_response(redirect(url_for("auth_bp.login_page")))
        resp.delete_cookie("token")

        print("[LOGOUT] Token dihapus dan user diarahkan ke halaman login.")
        return resp
    except Exception:
        print(f"[ERROR logout]: {traceback.format_exc()}")
        return jsonify({
            "status": False,
            "message": "Kesalahan saat logout"
        }), 500
