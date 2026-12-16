"""Uyelik sistemi: yerel SQLite veritabaninda hesaplar, oturumlar, Pro kodlari ve favoriler.

Sifreler PBKDF2-SHA256 (200.000 tur, kullaniciya ozel tuz) ile saklanir; duz sifre hicbir yere yazilmaz.
Ilk kayit olan hesap yonetici olur.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
import time
from datetime import date
from pathlib import Path

SESSION_DAYS = 30
FREE_DAILY_TELEPORTS = 5
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(Exception):
    pass


class UserStore:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock, self.db:
            self.db.executescript(
                """
                PRAGMA foreign_keys = ON;
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    pw_hash BLOB NOT NULL, salt BLOB NOT NULL, plan TEXT NOT NULL DEFAULT 'free',
                    is_admin INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS codes (
                    code TEXT PRIMARY KEY, created_at REAL NOT NULL,
                    used_by INTEGER REFERENCES users(id) ON DELETE SET NULL, used_at REAL);
                CREATE TABLE IF NOT EXISTS usage (
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, day TEXT NOT NULL,
                    teleports INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (user_id, day));
                CREATE TABLE IF NOT EXISTS favorites (
                    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    name TEXT NOT NULL, lat REAL NOT NULL, lng REAL NOT NULL);
                """
            )

    # --- yardimcilar -------------------------------------------------------
    @staticmethod
    def _hash(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)

    def _public(self, row: sqlite3.Row) -> dict:
        used = self.db.execute(
            "SELECT teleports FROM usage WHERE user_id=? AND day=?", (row["id"], date.today().isoformat())
        ).fetchone()
        return {
            "id": row["id"], "name": row["name"], "email": row["email"], "plan": row["plan"],
            "is_admin": bool(row["is_admin"]), "created_at": row["created_at"],
            "teleports_today": used["teleports"] if used else 0,
            "free_limit": FREE_DAILY_TELEPORTS,
        }

    def _new_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO sessions VALUES (?,?,?)", (token, user_id, time.time() + SESSION_DAYS * 86400))
        return token

    # --- hesaplar ----------------------------------------------------------
    def register(self, name: str, email: str, password: str) -> tuple[dict, str]:
        name, email = (name or "").strip(), (email or "").strip().lower()
        if len(name) < 2:
            raise AuthError("Ad en az 2 karakter olmali.")
        if not EMAIL_RE.match(email):
            raise AuthError("Gecerli bir e-posta yaz.")
        if len(password or "") < 6:
            raise AuthError("Sifre en az 6 karakter olmali.")
        salt = secrets.token_bytes(16)
        with self.lock, self.db:
            first = self.db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
            try:
                cur = self.db.execute(
                    "INSERT INTO users (name,email,pw_hash,salt,plan,is_admin,created_at) VALUES (?,?,?,?,?,?,?)",
                    (name, email, self._hash(password, salt), salt, "pro" if first else "free", int(first), time.time()),
                )
            except sqlite3.IntegrityError:
                raise AuthError("Bu e-posta ile zaten bir hesap var.") from None
            token = self._new_session(cur.lastrowid)
            row = self.db.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
            return self._public(row), token

    def login(self, email: str, password: str) -> tuple[dict, str]:
        with self.lock, self.db:
            row = self.db.execute("SELECT * FROM users WHERE email=?", ((email or "").strip().lower(),)).fetchone()
            if not row or not hmac.compare_digest(self._hash(password or "", row["salt"]), row["pw_hash"]):
                time.sleep(0.4)
                raise AuthError("E-posta ya da sifre yanlis.")
            return self._public(row), self._new_session(row["id"])

    def logout(self, token: str | None) -> None:
        if token:
            with self.lock, self.db:
                self.db.execute("DELETE FROM sessions WHERE token=?", (token,))

    def user_for(self, token: str | None) -> dict | None:
        if not token:
            return None
        with self.lock:
            row = self.db.execute(
                "SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires>?",
                (token, time.time()),
            ).fetchone()
            return self._public(row) if row else None

    # --- kullanim sinirlari ------------------------------------------------
    def use_teleport(self, user: dict) -> None:
        """Ucretsiz planda gunluk isinlanma sinirini uygular ve sayaci arttirir."""
        today = date.today().isoformat()
        with self.lock, self.db:
            row = self.db.execute("SELECT teleports FROM usage WHERE user_id=? AND day=?", (user["id"], today)).fetchone()
            used = row["teleports"] if row else 0
            if user["plan"] != "pro" and used >= FREE_DAILY_TELEPORTS:
                raise AuthError(f"Ucretsiz planda gunde {FREE_DAILY_TELEPORTS} isinlanma hakkin var. Pro ile sinirsiz.")
            self.db.execute(
                "INSERT INTO usage (user_id,day,teleports) VALUES (?,?,1) "
                "ON CONFLICT(user_id,day) DO UPDATE SET teleports=teleports+1",
                (user["id"], today),
            )

    # --- Pro kodlari -------------------------------------------------------
    def create_code(self) -> str:
        code = "IK-" + "-".join(secrets.token_hex(2).upper() for _ in range(3))
        with self.lock, self.db:
            self.db.execute("INSERT INTO codes (code, created_at) VALUES (?,?)", (code, time.time()))
        return code

    def list_codes(self) -> list[dict]:
        with self.lock:
            rows = self.db.execute(
                "SELECT c.code, c.created_at, c.used_at, u.email AS used_by FROM codes c "
                "LEFT JOIN users u ON u.id=c.used_by ORDER BY c.created_at DESC LIMIT 50"
            ).fetchall()
            return [dict(r) for r in rows]

    def redeem(self, user: dict, code: str) -> None:
        code = (code or "").strip().upper()
        with self.lock, self.db:
            row = self.db.execute("SELECT used_by, used_at FROM codes WHERE code=?", (code,)).fetchone()
            if not row:
                raise AuthError("Kod bulunamadi.")
            if row["used_at"]:
                raise AuthError("Bu kod daha once kullanilmis.")
            self.db.execute("UPDATE codes SET used_by=?, used_at=? WHERE code=?", (user["id"], time.time(), code))
            self.db.execute("UPDATE users SET plan='pro' WHERE id=?", (user["id"],))

    # --- yonetici ----------------------------------------------------------
    def list_users(self) -> list[dict]:
        with self.lock:
            return [self._public(r) for r in self.db.execute("SELECT * FROM users ORDER BY created_at")]

    def set_plan(self, user_id: int, plan: str) -> None:
        if plan not in ("free", "pro"):
            raise AuthError("Gecersiz plan.")
        with self.lock, self.db:
            self.db.execute("UPDATE users SET plan=? WHERE id=?", (plan, user_id))

    def delete_user(self, admin: dict, user_id: int) -> None:
        if admin["id"] == user_id:
            raise AuthError("Kendi hesabini silemezsin.")
        with self.lock, self.db:
            self.db.execute("DELETE FROM users WHERE id=?", (user_id,))

    # --- favoriler ---------------------------------------------------------
    def favorites(self, user: dict) -> list[dict]:
        with self.lock:
            rows = self.db.execute("SELECT id,name,lat,lng FROM favorites WHERE user_id=? ORDER BY id", (user["id"],))
            return [dict(r) for r in rows]

    def add_favorite(self, user: dict, name: str, lat: float, lng: float) -> None:
        name = (name or "").strip()[:60] or f"{lat:.5f}, {lng:.5f}"
        with self.lock, self.db:
            self.db.execute("INSERT INTO favorites (user_id,name,lat,lng) VALUES (?,?,?,?)", (user["id"], name, lat, lng))

    def delete_favorite(self, user: dict, fav_id: int) -> None:
        with self.lock, self.db:
            self.db.execute("DELETE FROM favorites WHERE id=? AND user_id=?", (fav_id, user["id"]))
