"""Baseline schema for Workspace Control v1.0.

Revision ID: 0001_baseline
Revises:
"""
import hashlib
import os
from datetime import datetime

from alembic import op
import sqlalchemy as sa

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE users (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'worker',
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            username TEXT
        )
    """)
    op.execute("CREATE UNIQUE INDEX idx_users_username ON users(lower(username))")
    op.execute("""
        CREATE TABLE tasks (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            assignee_id INTEGER,
            status TEXT NOT NULL DEFAULT 'todo',
            priority TEXT NOT NULL DEFAULT 'medium',
            due_date TEXT,
            progress INTEGER NOT NULL DEFAULT 0,
            note TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(assignee_id) REFERENCES users(id)
        )
    """)
    op.execute("""
        CREATE TABLE inventory (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            sku TEXT UNIQUE,
            quantity INTEGER NOT NULL DEFAULT 0,
            location TEXT,
            unit TEXT NOT NULL DEFAULT 'шт.',
            updated_at TEXT NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE time_entries (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            note TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    op.execute("""
        CREATE TABLE inventory_categories (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE inventory_locations (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE notifications (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT,
            read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            target_type TEXT,
            target_id INTEGER,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    op.execute("""
        CREATE TABLE user_preferences (
            user_id INTEGER NOT NULL PRIMARY KEY,
            theme TEXT NOT NULL DEFAULT 'violet',
            density TEXT NOT NULL DEFAULT 'comfortable',
            font_scale INTEGER NOT NULL DEFAULT 100,
            accent TEXT NOT NULL DEFAULT 'violet',
            updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    op.execute("""
        CREATE TABLE user_files (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            original_name TEXT NOT NULL,
            size INTEGER NOT NULL,
            mime_type TEXT,
            folder_id INTEGER,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    op.execute("""
        CREATE TABLE file_folders (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            parent_id INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", b"123", salt.encode(), 100_000).hex()
    op.get_bind().execute(
        sa.text("""INSERT INTO users(name,email,password_hash,role,active,created_at,username)
                   VALUES(:name,:email,:password_hash,'admin',1,:created_at,:username)"""),
        {
            "name": "Максим",
            "email": "maxim@workspace.local",
            "password_hash": f"{salt}${digest}",
            "created_at": datetime.now().isoformat(),
            "username": "maxim",
        },
    )


def downgrade():
    raise RuntimeError("The baseline cannot be downgraded safely; restore a database backup instead.")
