"""Kanban RT 2007 - канбан-доска в стиле 2007 года (Aero Glass / Web 2.0).

Flask, SQLite, Server-Sent Events. HTTP API и демо-данные совместимы
с исходной версией Kanban RT, запросы к базе параметризованы.
"""

import json
import os
import queue
import sqlite3
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    stream_with_context,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = os.environ.get("KANBAN_DB") or str(BASE_DIR / "kanban.db")

SCHEMA = """CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS boards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS board_columns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id INTEGER NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    position INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    column_id INTEGER NOT NULL REFERENCES board_columns(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    position INTEGER NOT NULL,
    created_by TEXT NOT NULL,
    updated_at TEXT NOT NULL
);"""

DEMO_USERS = [("alice", "alice123"), ("bob", "bob123"), ("carol", "carol123")]

DEMO_BOARDS = [
    (
        "Продуктовая команда",
        "Планирование спринта и релиза мобильного приложения.",
        [
            (
                "Бэклог",
                [
                    ("Обновить онбординг новых пользователей", "alice"),
                    ("Собрать метрики по удержанию", "bob"),
                    ("Исследовать конкурентов", "carol"),
                ],
            ),
            (
                "В работе",
                [
                    ("Экран оплаты подписки", "bob"),
                    ("API для командных досок", "alice"),
                ],
            ),
            ("Ревью", [("Тёмная тема интерфейса", "carol")]),
            (
                "Готово",
                [
                    ("Авторизация и профиль", "alice"),
                    ("Drag and drop задач", "bob"),
                ],
            ),
        ],
    ),
    (
        "Маркетинг",
        "Контент-план и запуск кампаний.",
        [
            (
                "Идеи",
                [
                    ("Серия постов про Kanban", "carol"),
                    ("Вебинар для новых клиентов", "alice"),
                ],
            ),
            ("В работе", [("Лендинг обновления 2.0", "bob")]),
            ("Опубликовано", [("Релизный пресс-релиз", "carol")]),
        ],
    ),
]


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db():
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        conn.execute("PRAGMA journal_mode = WAL")
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            for username, password in DEMO_USERS:
                conn.execute(
                    "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                    (username, generate_password_hash(password), now()),
                )
            for name, description, columns in DEMO_BOARDS:
                board_id = conn.execute(
                    "INSERT INTO boards (name, description) VALUES (?, ?)",
                    (name, description),
                ).lastrowid
                for column_pos, (column_title, tasks) in enumerate(columns):
                    column_id = conn.execute(
                        "INSERT INTO board_columns (board_id, title, position) VALUES (?, ?, ?)",
                        (board_id, column_title, column_pos),
                    ).lastrowid
                    for task_pos, (task_title, author) in enumerate(tasks):
                        conn.execute(
                            "INSERT INTO tasks (column_id, title, position, created_by, updated_at) "
                            "VALUES (?, ?, ?, ?, ?)",
                            (column_id, task_title, task_pos, author, now()),
                        )
        conn.commit()
    finally:
        conn.close()


app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("KANBAN_SECRET", "kanban-rt-2007-local-secret"),
    SESSION_COOKIE_NAME="kanban2007_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)
app.json.ensure_ascii = False

subscribers = {}
subscribers_lock = threading.Lock()


def is_authenticated():
    return session.get("user_id") is not None


def get_board(board_id):
    conn = connect()
    try:
        board = conn.execute("SELECT * FROM boards WHERE id = ?", (board_id,)).fetchone()
        if board is None:
            return None
        columns = []
        for column in conn.execute(
            "SELECT id, title FROM board_columns WHERE board_id = ? ORDER BY position, id",
            (board_id,),
        ).fetchall():
            tasks = [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "position": row["position"],
                    "created_by": row["created_by"],
                    "updated_at": row["updated_at"],
                }
                for row in conn.execute(
                    "SELECT id, title, position, created_by, updated_at "
                    "FROM tasks WHERE column_id = ? ORDER BY position, id",
                    (column["id"],),
                ).fetchall()
            ]
            columns.append({"id": column["id"], "title": column["title"], "tasks": tasks})
        return {
            "board": {"id": board["id"], "name": board["name"], "description": board["description"]},
            "columns": columns,
        }
    finally:
        conn.close()


def sse_event(event, payload):
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def broadcast(board_id, event, payload):
    with subscribers_lock:
        queues = [entry["queue"] for entry in subscribers.get(board_id, {}).values()]
    for target in queues:
        target.put((event, payload))


def online_users(board_id):
    with subscribers_lock:
        entries = list(subscribers.get(board_id, {}).values())
    users = sorted({entry["username"] for entry in entries})
    return users


def broadcast_state(board_id):
    state = get_board(board_id)
    if state is not None:
        broadcast(board_id, "state", state)


def broadcast_presence(board_id):
    broadcast(board_id, "presence", {"users": online_users(board_id)})


def clean_title(data):
    value = data.get("title")
    return value.strip() if isinstance(value, str) else ""


@app.route("/")
def index():
    if is_authenticated():
        return redirect("/boards")
    return redirect("/login")


@app.route("/login", methods=["GET", "POST"])
def login():
    if is_authenticated():
        return redirect("/boards")
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        conn = connect()
        try:
            user = conn.execute(
                "SELECT id, username, password_hash FROM users WHERE username = ?",
                (username,),
            ).fetchone()
        finally:
            conn.close()
        if user is not None and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect("/boards")
        return render_template("login.html", error="Неверный логин или пароль", username=username), 401
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


@app.route("/boards")
def boards_page():
    if not is_authenticated():
        return redirect("/login")
    conn = connect()
    try:
        boards = conn.execute(
            "SELECT b.id, b.name, b.description, "
            "(SELECT COUNT(*) FROM board_columns c WHERE c.board_id = b.id) AS column_count, "
            "(SELECT COUNT(*) FROM tasks t JOIN board_columns c ON c.id = t.column_id "
            " WHERE c.board_id = b.id) AS task_count "
            "FROM boards b ORDER BY b.id"
        ).fetchall()
    finally:
        conn.close()
    totals = {
        "boards": len(boards),
        "columns": sum(row["column_count"] for row in boards),
        "tasks": sum(row["task_count"] for row in boards),
    }
    return render_template("boards.html", boards=boards, username=session["username"], totals=totals)


@app.route("/board/<int:board_id>")
def board_page(board_id):
    if not is_authenticated():
        return redirect("/login")
    conn = connect()
    try:
        board = conn.execute("SELECT * FROM boards WHERE id = ?", (board_id,)).fetchone()
    finally:
        conn.close()
    if board is None:
        return redirect("/boards")
    return render_template("board.html", board=board, username=session["username"])


@app.route("/healthz")
def healthz():
    return jsonify({"ok": True, "app": "kanban-rt-2007"})


@app.route("/api/boards/<int:board_id>", methods=["GET"])
def api_board(board_id):
    if not is_authenticated():
        return jsonify({"error": "Требуется авторизация"}), 401
    state = get_board(board_id)
    if state is None:
        return jsonify({"error": "Доска не найдена"}), 404
    return jsonify(state)


@app.route("/api/boards/<int:board_id>/columns", methods=["POST"])
def api_add_column(board_id):
    if not is_authenticated():
        return jsonify({"error": "Требуется авторизация"}), 401
    title = clean_title(request.get_json(silent=True) or {})
    if not title:
        return jsonify({"error": "Название колонки не может быть пустым"}), 400
    conn = connect()
    try:
        board = conn.execute("SELECT id FROM boards WHERE id = ?", (board_id,)).fetchone()
        if board is None:
            return jsonify({"error": "Доска не найдена"}), 404
        position = conn.execute(
            "SELECT COALESCE(MAX(position), -1) + 1 FROM board_columns WHERE board_id = ?",
            (board_id,),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO board_columns (board_id, title, position) VALUES (?, ?, ?)",
            (board_id, title, position),
        )
        conn.commit()
    finally:
        conn.close()
    broadcast_state(board_id)
    return jsonify({"ok": True})


@app.route("/api/columns/<int:column_id>/tasks", methods=["POST"])
def api_add_task(column_id):
    if not is_authenticated():
        return jsonify({"error": "Требуется авторизация"}), 401
    title = clean_title(request.get_json(silent=True) or {})
    if not title:
        return jsonify({"error": "Название задачи не может быть пустым"}), 400
    conn = connect()
    try:
        column = conn.execute(
            "SELECT id, board_id FROM board_columns WHERE id = ?", (column_id,)
        ).fetchone()
        if column is None:
            return jsonify({"error": "Колонка не найдена"}), 404
        position = conn.execute(
            "SELECT COALESCE(MAX(position), -1) + 1 FROM tasks WHERE column_id = ?",
            (column_id,),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO tasks (column_id, title, position, created_by, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (column_id, title, position, session["username"], now()),
        )
        conn.commit()
    finally:
        conn.close()
    broadcast_state(column["board_id"])
    return jsonify({"ok": True})


@app.route("/api/tasks/<int:task_id>", methods=["PATCH"])
def api_rename_task(task_id):
    if not is_authenticated():
        return jsonify({"error": "Требуется авторизация"}), 401
    title = clean_title(request.get_json(silent=True) or {})
    if not title:
        return jsonify({"error": "Название задачи не может быть пустым"}), 400
    conn = connect()
    try:
        task = conn.execute(
            "SELECT t.id, c.board_id FROM tasks t "
            "JOIN board_columns c ON c.id = t.column_id WHERE t.id = ?",
            (task_id,),
        ).fetchone()
        if task is None:
            return jsonify({"error": "Задача не найдена"}), 404
        conn.execute(
            "UPDATE tasks SET title = ?, updated_at = ? WHERE id = ?",
            (title, now(), task_id),
        )
        conn.commit()
    finally:
        conn.close()
    broadcast_state(task["board_id"])
    return jsonify({"ok": True})


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def api_delete_task(task_id):
    if not is_authenticated():
        return jsonify({"error": "Требуется авторизация"}), 401
    conn = connect()
    try:
        task = conn.execute(
            "SELECT t.id, t.column_id, c.board_id FROM tasks t "
            "JOIN board_columns c ON c.id = t.column_id WHERE t.id = ?",
            (task_id,),
        ).fetchone()
        if task is None:
            return jsonify({"error": "Задача не найдена"}), 404
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        for position, row in enumerate(
            conn.execute(
                "SELECT id FROM tasks WHERE column_id = ? ORDER BY position, id",
                (task["column_id"],),
            ).fetchall()
        ):
            conn.execute("UPDATE tasks SET position = ? WHERE id = ?", (position, row["id"]))
        conn.commit()
    finally:
        conn.close()
    broadcast_state(task["board_id"])
    return jsonify({"ok": True})


@app.route("/api/tasks/<int:task_id>/move", methods=["POST"])
def api_move_task(task_id):
    if not is_authenticated():
        return jsonify({"error": "Требуется авторизация"}), 401
    data = request.get_json(silent=True) or {}
    try:
        target_column_id = int(data.get("column_id"))
        target_position = int(data.get("position"))
    except (TypeError, ValueError):
        return jsonify({"error": "Некорректные параметры перемещения"}), 400
    conn = connect()
    try:
        task = conn.execute(
            "SELECT id, column_id, position FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
        if task is None:
            return jsonify({"error": "Задача не найдена"}), 404
        target_column = conn.execute(
            "SELECT id, board_id FROM board_columns WHERE id = ?", (target_column_id,)
        ).fetchone()
        if target_column is None:
            return jsonify({"error": "Колонка не найдена"}), 404
        source_column = conn.execute(
            "SELECT board_id FROM board_columns WHERE id = ?", (task["column_id"],)
        ).fetchone()
        if source_column["board_id"] != target_column["board_id"]:
            return jsonify({"error": "Нельзя перемещать задачи между досками"}), 400

        ordered_ids = [
            row["id"]
            for row in conn.execute(
                "SELECT id FROM tasks WHERE column_id = ? AND id <> ? ORDER BY position, id",
                (target_column_id, task_id),
            ).fetchall()
        ]
        insert_at = max(0, min(target_position, len(ordered_ids)))
        ordered_ids.insert(insert_at, task_id)

        conn.execute(
            "UPDATE tasks SET column_id = ? WHERE id = ?", (target_column_id, task_id)
        )
        for position, row_id in enumerate(ordered_ids):
            conn.execute("UPDATE tasks SET position = ? WHERE id = ?", (position, row_id))
        if task["column_id"] != target_column_id:
            for position, row in enumerate(
                conn.execute(
                    "SELECT id FROM tasks WHERE column_id = ? ORDER BY position, id",
                    (task["column_id"],),
                ).fetchall()
            ):
                conn.execute("UPDATE tasks SET position = ? WHERE id = ?", (position, row["id"]))
        conn.execute("UPDATE tasks SET updated_at = ? WHERE id = ?", (now(), task_id))
        conn.commit()
    finally:
        conn.close()
    broadcast_state(target_column["board_id"])
    return jsonify({"ok": True})


@app.route("/events")
def events():
    if not is_authenticated():
        return jsonify({"error": "Требуется авторизация"}), 401
    board_id = request.args.get("board_id", type=int)
    if board_id is None:
        return jsonify({"error": "Не указан board_id"}), 400
    initial_state = get_board(board_id)
    if initial_state is None:
        return jsonify({"error": "Доска не найдена"}), 404

    client_id = uuid.uuid4().hex
    client_queue = queue.Queue()
    username = session["username"]
    with subscribers_lock:
        subscribers.setdefault(board_id, {})[client_id] = {
            "username": username,
            "queue": client_queue,
        }

    def generate():
        try:
            yield sse_event("state", initial_state)
            yield sse_event("presence", {"users": online_users(board_id)})
            broadcast_presence(board_id)
            while True:
                try:
                    event, payload = client_queue.get(timeout=5)
                    yield sse_event(event, payload)
                except queue.Empty:
                    yield sse_event("ping", {"time": int(time.time())})
        finally:
            with subscribers_lock:
                entries = subscribers.get(board_id, {})
                entries.pop(client_id, None)
                if not entries:
                    subscribers.pop(board_id, None)
            broadcast_presence(board_id)

    response = Response(stream_with_context(generate()), mimetype="text/event-stream")
    response.headers["Cache-Control"] = "no-cache"
    response.headers["X-Accel-Buffering"] = "no"
    return response


init_db()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("KANBAN_HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "5000")),
        threaded=True,
        debug=False,
    )
