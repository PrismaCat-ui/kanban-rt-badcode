BEGIN TRANSACTION;
CREATE TABLE board_columns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id INTEGER NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    position INTEGER NOT NULL
);
INSERT INTO "board_columns" VALUES(1,1,'Бэклог',0);
INSERT INTO "board_columns" VALUES(2,1,'В работе',1);
INSERT INTO "board_columns" VALUES(3,1,'Ревью',2);
INSERT INTO "board_columns" VALUES(4,1,'Готово',3);
INSERT INTO "board_columns" VALUES(5,2,'Идеи',0);
INSERT INTO "board_columns" VALUES(6,2,'В работе',1);
INSERT INTO "board_columns" VALUES(7,2,'Опубликовано',2);
CREATE TABLE boards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT ''
);
INSERT INTO "boards" VALUES(1,'Продуктовая команда','Планирование спринта и релиза мобильного приложения.');
INSERT INTO "boards" VALUES(2,'Маркетинг','Контент-план и запуск кампаний.');
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    column_id INTEGER NOT NULL REFERENCES board_columns(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    position INTEGER NOT NULL,
    created_by TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
INSERT INTO "tasks" VALUES(1,1,'Обновить онбординг новых пользователей',0,'alice','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(2,1,'Собрать метрики по удержанию',1,'bob','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(3,1,'Исследовать конкурентов',2,'carol','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(4,2,'Экран оплаты подписки',0,'bob','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(5,2,'API для командных досок',1,'alice','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(6,3,'Тёмная тема интерфейса',0,'carol','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(7,4,'Авторизация и профиль',0,'alice','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(8,4,'Drag and drop задач',1,'bob','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(9,5,'Серия постов про Kanban',0,'carol','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(10,5,'Вебинар для новых клиентов',1,'alice','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(11,6,'Лендинг обновления 2.0',0,'bob','2026-12-10 14:59:54');
INSERT INTO "tasks" VALUES(12,7,'Релизный пресс-релиз',0,'carol','2026-12-10 14:59:54');
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
INSERT INTO "users" VALUES(1,'alice','scrypt:32768:8:1$XEZJ5St4qB0uAHxS$9d4b53861079c04b3c3ef87a555d92d8b0dc5ab89a5b95ba05a7ae496b2d9c4f8ff8a1310fe5c17440c7ce437313645fa42aaff9c9e45a090c269824db327ac2','2026-12-10 14:59:54');
INSERT INTO "users" VALUES(2,'bob','scrypt:32768:8:1$ZZdtU7M6VYfHLUsY$0d258e9c17b000ecb3f2e9bc4260ab0d954181ab0effc423d8352ea5baff8ee781c3432570e9ccbc5fa5c22b46adf44176805f6564e18047c54448be99b352b7','2026-12-10 14:59:54');
INSERT INTO "users" VALUES(3,'carol','scrypt:32768:8:1$qgehth1dKNnzUKSX$282d4ba65b605527dc1c047f26a2da8557b7269d80906e937efd67bc7d16295c5950c97f0dbffc6a507526aa5bf683dc85fc3b0984f525af9f6a59164b81ef70','2026-12-10 14:59:54');
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('users',3);
INSERT INTO "sqlite_sequence" VALUES('boards',2);
INSERT INTO "sqlite_sequence" VALUES('board_columns',7);
INSERT INTO "sqlite_sequence" VALUES('tasks',12);
COMMIT;
