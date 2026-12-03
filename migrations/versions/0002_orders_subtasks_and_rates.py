"""Add order requests, task steps, and hourly pay rates.

Revision ID: 0002_orders_steps_rates
Revises: 0001_baseline
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_orders_steps_rates"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("hourly_rate", sa.Float(), nullable=True))
    for category in ("Оборудование", "Расходники", "Инструменты", "Запчасти"):
        op.get_bind().execute(
            sa.text("INSERT OR IGNORE INTO inventory_categories(name,created_at) VALUES(:name,datetime('now'))"),
            {"name": category},
        )
    op.execute("""
        CREATE TABLE task_steps (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0,
            position INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE orders (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            inventory_item_id INTEGER,
            quantity INTEGER NOT NULL,
            needed_by TEXT,
            links TEXT NOT NULL DEFAULT '',
            archived INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(owner_id) REFERENCES users(id),
            FOREIGN KEY(inventory_item_id) REFERENCES inventory(id) ON DELETE SET NULL
        )
    """)
    op.execute("CREATE INDEX idx_orders_archive_due ON orders(archived, needed_by)")
    op.execute("CREATE INDEX idx_orders_owner ON orders(owner_id, archived)")


def downgrade():
    op.execute("DROP TABLE orders")
    op.execute("DROP TABLE task_steps")
    op.drop_column("users", "hourly_rate")
