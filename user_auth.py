"""User authentication, registration, and DJ profile store.

Provides SQLite-backed account persistence, PBKDF2 password hashing via
Werkzeug, profile preferences, and acoustic taste summaries.
"""

from dataclasses import dataclass
import sqlite3
import threading
from typing import Dict, List, Optional

from werkzeug.security import check_password_hash, generate_password_hash


@dataclass(frozen=True)
class UserProfile:
    """Represents a registered DJ user account and profile preferences."""

    user_id: int
    username: str
    email: str
    display_name: str
    bio: str
    favorite_genre: str
    default_preset_id: str
    avatar_color: str
    created_at: str

    def to_dict(self) -> Dict[str, object]:
        """Serialize safe public user profile fields (excluding password hash)."""
        return {
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "display_name": self.display_name,
            "bio": self.bio,
            "favorite_genre": self.favorite_genre,
            "default_preset_id": self.default_preset_id,
            "avatar_color": self.avatar_color,
            "created_at": self.created_at,
        }


class UserStore:
    """Thread-safe SQLite repository for user registration, login, and profiles."""

    def __init__(self, db_path: str = "dj_engine.db") -> None:
        """Initialize the SQLite user table and seed a demo DJ account."""
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._init_db()
        self._ensure_demo_user()

    def _init_db(self) -> None:
        """Create users table if it does not already exist."""
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    bio TEXT NOT NULL DEFAULT '',
                    favorite_genre TEXT NOT NULL DEFAULT 'Melodic House',
                    default_preset_id TEXT NOT NULL DEFAULT 'late-night-drive',
                    avatar_color TEXT NOT NULL DEFAULT '#1db954',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def _ensure_demo_user(self) -> None:
        """Seed a ready-to-use demo account if no demo user exists yet."""
        if self.get_by_username("dj_demo") is None:
            self.register_user(
                username="dj_demo",
                email="demo@spotifyaidj.local",
                password="password123",
                display_name="DJ Nova (Demo)",
                favorite_genre="Melodic House",
                bio="Exploring harmonic transitions and real-time BPM curves.",
            )

    def _row_to_profile(self, row: tuple) -> UserProfile:
        """Convert a database tuple into a UserProfile dataclass."""
        return UserProfile(
            user_id=row[0],
            username=row[1],
            email=row[2],
            display_name=row[4],
            bio=row[5],
            favorite_genre=row[6],
            default_preset_id=row[7],
            avatar_color=row[8],
            created_at=str(row[9]),
        )

    def register_user(
        self,
        username: str,
        email: str,
        password: str,
        display_name: Optional[str] = None,
        favorite_genre: str = "Melodic House",
        bio: str = "",
        avatar_color: str = "#1db954",
    ) -> UserProfile:
        """Validate inputs, hash password, and create a new user account."""
        clean_username = username.strip().lower()
        clean_email = email.strip().lower()
        if len(clean_username) < 3:
            raise ValueError("Username must be at least 3 characters.")
        if "@" not in clean_email or "." not in clean_email:
            raise ValueError("Please enter a valid email address.")
        if len(password) < 6:
            raise ValueError("Password must be at least 6 characters.")

        clean_display = (display_name or clean_username).strip() or clean_username
        pw_hash = generate_password_hash(password)

        with self._lock:
            existing = self._conn.execute(
                "SELECT id FROM users WHERE username = ? OR email = ?",
                (clean_username, clean_email),
            ).fetchone()
            if existing is not None:
                raise ValueError("Username or email is already registered.")

            with self._conn:
                cursor = self._conn.execute(
                    """
                    INSERT INTO users (
                        username, email, password_hash, display_name,
                        bio, favorite_genre, default_preset_id, avatar_color
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clean_username,
                        clean_email,
                        pw_hash,
                        clean_display,
                        bio.strip(),
                        favorite_genre.strip() or "Melodic House",
                        "late-night-drive",
                        avatar_color,
                    ),
                )
            user_id = int(cursor.lastrowid)
            created = self.get_by_id(user_id)
            assert created is not None
            return created

    def authenticate(self, identifier: str, password: str) -> Optional[UserProfile]:
        """Verify username or email and password, returning profile on match."""
        clean_id = identifier.strip().lower()
        if not clean_id or not password:
            return None
        with self._lock:
            row = self._conn.execute(
                """
                SELECT id, username, email, password_hash, display_name,
                       bio, favorite_genre, default_preset_id, avatar_color,
                       created_at
                FROM users
                WHERE username = ? OR email = ?
                """,
                (clean_id, clean_id),
            ).fetchone()
        if row is None or not check_password_hash(row[3], password):
            return None
        return self._row_to_profile(row)

    def get_by_id(self, user_id: int) -> Optional[UserProfile]:
        """Fetch a user profile by primary key ID."""
        with self._lock:
            row = self._conn.execute(
                """
                SELECT id, username, email, password_hash, display_name,
                       bio, favorite_genre, default_preset_id, avatar_color,
                       created_at
                FROM users
                WHERE id = ?
                """,
                (user_id,),
            ).fetchone()
        return self._row_to_profile(row) if row else None

    def get_by_username(self, username: str) -> Optional[UserProfile]:
        """Fetch a user profile by normalized username."""
        clean_username = username.strip().lower()
        with self._lock:
            row = self._conn.execute(
                """
                SELECT id, username, email, password_hash, display_name,
                       bio, favorite_genre, default_preset_id, avatar_color,
                       created_at
                FROM users
                WHERE username = ?
                """,
                (clean_username,),
            ).fetchone()
        return self._row_to_profile(row) if row else None

    def update_profile(
        self,
        user_id: int,
        display_name: Optional[str] = None,
        bio: Optional[str] = None,
        favorite_genre: Optional[str] = None,
        default_preset_id: Optional[str] = None,
        avatar_color: Optional[str] = None,
    ) -> Optional[UserProfile]:
        """Update mutable DJ profile fields for an existing user."""
        current = self.get_by_id(user_id)
        if current is None:
            return None

        new_display = (
            display_name.strip()
            if display_name is not None and display_name.strip()
            else current.display_name
        )
        new_bio = bio.strip() if bio is not None else current.bio
        new_genre = (
            favorite_genre.strip()
            if favorite_genre is not None and favorite_genre.strip()
            else current.favorite_genre
        )
        new_preset = (
            default_preset_id.strip()
            if default_preset_id is not None and default_preset_id.strip()
            else current.default_preset_id
        )
        new_color = (
            avatar_color.strip()
            if avatar_color is not None and avatar_color.strip()
            else current.avatar_color
        )

        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE users
                    SET display_name = ?,
                        bio = ?,
                        favorite_genre = ?,
                        default_preset_id = ?,
                        avatar_color = ?
                    WHERE id = ?
                    """,
                    (
                        new_display,
                        new_bio,
                        new_genre,
                        new_preset,
                        new_color,
                        user_id,
                    ),
                )
        return self.get_by_id(user_id)

    def list_users(self) -> List[UserProfile]:
        """Return all registered DJ profiles ordered by creation ID."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT id, username, email, password_hash, display_name,
                       bio, favorite_genre, default_preset_id, avatar_color,
                       created_at
                FROM users
                ORDER BY id ASC
                """
            ).fetchall()
        return [self._row_to_profile(row) for row in rows]

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        with self._lock:
            self._conn.close()
