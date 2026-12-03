"""HTTP API Workspace Control.

Маршруты FastAPI отвечают за авторизацию и правила работы приложения. Структурные
данные хранятся в SQLite, а содержимое загруженных файлов — в ``storage/<user_id>``.
Функция ``db()`` открывает отдельное соединение с БД для запроса; изменения схемы
выполняются миграциями Alembic из каталога ``migrations``.
"""

import hashlib
import math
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
from pydantic import BaseModel, Field

DB_PATH = os.environ.get("WORKSPACE_DB_PATH", os.path.join(os.path.dirname(__file__), "workspace.db"))
STORAGE_ROOT = Path(__file__).resolve().parent / "storage"
STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
SECRET = "change-this-secret-before-production"
ALGORITHM = "HS256"

app = FastAPI(title="Workspace Control v1.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|([0-9]{1,3}\.){3}[0-9]{1,3}|avrorait|.*\.ts\.net|avrora-workspace\.com)(:[0-9]+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
security = HTTPBearer()


def db():
    """Создать соединение с настроенной БД, возвращающее строки по именам столбцов."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def password_hash(password: str) -> str:
    """Хранить соль и PBKDF2-хеш вместо исходного пароля пользователя."""
    salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    """Проверить пароль по формату «соль$хеш», используемому в таблице users."""
    try:
        salt, digest = stored.split("$")
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
        return candidate == digest
    except Exception:
        return False


def current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Проверить bearer-токен и убедиться, что учётная запись активна."""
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
    """Зависимость FastAPI для ограничения маршрута ролью администратора."""
    if user["role"] != "admin":
        raise HTTPException(403, "Недостаточно прав")
    return user


# Pydantic-модели описывают входные данные API и одновременно проверяют их типы.
class Login(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    name: str
    username: str
    email: Optional[str] = None
    password: str
    role: str = "worker"
    hourly_rate: Optional[float] = None


class UserUpdate(BaseModel):
    name: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None
    active: Optional[bool] = None
    hourly_rate: Optional[float] = None


class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = ""
    assignee_id: Optional[int] = None
    status: str = "todo"
    priority: str = "medium"
    due_date: Optional[str] = None
    progress: int = 0
    note: Optional[str] = ""
    steps: list[str] = Field(default_factory=list)


class TaskStepUpdate(BaseModel):
    done: bool


class OrderCreate(BaseModel):
    item_name: str
    inventory_item_id: Optional[int] = None
    quantity: int
    needed_by: Optional[str] = None
    links: Optional[str] = ""


class OrderUpdate(BaseModel):
    item_name: Optional[str] = None
    inventory_item_id: Optional[int] = None
    quantity: Optional[int] = None
    needed_by: Optional[str] = None
    links: Optional[str] = None
    archived: Optional[bool] = None


class OrderReceive(BaseModel):
    quantity: int
    category: Optional[str] = ""
    location: Optional[str] = ""
    unit: Optional[str] = "шт."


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


class TimeEntryUpdate(BaseModel):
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


# Авторизация, данные текущего пользователя и изменение личных учётных данных.
@app.post("/api/login")
def login(data: Login):
    conn = db()
    user = conn.execute("SELECT * FROM users WHERE lower(username)=? AND active=1", (data.username.strip().lower(),)).fetchone()
    conn.close()
    if not user or not verify_password(data.password, user["password_hash"]):
        raise HTTPException(401, "Неверный логин или пароль")
    token = jwt.encode({"uid": user["id"], "exp": datetime.utcnow() + timedelta(days=7)}, SECRET, algorithm=ALGORITHM)
    return {"token": token, "user": {"id": user["id"], "name": user["name"], "username": user["username"], "email": user["email"], "role": user["role"], "hourly_rate": user["hourly_rate"]}}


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
    rows = conn.execute("SELECT id,name,username,email,role,active,hourly_rate,created_at FROM users ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/users")
def create_user(data: UserCreate, user=Depends(require_admin)):
    username = data.username.strip().lower()
    if not username or not username.replace(".", "").replace("_", "").replace("-", "").isalnum():
        raise HTTPException(400, "Логин должен содержать только буквы, цифры, точку, дефис или подчёркивание")
    if data.role not in ("admin", "worker"):
        raise HTTPException(400, "Недопустимая роль пользователя")
    if data.hourly_rate is not None and (not math.isfinite(data.hourly_rate) or data.hourly_rate < 0):
        raise HTTPException(400, "Ставка должна быть неотрицательным числом")
    conn = db()
    try:
        email = (data.email or f"{username}@workspace.local").strip().lower()
        cur = conn.execute("INSERT INTO users(name,username,email,password_hash,role,created_at,hourly_rate) VALUES(?,?,?,?,?,?,?)",
                           (data.name.strip(), username, email, password_hash(data.password), data.role, datetime.now().isoformat(), data.hourly_rate))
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
    if "hourly_rate" in data.model_fields_set:
        if data.hourly_rate is not None and (not math.isfinite(data.hourly_rate) or data.hourly_rate < 0):
            raise HTTPException(400, "Ставка должна быть неотрицательным числом")
        fields["hourly_rate"] = data.hourly_rate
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


# Задачи доступны исполнителям и администраторам; подзадачи меняют общий прогресс.
@app.get("/api/tasks")
def get_tasks(user=Depends(current_user)):
    conn = db()
    if user["role"] == "admin":
        rows = conn.execute("SELECT t.*, u.name assignee_name FROM tasks t LEFT JOIN users u ON u.id=t.assignee_id ORDER BY t.created_at DESC").fetchall()
    else:
        rows = conn.execute("SELECT t.*, u.name assignee_name FROM tasks t LEFT JOIN users u ON u.id=t.assignee_id WHERE t.assignee_id=? ORDER BY t.created_at DESC", (user["id"],)).fetchall()
    tasks = [dict(r) for r in rows]
    if tasks:
        task_ids = [task["id"] for task in tasks]
        placeholders = ",".join("?" for _ in task_ids)
        steps = conn.execute(
            f"SELECT id,task_id,title,done,position FROM task_steps WHERE task_id IN ({placeholders}) ORDER BY position,id",
            task_ids,
        ).fetchall()
        steps_by_task = {}
        for step in steps:
            steps_by_task.setdefault(step["task_id"], []).append(dict(step))
        for task in tasks:
            task["steps"] = steps_by_task.get(task["id"], [])
    conn.close()
    return tasks


@app.post("/api/tasks")
def create_task(data: TaskCreate, user=Depends(require_admin)):
    steps = [step.strip() for step in data.steps if step.strip()]
    if len(steps) > 30 or any(len(step) > 300 for step in steps):
        raise HTTPException(400, "Можно добавить до 30 подзадач длиной не более 300 символов")
    conn = db()
    if data.assignee_id is not None:
        assignee = conn.execute("SELECT id FROM users WHERE id=? AND active=1",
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
    conn.executemany(
        "INSERT INTO task_steps(task_id,title,position) VALUES(?,?,?)",
        [(cur.lastrowid, title, position) for position, title in enumerate(steps)],
    )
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
    if user["role"] == "admin" and fields.get("assignee_id") is not None:
        assignee = conn.execute("SELECT id FROM users WHERE id=? AND active=1",
                                (fields["assignee_id"],)).fetchone()
        if not assignee:
            conn.close()
            raise HTTPException(400, "Исполнитель не найден или отключён")
    step_count = conn.execute("SELECT COUNT(*) FROM task_steps WHERE task_id=?", (task_id,)).fetchone()[0]
    if step_count:
        if fields.get("status") == "done":
            conn.execute("UPDATE task_steps SET done=1 WHERE task_id=?", (task_id,))
            fields["progress"] = 100
        elif fields.get("status") == "todo":
            conn.execute("UPDATE task_steps SET done=0 WHERE task_id=?", (task_id,))
            fields["progress"] = 0
        else:
            fields.pop("progress", None)
    if fields:
        set_sql = ",".join(f"{k}=?" for k in fields)
        conn.execute(f"UPDATE tasks SET {set_sql} WHERE id=?", [*fields.values(), task_id])
    conn.commit()
    conn.close()
    return {"ok": True}


@app.patch("/api/tasks/{task_id}/steps/{step_id}")
def update_task_step(task_id: int, step_id: int, data: TaskStepUpdate, user=Depends(current_user)):
    conn = db()
    task = conn.execute("SELECT assignee_id,status FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not task:
        conn.close()
        raise HTTPException(404, "Задача не найдена")
    if user["role"] != "admin" and task["assignee_id"] != user["id"]:
        conn.close()
        raise HTTPException(403, "Можно изменять только подзадачи своих задач")
    step = conn.execute("SELECT id FROM task_steps WHERE id=? AND task_id=?", (step_id, task_id)).fetchone()
    if not step:
        conn.close()
        raise HTTPException(404, "Подзадача не найдена")
    conn.execute("UPDATE task_steps SET done=? WHERE id=?", (int(data.done), step_id))
    totals = conn.execute(
        "SELECT COUNT(*) total,SUM(done) completed FROM task_steps WHERE task_id=?",
        (task_id,),
    ).fetchone()
    completed = totals["completed"] or 0
    progress = round(completed * 100 / totals["total"])
    status = "done" if completed == totals["total"] else ("todo" if completed == 0 else "in_progress")
    conn.execute("UPDATE tasks SET progress=?,status=? WHERE id=?", (progress, status, task_id))
    conn.commit()
    conn.close()
    return {"ok": True, "progress": progress, "status": status}


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int, user=Depends(require_admin)):
    conn = db()
    task = conn.execute("SELECT id FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not task:
        conn.close()
        raise HTTPException(404, "Задача не найдена")
    conn.execute("DELETE FROM notifications WHERE target_type='task' AND target_id=?", (task_id,))
    conn.execute("DELETE FROM task_steps WHERE task_id=?", (task_id,))
    conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


# Заказы принадлежат создавшему их сотруднику; получение связывает заказ со складом.
@app.get("/api/orders")
def get_orders(archived: bool = False, owner_id: Optional[int] = None, user=Depends(current_user)):
    conn = db()
    query = """SELECT o.*,u.name owner_name FROM orders o
               JOIN users u ON u.id=o.owner_id WHERE o.archived=?"""
    params = [int(archived)]
    if user["role"] != "admin":
        query += " AND o.owner_id=?"
        params.append(user["id"])
    elif owner_id:
        query += " AND o.owner_id=?"
        params.append(owner_id)
    query += " ORDER BY (o.needed_by IS NULL),o.needed_by,o.created_at DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.post("/api/orders")
def create_order(data: OrderCreate, user=Depends(current_user)):
    """Создать заказ и сохранить связь с товаром, если он выбран из каталога склада."""
    item_name = data.item_name.strip()
    if data.quantity <= 0:
        raise HTTPException(400, "Количество должно быть больше нуля")
    if not item_name and not data.inventory_item_id:
        raise HTTPException(400, "Укажите название предмета")
    conn = db()
    item_id = data.inventory_item_id
    if item_id is not None:
        item = conn.execute("SELECT id,name FROM inventory WHERE id=?", (item_id,)).fetchone()
        if not item:
            conn.close()
            raise HTTPException(404, "Предмет склада не найден")
        item_name = item["name"]
    if not item_name:
        conn.close()
        raise HTTPException(400, "Укажите название предмета")
    now = datetime.now().isoformat()
    cur = conn.execute(
        """INSERT INTO orders(owner_id,item_name,inventory_item_id,quantity,needed_by,links,created_at,updated_at)
           VALUES(?,?,?,?,?,?,?,?)""",
        (user["id"], item_name, item_id, data.quantity, data.needed_by, (data.links or "").strip(), now, now),
    )
    conn.commit()
    order_id = cur.lastrowid
    conn.close()
    return {"id": order_id}


@app.patch("/api/orders/{order_id}")
def update_order(order_id: int, data: OrderUpdate, user=Depends(current_user)):
    """Обновить переданные поля заказа, разрешая редактирование только его владельцу."""
    provided = data.model_fields_set
    editable = provided - {"archived"}
    conn = db()
    order = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    if not order:
        conn.close()
        raise HTTPException(404, "Заказ не найден")
    if editable and order["owner_id"] != user["id"]:
        conn.close()
        raise HTTPException(403, "Редактировать можно только свои заказы")
    fields = {}
    if "item_name" in provided:
        item_name = (data.item_name or "").strip()
        if not item_name:
            conn.close()
            raise HTTPException(400, "Укажите название предмета")
        fields["item_name"] = item_name
    if "inventory_item_id" in provided:
        item_id = data.inventory_item_id
        if item_id is not None:
            item = conn.execute("SELECT id,name FROM inventory WHERE id=?", (item_id,)).fetchone()
            if not item:
                conn.close()
                raise HTTPException(404, "Предмет склада не найден")
            fields["item_name"] = item["name"]
        fields["inventory_item_id"] = item_id
    if "quantity" in provided:
        if data.quantity is None or data.quantity <= 0:
            conn.close()
            raise HTTPException(400, "Количество должно быть больше нуля")
        fields["quantity"] = data.quantity
    if "needed_by" in provided:
        fields["needed_by"] = data.needed_by
    if "links" in provided:
        fields["links"] = (data.links or "").strip()
    if "archived" in provided and data.archived is not None:
        fields["archived"] = int(data.archived)
    if not fields:
        conn.close()
        raise HTTPException(400, "Нет полей для обновления")
    fields["updated_at"] = datetime.now().isoformat()
    assignments = ",".join(f"{key}=?" for key in fields)
    conn.execute(f"UPDATE orders SET {assignments} WHERE id=?", [*fields.values(), order_id])
    conn.commit()
    conn.close()
    return {"ok": True}


@app.delete("/api/orders/{order_id}")
def delete_order(order_id: int, user=Depends(current_user)):
    conn = db()
    order = conn.execute("SELECT owner_id FROM orders WHERE id=?", (order_id,)).fetchone()
    if not order:
        conn.close()
        raise HTTPException(404, "Заказ не найден")
    if order["owner_id"] != user["id"]:
        conn.close()
        raise HTTPException(403, "Удалять можно только свои заказы")
    conn.execute("DELETE FROM orders WHERE id=?", (order_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.post("/api/orders/{order_id}/receive")
def receive_order(order_id: int, data: OrderReceive, user=Depends(current_user)):
    """Атомарно принять заказ: увеличить остаток или создать товар и отправить заказ в архив."""
    if data.quantity <= 0:
        raise HTTPException(400, "Количество должно быть больше нуля")
    conn = db()
    conn.execute("BEGIN IMMEDIATE")
    order = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    if not order:
        conn.rollback()
        conn.close()
        raise HTTPException(404, "Заказ не найден")
    if order["archived"]:
        conn.rollback()
        conn.close()
        raise HTTPException(409, "Заказ уже находится в архиве")
    item = None
    if order["inventory_item_id"] is not None:
        item = conn.execute("SELECT id FROM inventory WHERE id=?", (order["inventory_item_id"],)).fetchone()
    if item is None:
        item = conn.execute("SELECT id FROM inventory WHERE lower(name)=lower(?) ORDER BY id LIMIT 1",
                            (order["item_name"],)).fetchone()
    if item:
        # Сначала используем явную связь с товаром, затем ищем одноимённый товар без учёта регистра.
        conn.execute("UPDATE inventory SET quantity=quantity+?,updated_at=? WHERE id=?",
                     (data.quantity, datetime.now().isoformat(), item["id"]))
        item_id = item["id"]
    else:
        category = (data.category or "").strip()
        if not category:
            conn.rollback()
            conn.close()
            raise HTTPException(400, "Выберите категорию для нового предмета")
        cur = conn.execute(
            """INSERT INTO inventory(name,category,quantity,location,unit,updated_at)
               VALUES(?,?,?,?,?,?)""",
            (order["item_name"], category, data.quantity, (data.location or "").strip(),
             (data.unit or "шт.").strip() or "шт.", datetime.now().isoformat()),
        )
        item_id = cur.lastrowid
    conn.execute("UPDATE orders SET archived=1,updated_at=? WHERE id=?",
                 (datetime.now().isoformat(), order_id))
    conn.commit()
    conn.close()
    return {"ok": True, "inventory_item_id": item_id}


# Складские позиции и справочники категорий/мест используются также формой приёмки заказа.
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


# Учёт смен и расчёт начислений; ставка возвращается вместе с каждой записью.
@app.get("/api/time")
def get_time(start: Optional[str] = None, end: Optional[str] = None, user_id: Optional[int] = None, user=Depends(current_user)):
    conn = db()
    query = "SELECT t.*, u.name user_name, u.hourly_rate FROM time_entries t JOIN users u ON u.id=t.user_id WHERE 1=1"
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
    if uid != user["id"] and not conn.execute("SELECT id FROM users WHERE id=? AND active=1", (uid,)).fetchone():
        conn.close()
        raise HTTPException(400, "Сотрудник не найден или отключён")
    cur = conn.execute("""INSERT INTO time_entries(user_id,date,start_time,end_time,note,created_at)
                          VALUES(?,?,?,?,?,?)""",
                       (uid, data.date, data.start_time, data.end_time, data.note, datetime.now().isoformat()))
    conn.commit()
    tid = cur.lastrowid
    conn.close()
    return {"id": tid}


@app.put("/api/time/{entry_id}")
def update_time(entry_id: int, data: TimeEntryUpdate, user=Depends(current_user)):
    if data.end_time <= data.start_time:
        raise HTTPException(400, "Время ухода должно быть позже времени прихода")
    conn = db()
    entry = conn.execute("SELECT user_id FROM time_entries WHERE id=?", (entry_id,)).fetchone()
    if not entry:
        conn.close()
        raise HTTPException(404, "Смена не найдена")
    if user["role"] != "admin" and entry["user_id"] != user["id"]:
        conn.close()
        raise HTTPException(403, "Можно изменять только свои смены")
    uid = data.user_id if user["role"] == "admin" and data.user_id else entry["user_id"]
    if uid != entry["user_id"] and not conn.execute("SELECT id FROM users WHERE id=? AND active=1", (uid,)).fetchone():
        conn.close()
        raise HTTPException(400, "Сотрудник не найден или отключён")
    conn.execute("""UPDATE time_entries SET user_id=?,date=?,start_time=?,end_time=?,note=?
                    WHERE id=?""",
                 (uid, data.date, data.start_time, data.end_time, data.note, entry_id))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.delete("/api/time/{entry_id}")
def delete_time(entry_id: int, user=Depends(current_user)):
    conn = db()
    entry = conn.execute("SELECT user_id FROM time_entries WHERE id=?", (entry_id,)).fetchone()
    if not entry:
        conn.close()
        raise HTTPException(404, "Смена не найдена")
    if user["role"] != "admin" and entry["user_id"] != user["id"]:
        conn.close()
        raise HTTPException(403, "Можно удалять только свои смены")
    conn.execute("DELETE FROM time_entries WHERE id=?", (entry_id,))
    conn.commit()
    conn.close()
    return {"ok": True}


# Категории и места — справочники склада; перед удалением проверяется, что они не используются товарами.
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


# Настройки и уведомления принадлежат конкретному пользователю и не читаются другими учётными записями.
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
    """Вернуть сумму размеров файлов пользователя для проверки квоты 15 ГБ."""
    row = conn.execute("SELECT COALESCE(SUM(size),0) AS total FROM user_files WHERE user_id=?", (uid,)).fetchone()
    return row["total"]


# Метаданные файлов хранятся в SQLite, сами файлы — на диске; владельцу доступны операции изменения.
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
    """Передавать файл на диск частями, чтобы контролировать квоту и не держать файл целиком в памяти."""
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


# Сводная статистика для главного экрана; подробные операции выполняются в профильных разделах.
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
