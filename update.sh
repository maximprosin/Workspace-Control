#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

exec 9>"${TMPDIR:-/tmp}/workspace-control-update-${UID}.lock"
if ! flock -n 9; then
  echo "An update is already running." >&2
  exit 1
fi

if [[ ! -d .git ]]; then
  echo "This directory is not a Git checkout: $APP_DIR" >&2
  exit 1
fi
if [[ -n "$(git status --porcelain --untracked-files=normal)" ]]; then
  echo "Refusing to update: commit or move local changes first." >&2
  git status --short
  exit 1
fi

BRANCH="${UPDATE_BRANCH:-$(git symbolic-ref --quiet --short HEAD || true)}"
if [[ -z "$BRANCH" ]]; then
  echo "Cannot update a detached HEAD; check out the deployment branch first." >&2
  exit 1
fi

command -v python3 >/dev/null || { echo "python3 is required." >&2; exit 1; }
command -v npm >/dev/null || { echo "npm is required." >&2; exit 1; }
command -v flock >/dev/null || { echo "flock is required." >&2; exit 1; }
node -e 'const [major, minor] = process.versions.node.split(".").map(Number); if (!((major === 20 && minor >= 19) || (major === 22 && minor >= 12) || major > 22)) process.exit(1)' || {
  echo "Node.js 20.19+, 22.12+, or newer is required by the frontend build." >&2
  exit 1
}

echo "Fetching origin/$BRANCH..."
git fetch origin "$BRANCH"
git merge --ff-only "origin/$BRANCH"

if [[ ! -x .venv/bin/python ]]; then
  echo "Python virtual environment .venv is missing; create it before updating." >&2
  exit 1
fi

.venv/bin/python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build

DB_PATH="${WORKSPACE_DB_PATH:-$APP_DIR/workspace.db}"
if [[ -f "$DB_PATH" ]]; then
  BACKUP_PATH="${DB_PATH}.backup.$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$(dirname "$BACKUP_PATH")"
  WORKSPACE_DB_PATH="$DB_PATH" .venv/bin/python - "$BACKUP_PATH" <<'PY'
import os
import sqlite3
import sys

source = sqlite3.connect(os.environ["WORKSPACE_DB_PATH"])
destination = sqlite3.connect(sys.argv[1])
try:
    source.backup(destination)
finally:
    destination.close()
    source.close()
print(f"Database backup created: {sys.argv[1]}")
PY

  BASELINE_REQUIRED="$(WORKSPACE_DB_PATH="$DB_PATH" .venv/bin/python - <<'PY'
import os
import sqlite3
import sys

path = os.environ["WORKSPACE_DB_PATH"]
connection = sqlite3.connect(path)
try:
    tables = {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    )}
    if "alembic_version" in tables:
        print("no")
    elif not tables:
        print("no")
    elif "users" not in tables:
        raise SystemExit("Unversioned database has tables but no users table; refusing to stamp it.")
    else:
        required_columns = {
            "users": {"id", "name", "email", "password_hash", "role", "active", "created_at", "username"},
            "tasks": {"id", "title", "description", "assignee_id", "status", "priority", "due_date", "progress", "note", "created_at"},
            "inventory": {"id", "name", "category", "sku", "quantity", "location", "unit", "updated_at"},
            "time_entries": {"id", "user_id", "date", "start_time", "end_time", "note", "created_at"},
            "inventory_categories": {"id", "name", "created_at"},
            "inventory_locations": {"id", "name", "created_at"},
            "notifications": {"id", "user_id", "title", "message", "read", "created_at", "target_type", "target_id"},
            "user_preferences": {"user_id", "theme", "density", "font_scale", "accent", "updated_at"},
            "user_files": {"id", "user_id", "name", "original_name", "size", "mime_type", "folder_id", "created_at", "updated_at"},
            "file_folders": {"id", "user_id", "name", "parent_id", "created_at"},
        }
        missing_tables = set(required_columns) - tables
        missing_columns = {
            table: columns - {row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')}
            for table, columns in required_columns.items()
            if table in tables
        }
        missing_columns = {table: columns for table, columns in missing_columns.items() if columns}
        user_indexes = {row[1] for row in connection.execute('PRAGMA index_list("users")')}
        if missing_tables or missing_columns or "idx_users_username" not in user_indexes:
            raise SystemExit(
                f"Unversioned database schema does not match the baseline "
                f"(missing tables: {sorted(missing_tables)}, missing columns: {missing_columns}, "
                f"username index present: {'idx_users_username' in user_indexes}); "
                "back up and migrate it manually."
            )
        print("yes")
finally:
    connection.close()
PY
)"
  if [[ "$BASELINE_REQUIRED" == "yes" ]]; then
    echo "Registering the existing database at the Alembic baseline (no table data is changed)..."
    WORKSPACE_DB_PATH="$DB_PATH" .venv/bin/alembic stamp 0001_baseline
  fi
fi

echo "Applying database migrations..."
WORKSPACE_DB_PATH="$DB_PATH" .venv/bin/alembic upgrade head

if [[ "${EUID}" -eq 0 ]]; then
  systemctl restart workspace-api.service workspace-web.service
else
  sudo -n systemctl restart workspace-api.service workspace-web.service
fi
systemctl is-active --quiet workspace-api.service
systemctl is-active --quiet workspace-web.service

echo "Workspace Control update completed on branch $BRANCH."
