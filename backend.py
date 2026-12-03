import hashlib
import os
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.responses import FileResponse
from jose import JWTError, jwt
from pydantic import BaseModel

DB_PATH = os.path.join(os.path.dirname(__file__), "workspace.db")
STORAGE_ROOT = Path(__file__).resolve().parent / "storage"
STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
SECRET = "change-this-secret-before-production"
ALGORITHM = "HS256"

app = FastAPI(title="Workspace Control v1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|([0-9]{1,3}\.){3}[0-9]{1,3})(:[0-9]+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
security = HTTPBearer()


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'worker',
        active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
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
    );
    CREATE TABLE IF NOT EXISTS inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        sku TEXT UNIQUE,
        quantity INTEGER NOT NULL DEFAULT 0,
        location TEXT,
        unit TEXT NOT NULL DEFAULT 'шт.',
        updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS time_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        note TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS inventory_categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS inventory_locations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        message TEXT,
        read INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS user_preferences (
        user_id INTEGER PRIMARY KEY,
        theme TEXT NOT NULL DEFAULT 'violet',
        density TEXT NOT NULL DEFAULT 'comfortable',
        font_scale INTEGER NOT NULL DEFAULT 100,
        accent TEXT NOT NULL DEFAULT 'violet',
        updated_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS user_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        original_name TEXT NOT NULL,
        size INTEGER NOT NULL,
        mime_type TEXT,
        folder_id INTEGER,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS file_folders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        parent_id INTEGER,
        created_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    """)
    for column, definition in (
        ("username", "TEXT"),
        ("email", "TEXT"),
    ):
        try:
            conn.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")
        except sqlite3.OperationalError:
            pass
    conn.execute("UPDATE users SET username='admin' WHERE username IS NULL AND email='admin@workspace.local'")
    conn.execute("UPDATE users SET username='anna' WHERE username IS NULL AND email='anna@workspace.local'")
    conn.execute("UPDATE users SET username='max' WHERE username IS NULL AND email='max@workspace.local'")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(lower(username))")
    for table, column, definition in (
        ("notifications", "target_type", "TEXT"),
        ("notifications", "target_id", "INTEGER"),
        ("user_files", "folder_id", "INTEGER"),
    ):
        try:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        except sqlite3.OperationalError:
            pass
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count == 0:
        now = datetime.now().isoformat()
        conn.execute("INSERT INTO users(name,username,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)",
                     ("Максим", "maxim", "maxim@workspace.local", password_hash("123"), "admin", now))
    for location in conn.execute("SELECT DISTINCT location FROM inventory WHERE location IS NOT NULL AND trim(location)!=''").fetchall():
        conn.execute("INSERT OR IGNORE INTO inventory_locations(name,created_at) VALUES(?,?)", (location["location"], datetime.now().isoformat()))
    conn.commit()
    conn.close()


def password_hash(password: str) -> str:
    salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$")
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
        return candidate == digest
    except Exception:
        return False


def current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, SECRET, algorithms=[ALGORITHM])
        uid = payload.get("uid")
    except JWTError:
        raise HTTPException(401, "Недействительная авторизация")
    conn = db()
    user = conn.execute("SELECT * FROM users WHERE id=? AND active=1", (uid,)).fetchone()
    conn.close()
    if not user:
        raise HTTPException(401, "Пользователь не найден")
    return dict(user)


def require_admin(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Недостаточно прав")
    return user


class Login(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    name: str
    username: str
    email: Optional[str] = None
    password: str
    role: str = "worker"


class UserUpdate(BaseModel):
    name: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None
    active: Optional[bool] = None


class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = ""
    assignee_id: Optional[int] = None
    status: str = "todo"
    priority: str = "medium"
    due_date: Optional[str] = None
    progress: int = 0
    note: Optional[str] = ""


class InventoryCreate(BaseModel):
    name: str
    category: str
    sku: Optional[str] = None
    quantity: int = 0
    location: Optional[str] = ""
    unit: str = "шт."


class TimeEntryCreate(BaseModel):
    date: str
    start_time: str
    end_time: str
    note: Optional[str] = ""
    user_id: Optional[int] = None


class CategoryCreate(BaseModel):
    name: str


class PreferenceUpdate(BaseModel):
    theme: str = "violet"
    density: str = "comfortable"
    font_scale: int = 100
    accent: str = "violet"


class FolderCreate(BaseModel):
    name: str
    parent_id: Optional[int] = None


class LocationCreate(BaseModel):
    name: str


class AccountUpdate(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None


@app.on_event("startup")
def startup():
    init_db()


@app.post("/api/login")
def login(data: Login):
    conn = db()
    user = conn.execute("SELECT * FROM users WHERE lower(username)=? AND active=1", (data.username.strip().lower(),)).fetchone()
    conn.close()
    if not user or not verify_password(data.password, user["password_hash"]):
        raise HTTPException(401, "Неверный логин или пароль")
    token = jwt.encode({"uid": user["id"], "exp": datetime.utcnow() + timedelta(days=7)}, SECRET, algorithm=ALGORITHM)
    return {"token": token, "user": {"id": user["id"], "name": user["name"], "username": user["username"], "email": user["email"], "role": user["role"]}}


@app.get("/api/me")
def me(user=Depends(current_user)):
    return user


@app.put("/api/account")
def update_account(data: AccountUpdate, user=Depends(current_user)):
    fields = {}
    if data.username is not None:
        username = data.username.strip().lower()
        if not username or not username.replace(".", "").replace("_", "").replace("-", "").isalnum():
            raise HTTPException(400, "Логин должен содержать только буквы, цифры, точку, дефис или подчёркивание")
        fields["username"] = username
    if data.password is not None:
        if len(data.password) < 6:
            raise HTTPException(400, "Пароль должен содержать минимум 6 символов")
        fields["password_hash"] = password_hash(data.password)
    if not fields:
        raise HTTPException(400, "Укажите новый логин или пароль")
    conn = db()
    try:
        assignments = ",".join(f"{key}=?" for key in fields)
        conn.execute(f"UPDATE users SET {assignments} WHERE id=?", [*fields.values(), user["id"]])
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(400, "Этот логин уже используется")
    conn.close()
    return {"ok": True, "username": fields.get("username", user["username"])}


@app.get("/api/users")
def users(user=Depends(require_admin)):
    conn = db()
    rows = conn.execute("SELECT id,name,username,email,role,active,created_at FROM users ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/users")
def create_user(data: UserCreate, user=Depends(require_admin)):
    username = data.username.strip().lower()
    if not username or not username.replace(".", "").replace("_", "").replace("-", "").isalnum():
        raise HTTPException(400, "Логин должен содержать только буквы, цифры, точку, дефис или подчёркивание")
    if data.role not in ("admin", "worker"):
        raise HTTPException(400, "Недопустимая роль пользователя")
    conn = db()
    try:
        email = (data.email or f"{username}@workspace.local").strip().lower()
        cur = conn.execute("INSERT INTO users(name,username,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)",
                           (data.name.strip(), username, email, password_hash(data.password), data.role, datetime.now().isoformat()))
        conn.commit()
        uid = cur.lastrowid
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(400, "Пользователь с таким логином или email уже существует")
    conn.close()
    return {"id": uid}


@app.patch("/api/users/{user_id}")
def update_user(user_id: int, data: UserUpdate, admin=Depends(require_admin)):
    fields = {}
    if data.name is not None:
        name = data.name.strip()
        if not name:
            raise HTTPException(400, "Имя не может быть пустым")
        fields["name"] = name
    if data.username is not None:
        username = data.username.strip().lower()
        if not username or not username.replace(".", "").replace("_", "").replace("-", "").isalnum():
            raise HTTPException(400, "Логин должен содержать только буквы, цифры, точку, дефис или подчёркивание")
        fields["username"] = username
    if data.password:
        if len(data.password) < 6:
            raise HTTPException(400, "Пароль должен содержать минимум 6 символов")
        fields["password_hash"] = password_hash(data.password)
    if data.role is not None:
        if data.role not in ("admin", "worker"):
            raise HTTPException(400, "Недопустимая роль пользователя")
        fields["role"] = data.role
    if data.active is not None:
        fields["active"] = int(data.active)
    if not fields:
        raise HTTPException(400, "Нет полей для обновления")
    if user_id == admin["id"] and (fields.get("role") not in (None, "admin") or fields.get("active") == 0):
        raise HTTPException(400, "Нельзя отключить или понизить роль собственной учётной записи")

    conn = db()
    target = conn.execute("SELECT id,role,active FROM users WHERE id=?", (user_id,)).fetchone()
    if not target:
        conn.close()
        raise HTTPException(404, "Сотрудник не найден")
    new_role = fields.get("role", target["role"])
    new_active = fields.get("active", target["active"])
    if target["role"] == "admin" and target["active"] and (new_role != "admin" or not new_active):
        admins_left = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role='admin' AND active=1 AND id!=?",
            (user_id,),
        ).fetchone()[0]
        if admins_left == 0:
            conn.close()
            raise HTTPException(409, "Нельзя отключить или понизить роль последнего активного администратора")
    try:
        assignments = ",".join(f"{key}=?" for key in fields)
        conn.execute(f"UPDATE users SET {assignments} WHERE id=?", [*fields.values(), user_id])
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(400, "Пользователь с таким логином уже существует")
    conn.close()
    return {"ok": True}


@app.delete("/api/users/{user_id}")
def deactivate_user(user_id: int, admin=Depends(require_admin)):
    if user_id == admin["id"]:
        raise HTTPException(400, "Нельзя отключить собственную учётную запись")
    conn = db()
    target = conn.execute("SELECT id,role,active FROM users WHERE id=?", (user_id,)).fetchone()
    if not target:
        conn.close()
        raise HTTPException(404, "Сотрудник не найден")
    if target["role"] == "admin" and target["active"]:
        admins_left = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role='admin' AND active=1 AND id!=?",
            (user_id,),
        ).fetchone()[0]
        if admins_left == 0:
            conn.close()
            raise HTTPException(409, "Нельзя отключить последнего активного администратора")
    conn.execute("UPDATE users SET active=0 WHERE id=?", (user_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/tasks")
def get_tasks(user=Depends(current_user)):
    conn = db()
    if user["role"] == "admin":
        rows = conn.execute("SELECT t.*, u.name assignee_name FROM tasks t LEFT JOIN users u ON u.id=t.assignee_id ORDER BY t.created_at DESC").fetchall()
    else:
        rows = conn.execute("SELECT t.*, u.name assignee_name FROM tasks t LEFT JOIN users u ON u.id=t.assignee_id WHERE t.assignee_id=? ORDER BY t.created_at DESC", (user["id"],)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/tasks")
def create_task(data: TaskCreate, user=Depends(require_admin)):
    conn = db()
    if data.assignee_id:
        assignee = conn.execute("SELECT id FROM users WHERE id=? AND active=1 AND role='worker'",
                                (data.assignee_id,)).fetchone()
        if not assignee:
            conn.close()
            raise HTTPException(400, "Исполнитель не найден или отключён")
    cur = conn.execute("""INSERT INTO tasks(title,description,assignee_id,status,priority,due_date,progress,note,created_at)
                          VALUES(?,?,?,?,?,?,?,?,?)""",
                       (data.title, data.description, data.assignee_id, data.status, data.priority, data.due_date, data.progress, data.note, datetime.now().isoformat()))
    if data.assignee_id:
        conn.execute("INSERT INTO notifications(user_id,title,message,target_type,target_id,created_at) VALUES(?,?,?,?,?,?)",
                     (data.assignee_id, "Новая задача", data.title, "task", cur.lastrowid, datetime.now().isoformat()))
    conn.commit()
    tid = cur.lastrowid
    conn.close()
    return {"id": tid}


@app.patch("/api/tasks/{task_id}")
def update_task(task_id: int, data: dict, user=Depends(current_user)):
    allowed = {"status", "progress", "note"}
    if user["role"] == "admin":
        allowed |= {"title", "description", "assignee_id", "priority", "due_date"}
    fields = {k: v for k, v in data.items() if k in allowed}
    if not fields:
        raise HTTPException(400, "Нет изменяемых полей")
    conn = db()
    row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(404, "Задача не найдена")
    if user["role"] != "admin" and row["assignee_id"] != user["id"]:
        conn.close()
        raise HTTPException(403, "Можно изменять только свои задачи")
    if user["role"] == "admin" and fields.get("assignee_id"):
        assignee = conn.execute("SELECT id FROM users WHERE id=? AND active=1 AND role='worker'",
                                (fields["assignee_id"],)).fetchone()
        if not assignee:
            conn.close()
            raise HTTPException(400, "Исполнитель не найден или отключён")
    set_sql = ",".join(f"{k}=?" for k in fields)
    conn.execute(f"UPDATE tasks SET {set_sql} WHERE id=?", [*fields.values(), task_id])
    conn.commit()
    conn.close()
    return {"ok": True}


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int, user=Depends(require_admin)):
    conn = db()
    task = conn.execute("SELECT id FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not task:
        conn.close()
        raise HTTPException(404, "Задача не найдена")
    conn.execute("DELETE FROM notifications WHERE target_type='task' AND target_id=?", (task_id,))
    conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/inventory")
def inventory(user=Depends(current_user)):
    conn = db()
    rows = conn.execute("SELECT * FROM inventory ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/inventory")
def create_inventory(data: InventoryCreate, user=Depends(current_user)):
    conn = db()
    try:
        cur = conn.execute("""INSERT INTO inventory(name,category,sku,quantity,location,unit,updated_at)
                              VALUES(?,?,?,?,?,?,?)""",
                           (data.name, data.category, data.sku, data.quantity, data.location, data.unit, datetime.now().isoformat()))
        conn.commit()
        iid = cur.lastrowid
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(400, "Артикул уже существует")
    conn.close()
    return {"id": iid}


@app.patch("/api/inventory/{item_id}")
def update_inventory(item_id: int, data: dict, user=Depends(current_user)):
    allowed = {"name", "category", "sku", "quantity", "location", "unit"}
    fields = {k: v for k, v in data.items() if k in allowed}
    if not fields:
        raise HTTPException(400, "Нет изменяемых полей")
    conn = db()
    set_sql = ",".join(f"{k}=?" for k in fields)
    conn.execute(f"UPDATE inventory SET {set_sql},updated_at=? WHERE id=?", [*fields.values(), datetime.now().isoformat(), item_id])
    conn.commit()
    conn.close()
    return {"ok": True}


@app.delete("/api/inventory/{item_id}")
def delete_inventory(item_id: int, user=Depends(current_user)):
    conn = db()
    conn.execute("DELETE FROM inventory WHERE id=?", (item_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/time")
def get_time(start: Optional[str] = None, end: Optional[str] = None, user_id: Optional[int] = None, user=Depends(current_user)):
    conn = db()
    query = "SELECT t.*, u.name user_name FROM time_entries t JOIN users u ON u.id=t.user_id WHERE 1=1"
    params = []
    if user["role"] != "admin":
        query += " AND t.user_id=?"
        params.append(user["id"])
    elif user_id:
        query += " AND t.user_id=?"
        params.append(user_id)
    if start:
        query += " AND t.date>=?"
        params.append(start)
    if end:
        query += " AND t.date<=?"
        params.append(end)
    query += " ORDER BY t.date DESC,t.start_time DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/time")
def add_time(data: TimeEntryCreate, user=Depends(current_user)):
    if data.end_time <= data.start_time:
        raise HTTPException(400, "Время ухода должно быть позже времени прихода")
    uid = data.user_id if user["role"] == "admin" and data.user_id else user["id"]
    conn = db()
    cur = conn.execute("""INSERT INTO time_entries(user_id,date,start_time,end_time,note,created_at)
                          VALUES(?,?,?,?,?,?)""",
                       (uid, data.date, data.start_time, data.end_time, data.note, datetime.now().isoformat()))
    conn.commit()
    tid = cur.lastrowid
    conn.close()
    return {"id": tid}


@app.delete("/api/time/{entry_id}")
def delete_time(entry_id: int, user=Depends(require_admin)):
    conn = db()
    conn.execute("DELETE FROM time_entries WHERE id=?", (entry_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/categories")
def get_categories(user=Depends(current_user)):
    conn = db()
    rows = conn.execute("SELECT * FROM inventory_categories ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/categories")
def create_category(data: CategoryCreate, user=Depends(current_user)):
    name = data.name.strip()
    if not name:
        raise HTTPException(400, "Введите название категории")
    conn = db()
    try:
        cur = conn.execute("INSERT INTO inventory_categories(name,created_at) VALUES(?,?)",
                           (name, datetime.now().isoformat()))
        conn.commit()
        cid = cur.lastrowid
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(400, "Такая категория уже существует")
    conn.close()
    return {"id": cid}


@app.patch("/api/categories/{category_id}")
def update_category(category_id: int, data: CategoryCreate, user=Depends(current_user)):
    name = data.name.strip()
    if not name:
        raise HTTPException(400, "Введите название категории")
    conn = db()
    try:
        category = conn.execute("SELECT name FROM inventory_categories WHERE id=?", (category_id,)).fetchone()
        if not category:
            conn.close()
            raise HTTPException(404, "Категория не найдена")
        conn.execute("UPDATE inventory_categories SET name=? WHERE id=?", (name, category_id))
        conn.execute("UPDATE inventory SET category=? WHERE category=?", (name, category["name"]))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(400, "Категория с таким названием уже существует")
    conn.close()
    return {"ok": True}


@app.delete("/api/categories/{category_id}")
def delete_category(category_id: int, user=Depends(current_user)):
    conn = db()
    category = conn.execute("SELECT name FROM inventory_categories WHERE id=?", (category_id,)).fetchone()
    if not category:
        conn.close()
        raise HTTPException(404, "Категория не найдена")
    used = conn.execute("SELECT COUNT(*) FROM inventory WHERE category=?", (category["name"],)).fetchone()[0]
    if used:
        conn.close()
        raise HTTPException(409, "Нельзя удалить категорию, пока к ней привязаны предметы")
    conn.execute("DELETE FROM inventory_categories WHERE id=?", (category_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/locations")
def get_locations(user=Depends(current_user)):
    conn = db()
    rows = conn.execute("SELECT * FROM inventory_locations ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/locations")
def create_location(data: LocationCreate, user=Depends(current_user)):
    name = data.name.strip()
    if not name:
        raise HTTPException(400, "Введите название места хранения")
    conn = db()
    try:
        cur = conn.execute("INSERT INTO inventory_locations(name,created_at) VALUES(?,?)",
                           (name, datetime.now().isoformat()))
        conn.commit()
        location_id = cur.lastrowid
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(400, "Такое место хранения уже существует")
    conn.close()
    return {"id": location_id}


@app.patch("/api/locations/{location_id}")
def update_location(location_id: int, data: LocationCreate, user=Depends(current_user)):
    name = data.name.strip()
    if not name:
        raise HTTPException(400, "Введите название места хранения")
    conn = db()
    try:
        location = conn.execute("SELECT name FROM inventory_locations WHERE id=?", (location_id,)).fetchone()
        if not location:
            conn.close()
            raise HTTPException(404, "Место хранения не найдено")
        conn.execute("UPDATE inventory_locations SET name=? WHERE id=?", (name, location_id))
        conn.execute("UPDATE inventory SET location=? WHERE location=?", (name, location["name"]))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(400, "Место с таким названием уже существует")
    conn.close()
    return {"ok": True}


@app.delete("/api/locations/{location_id}")
def delete_location(location_id: int, user=Depends(current_user)):
    conn = db()
    location = conn.execute("SELECT name FROM inventory_locations WHERE id=?", (location_id,)).fetchone()
    if not location:
        conn.close()
        raise HTTPException(404, "Место хранения не найдено")
    used = conn.execute("SELECT COUNT(*) FROM inventory WHERE location=?", (location["name"],)).fetchone()[0]
    if used:
        conn.close()
        raise HTTPException(409, "Нельзя удалить место, пока к нему привязаны предметы")
    conn.execute("DELETE FROM inventory_locations WHERE id=?", (location_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/preferences")
def get_preferences(user=Depends(current_user)):
    conn = db()
    row = conn.execute("SELECT theme,density,font_scale,accent FROM user_preferences WHERE user_id=?", (user["id"],)).fetchone()
    conn.close()
    return dict(row) if row else {"theme":"violet","density":"comfortable","font_scale":100,"accent":"violet"}


@app.put("/api/preferences")
def update_preferences(data: PreferenceUpdate, user=Depends(current_user)):
    conn = db()
    conn.execute("""INSERT INTO user_preferences(user_id,theme,density,font_scale,accent,updated_at)
                    VALUES(?,?,?,?,?,?)
                    ON CONFLICT(user_id) DO UPDATE SET
                    theme=excluded.theme,density=excluded.density,font_scale=excluded.font_scale,
                    accent=excluded.accent,updated_at=excluded.updated_at""",
                 (user["id"], data.theme, data.density, max(85, min(115, data.font_scale)), data.accent, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/notifications")
def get_notifications(user=Depends(current_user)):
    conn = db()
    rows = conn.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 30",
                        (user["id"],)).fetchall()
    unread = conn.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read=0",
                          (user["id"],)).fetchone()[0]
    conn.close()
    return {"items":[dict(r) for r in rows], "unread":unread}


@app.post("/api/notifications/read")
def read_notifications(user=Depends(current_user)):
    conn = db()
    conn.execute("UPDATE notifications SET read=1 WHERE user_id=?", (user["id"],))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.delete("/api/notifications/{notification_id}")
def delete_notification(notification_id: int, user=Depends(current_user)):
    conn = db()
    conn.execute("DELETE FROM notifications WHERE id=? AND user_id=?", (notification_id, user["id"]))
    conn.commit()
    conn.close()
    return {"ok": True}


FILE_LIMIT = 15 * 1024 * 1024 * 1024


def user_storage_used(conn, uid):
    row = conn.execute("SELECT COALESCE(SUM(size),0) AS total FROM user_files WHERE user_id=?", (uid,)).fetchone()
    return row["total"]


@app.get("/api/files")
def list_files(owner_id: Optional[int] = None, folder_id: Optional[int] = None, user=Depends(current_user)):
    conn = db()
    if owner_id:
        rows = conn.execute("""SELECT f.*, u.name owner_name FROM user_files f JOIN users u ON u.id=f.user_id
                               WHERE f.user_id=? AND ((? IS NULL AND f.folder_id IS NULL) OR f.folder_id=?)
                               ORDER BY f.updated_at DESC""", (owner_id, folder_id, folder_id)).fetchall()
        folders = conn.execute("SELECT * FROM file_folders WHERE user_id=? AND ((? IS NULL AND parent_id IS NULL) OR parent_id=?) ORDER BY name",
                               (owner_id, folder_id, folder_id)).fetchall()
    else:
        rows = conn.execute("""SELECT f.*, u.name owner_name FROM user_files f JOIN users u ON u.id=f.user_id
                               WHERE (? IS NULL AND f.folder_id IS NULL) OR f.folder_id=? ORDER BY f.updated_at DESC""",
                            (folder_id, folder_id)).fetchall()
        folders = conn.execute("SELECT * FROM file_folders WHERE ((? IS NULL AND parent_id IS NULL) OR parent_id=?) ORDER BY name",
                               (folder_id, folder_id)).fetchall()
    used = user_storage_used(conn, user["id"])
    conn.close()
    return {"items":[dict(r) for r in rows], "folders":[dict(r) for r in folders], "used":used, "limit":FILE_LIMIT}


@app.post("/api/files/folders")
def create_file_folder(data: FolderCreate, user=Depends(current_user)):
    name = data.name.strip()
    if not name:
        raise HTTPException(400, "Введите название папки")
    conn = db()
    if data.parent_id:
        parent = conn.execute("SELECT id FROM file_folders WHERE id=? AND user_id=?",
                              (data.parent_id, user["id"])).fetchone()
        if not parent:
            conn.close()
            raise HTTPException(404, "Родительская папка не найдена")
    cur = conn.execute("INSERT INTO file_folders(user_id,name,parent_id,created_at) VALUES(?,?,?,?)",
                       (user["id"], name, data.parent_id, datetime.now().isoformat()))
    conn.commit()
    fid = cur.lastrowid
    conn.close()
    return {"id":fid}


@app.delete("/api/files/folders/{folder_id}")
def delete_file_folder(folder_id: int, user=Depends(current_user)):
    conn = db()
    folder = conn.execute("SELECT * FROM file_folders WHERE id=?", (folder_id,)).fetchone()
    if not folder:
        conn.close()
        raise HTTPException(404, "Папка не найдена")
    if folder["user_id"] != user["id"]:
        conn.close()
        raise HTTPException(403, "Удалять можно только свои папки")
    has_files = conn.execute("SELECT 1 FROM user_files WHERE folder_id=? LIMIT 1", (folder_id,)).fetchone()
    has_folders = conn.execute("SELECT 1 FROM file_folders WHERE parent_id=? LIMIT 1", (folder_id,)).fetchone()
    if has_files or has_folders:
        conn.close()
        raise HTTPException(409, "Сначала удалите или переместите содержимое папки")
    conn.execute("DELETE FROM file_folders WHERE id=?", (folder_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.post("/api/files/upload")
async def upload_file(upload: UploadFile = File(...), folder_id: Optional[int] = None, user=Depends(current_user)):
    conn = db()
    used = user_storage_used(conn, user["id"])
    if folder_id:
        folder = conn.execute("SELECT id FROM file_folders WHERE id=? AND user_id=?", (folder_id, user["id"])).fetchone()
        if not folder:
            conn.close()
            raise HTTPException(404, "Папка не найдена")
    conn.close()
    if used >= FILE_LIMIT:
        raise HTTPException(400, "Лимит хранилища 15 ГБ исчерпан")
    original_name = os.path.basename(upload.filename or "file")
    user_dir = STORAGE_ROOT / str(user["id"])
    user_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now().strftime("%Y%m%d%H%M%S%f")
    safe_name = f"{now}_{original_name}"
    target = user_dir / safe_name
    size = 0
    try:
        with target.open("wb") as out:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if used + size > FILE_LIMIT:
                    out.close()
                    target.unlink(missing_ok=True)
                    raise HTTPException(400, "Лимит хранилища 15 ГБ исчерпан")
                out.write(chunk)
    finally:
        await upload.close()
    conn = db()
    cur = conn.execute("""INSERT INTO user_files(user_id,name,original_name,size,mime_type,folder_id,created_at,updated_at)
                          VALUES(?,?,?,?,?,?,?,?)""",
                       (user["id"], safe_name, original_name, size, upload.content_type, folder_id, datetime.now().isoformat(), datetime.now().isoformat()))
    conn.commit()
    fid = cur.lastrowid
    conn.close()
    return {"id":fid,"name":original_name,"size":size}


@app.get("/api/files/{file_id}/download")
def download_file(file_id: int, user=Depends(current_user)):
    conn = db()
    row = conn.execute("SELECT * FROM user_files WHERE id=?", (file_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Файл не найден")
    target = STORAGE_ROOT / str(row["user_id"]) / row["name"]
    if not target.exists():
        raise HTTPException(404, "Файл отсутствует на сервере")
    return FileResponse(target, filename=row["original_name"], media_type=row["mime_type"] or "application/octet-stream")


@app.delete("/api/files/{file_id}")
def delete_file(file_id: int, user=Depends(current_user)):
    conn = db()
    row = conn.execute("SELECT * FROM user_files WHERE id=?", (file_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(404, "Файл не найден")
    if row["user_id"] != user["id"] and user["role"] != "admin":
        conn.close()
        raise HTTPException(403, "Удалять чужие файлы нельзя")
    conn.execute("DELETE FROM user_files WHERE id=?", (file_id,))
    conn.commit()
    conn.close()
    target = STORAGE_ROOT / str(row["user_id"]) / row["name"]
    target.unlink(missing_ok=True)
    return {"ok": True}


@app.patch("/api/files/{file_id}")
def rename_file(file_id: int, data: dict, user=Depends(current_user)):
    name = str(data.get("name","")).strip()
    if not name:
        raise HTTPException(400, "Введите название файла")
    conn = db()
    row = conn.execute("SELECT * FROM user_files WHERE id=?", (file_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(404, "Файл не найден")
    if row["user_id"] != user["id"]:
        conn.close()
        raise HTTPException(403, "Можно переименовывать только свои файлы")
    conn.execute("UPDATE user_files SET original_name=?,updated_at=? WHERE id=?",
                 (os.path.basename(name), datetime.now().isoformat(), file_id))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/stats")
def stats(user=Depends(current_user)):
    conn = db()
    task_filter = ""
    params = []
    if user["role"] != "admin":
        task_filter = " WHERE assignee_id=?"
        params = [user["id"]]
    tasks = conn.execute("SELECT COUNT(*) FROM tasks" + task_filter, params).fetchone()[0]
    done = conn.execute("SELECT COUNT(*) FROM tasks" + task_filter + (" AND" if task_filter else " WHERE") + " status='done'", params).fetchone()[0]
    inventory_count = conn.execute("SELECT COALESCE(SUM(quantity),0) FROM inventory").fetchone()[0]
    low_stock = conn.execute("SELECT COUNT(*) FROM inventory WHERE quantity<=5").fetchone()[0]
    conn.close()
    return {"tasks": tasks, "done": done, "inventory": inventory_count, "low_stock": low_stock}
