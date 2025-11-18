import jwt
from datetime import datetime, timedelta
from common.mongodb_connection import MongoConnection
from config import (
    MONGODB_CONNECTION_STRING,
    MONGO_AUTH_DATABASE,
    MONGODB_COLLECTION_SESSIONS
)


class SessionManager:
    """
    Mengelola autentikasi berbasis JWT dan penyimpanan session di MongoDB.
    """

    def __init__(self):
        self.auth_mongo = MongoConnection(
            connection_string=MONGODB_CONNECTION_STRING,
            db_name=MONGO_AUTH_DATABASE
        )
        self.secret_key = "secret_key_kapita_2025"  # ganti di .env saat production

    # ==========================================================
    #  Generate Token & Simpan Session
    # ==========================================================
    def generate_token(self, username: str, role: str) -> str:
        """
        Membuat JWT token untuk user dan menyimpannya ke koleksi session.
        Token berlaku 24 jam.
        """
        now = datetime.utcnow()
        expires_at = now + timedelta(hours=24)

        payload = {
            "username": username,
            "role": role,
            "iat": now.timestamp(),   # issued at (float UNIX time)
            "exp": expires_at.timestamp()  # expiry (float UNIX time)
        }

        token = jwt.encode(payload, self.secret_key, algorithm="HS256")
        token_str = token if isinstance(token, str) else token.decode("utf-8")

        # Simpan session
        session_data = {
            "username": username,
            "role": role,
            "token": token_str,
            "created_at": now,
            "expires_at": expires_at
        }

        # Hapus sesi lama agar hanya 1 aktif per user
        self.auth_mongo.delete(MONGODB_COLLECTION_SESSIONS, {"username": username})

        # Simpan sesi baru
        self.auth_mongo.insert(MONGODB_COLLECTION_SESSIONS, session_data)

        return token_str

    # ==========================================================
    #  Verifikasi Token
    # ==========================================================
    def verify_token(self, token: str):
        """
        Verifikasi validitas token JWT dan cocokkan dengan database session.
        Mengembalikan payload user jika valid, None jika invalid/expired.
        """
        if not token:
            print("[SessionManager] No token provided")
            return None

        try:
            # Decode token
            payload = jwt.decode(token, self.secret_key, algorithms=["HS256"])

            # Cek apakah token masih ada di DB (belum logout)
            session = self.auth_mongo.find(MONGODB_COLLECTION_SESSIONS, {"token": token})
            if not session.get("status") or not session.get("data"):
                print(f"[SessionManager] Session not found in DB for token {token[:10]}...")
                return None

            # Pastikan token belum expired (double check)
            exp_timestamp = payload.get("exp")
            if exp_timestamp and datetime.utcnow().timestamp() > exp_timestamp:
                print("[SessionManager] Token expired (timestamp check)")
                self.remove_token(token)
                return None

            return payload

        except jwt.ExpiredSignatureError:
            print("[SessionManager] Token expired (JWT ExpiredSignatureError)")
            self.remove_token(token)
            return None

        except jwt.InvalidTokenError as err:
            print(f"[SessionManager] Invalid token: {err}")
            return None

        except Exception as e:
            print(f"[SessionManager] Unexpected verification error: {e}")
            return None

    # ==========================================================
    #  Logout / Hapus Token
    # ==========================================================
    def remove_token(self, token: str):
        """
        Menghapus token tertentu dari koleksi session (logout).
        """
        if not token:
            return
        self.auth_mongo.delete(MONGODB_COLLECTION_SESSIONS, {"token": token})
        print(f"[SessionManager] Token removed: {token[:10]}...")

    # ==========================================================
    #  Ambil Token dari Cookies Flask
    # ==========================================================
    def get_token_from_request(self):
        """
        Mengambil token langsung dari cookies Flask request.
        """
        from flask import request
        try:
            return request.cookies.get("token")
        except Exception as e:
            print(f"[SessionManager] Error get_token_from_request: {e}")
            return None


# ==========================================================
#  Testing Langsung (opsional)
# ==========================================================
if __name__ == "__main__":
    sm = SessionManager()
    token = sm.generate_token("admin_test", "admin")
    print("Generated Token:", token)
    payload = sm.verify_token(token)
    print("Verified Payload:", payload)
