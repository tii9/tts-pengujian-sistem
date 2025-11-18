from flask import Flask, render_template, g, redirect, url_for
from common.mongodb_connection import MongoConnection
from common.session_manager import SessionManager
from config import (
    MONGODB_CONNECTION_STRING,
    MONGODB_DATABASE_NAME,
    MONGO_AUTH_DATABASE
)

# ==========================================================
#  INISIALISASI APP & CONFIG
# ==========================================================
app = Flask(__name__)
app.secret_key = "demo_session_kapita"

# Cookie session policy (pastikan aman di mode HTTPS)
app.config.update(
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=False  # ubah ke True kalau sudah di-deploy pakai HTTPS
)

# ==========================================================
#  KONEKSI DATABASE
# ==========================================================
mongo = MongoConnection(
    connection_string=MONGODB_CONNECTION_STRING,
    db_name=MONGODB_DATABASE_NAME
)

auth_mongo = MongoConnection(
    connection_string=MONGODB_CONNECTION_STRING,
    db_name=MONGO_AUTH_DATABASE
)

session_manager = SessionManager()

# ==========================================================
#  REGISTER BLUEPRINTS
# ==========================================================
from blueprints.auth_routes import auth_bp
from blueprints.product_routes import product_bp
from blueprints.store_routes import store_bp
from blueprints.warehouse_routes import warehouse_bp
from blueprints.store_suply_routes import store_suply_bp
from blueprints.dashboard_routes import dashboard_bp
from blueprints.produk_keluar_masuk_routes import produk_keluar_masuk_bp
from blueprints.request import request_bp

app.register_blueprint(auth_bp)
app.register_blueprint(product_bp)
app.register_blueprint(store_bp)
app.register_blueprint(warehouse_bp)
app.register_blueprint(store_suply_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(produk_keluar_masuk_bp)
app.register_blueprint(request_bp)

# ==========================================================
#  ROUTE: DASHBOARD UTAMA
# ==========================================================
@app.get("/")
def index_page():
    """Halaman utama (Dashboard Admin/Staff)."""
    token = session_manager.get_token_from_request()
    session_data = session_manager.verify_token(token)

    if not session_data:
        return redirect(url_for("auth_bp.login_page"))

    g.user = session_data

    if g.user.get("role") == "staff":
        return render_template("Dashboard_Staff.html",
                               username=g.user["username"],
                               role=g.user["role"])

    return render_template("Dashboard.html",
                           username=g.user["username"],
                           role=g.user["role"])


# ==========================================================
#  ENTRY POINT
# ==========================================================
if __name__ == "__main__":
    app.run(debug=True)
