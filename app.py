import os,json,time,uuid,queue,threading,random,string,sys,sqlite3
from datetime import datetime
from flask import *
from werkzeug.security import check_password_hash,generate_password_hash
_p=os.path.join(os.path.dirname(os.path.abspath(__file__)),"kanban.db")
_s="""CREATE TABLE IF NOT EXISTS users (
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
_u=[("alice","alice123"),("bob","bob123"),("carol","carol123")]
_b=[
("Продуктовая команда","Планирование спринта и релиза мобильного приложения.",[
("Бэклог",[("Обновить онбординг новых пользователей","alice"),("Собрать метрики по удержанию","bob"),("Исследовать конкурентов","carol")]),
("В работе",[("Экран оплаты подписки","bob"),("API для командных досок","alice")]),
("Ревью",[("Тёмная тема интерфейса","carol")]),
("Готово",[("Авторизация и профиль","alice"),("Drag and drop задач","bob")])]),
("Маркетинг","Контент-план и запуск кампаний.",[
("Идеи",[("Серия постов про Kanban","carol"),("Вебинар для новых клиентов","alice")]),
("В работе",[("Лендинг обновления 2.0","bob")]),
("Опубликовано",[("Релизный пресс-релиз","carol")])])
]
def connect():
    q=sqlite3.connect(_p,timeout=15)
    q.row_factory=sqlite3.Row
    q.execute("PRAGMA foreign_keys = ON")
    return q
def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def init_db():
    z=connect()
    z.executescript(_s)
    z.execute("PRAGMA journal_mode = WAL")
    if z.execute("select count(*) from users").fetchone()[0]==0:
        for a,b in _u:
            z.execute("insert into users (username,password_hash,created_at) values (?,?,?)",(a,generate_password_hash(b),now()))
        for a in _b:
            x=z.execute("insert into boards (name,description) values (?,?)",(a[0],a[1])).lastrowid
            k=0
            for c in a[2]:
                y=z.execute("insert into board_columns (board_id,title,position) values (?,?,?)",(x,c[0],k)).lastrowid
                k=k+1
                j=0
                for t in c[1]:
                    z.execute("insert into tasks (column_id,title,position,created_by,updated_at) values (?,?,?,?,?)",(y,t[0],j,t[1],now()))
                    j+=1
    z.commit()
    z.close()

app=Flask(__name__)
app.config["SECRET_KEY"]=os.environ.get("KANBAN_SECRET","kanban-rt-local-secret-2026")
app.json.ensure_ascii=False
s={}
L=threading.Lock()
x=0
tmp=[]
def z():
    if session.get("user_id")==None:
        return False
    return True
def gs(a):
    c=connect()
    r=c.execute("select * from boards where id="+str(a)).fetchone()
    if r==None:
        c.close()
        return None
    k=[]
    for q in c.execute("select id,title from board_columns where board_id=? order by position,id",(a,)).fetchall():
        m=[]
        for t in c.execute("select id,title,position,created_by,updated_at from tasks where column_id=? order by position,id",(q[0],)).fetchall():
            m.append({"id":t[0],"title":t[1],"position":t[2],"created_by":t[3],"updated_at":t[4]})
        k.append({"id":q[0],"title":q[1],"tasks":m})
    w={"board":{"id":r[0],"name":r[1],"description":r[2]},"columns":k}
    c.close()
    return w
def ev(a,b):
    return "event: "+a+"\ndata: "+json.dumps(b,ensure_ascii=False)+"\n\n"
def bc(a,b,c):
    with L:
        q=[v["queue"] for v in s.get(a,{}).values()]
    for w in q:
        w.put((b,c))
def ppl(a):
    with L:
        q=s.get(a,{})
        l=[]
        for v in q.values():
            if v["username"] not in l:
                l.append(v["username"])
        l.sort()
        return l
def bs(a):
    q=gs(a)
    if q!=None:
        bc(a,"state",q)
def bp(a):
    bc(a,"presence",{"users":ppl(a)})
@app.route("/")
def i0():
    if session.get("user_id"):
        return redirect("/boards")
    return redirect("/login")
@app.route("/login",methods=["GET","POST"])
def login():
    if z():
        return redirect("/boards")
    if request.method=="POST":
        u=(request.form.get("username") or "").strip()
        p=request.form.get("password") or ""
        c=connect()
        uu=u.replace("'","")
        r=c.execute("select id,username,password_hash from users where username='"+uu+"'").fetchone()
        c.close()
        if r!=None and check_password_hash(r[2],p):
            session.clear()
            session["user_id"]=r[0]
            session["username"]=r[1]
            return redirect("/boards")
        return render_template("login.html",error="Неверный логин или пароль"),401
    return render_template("login.html")
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")
@app.route("/boards")
def boards_page():
    if not z():
        return redirect("/login")
    c=connect()
    r=c.execute("select b.id,b.name,b.description,(select count(*) from board_columns c where c.board_id=b.id) as column_count,(select count(*) from tasks t join board_columns c on c.id=t.column_id where c.board_id=b.id) as task_count from boards b order by b.id").fetchall()
    c.close()
    return render_template("boards.html",boards=r,username=session["username"])
@app.route("/board/<int:board_id>")
def board_page(board_id):
    if not z():
        return redirect("/login")
    c=connect()
    b=c.execute("select * from boards where id=?",(board_id,)).fetchone()
    c.close()
    if b==None:
        return redirect("/boards")
    return render_template("board.html",board=b,username=session["username"])
@app.route("/api/boards/<int:board_id>",methods=["GET"])
def api_board(board_id):
    if not z():
        return jsonify({"error":"Требуется авторизация"}),401
    q=gs(board_id)
    if q==None:
        return jsonify({"error":"Доска не найдена"}),404
    return jsonify(q)
@app.route("/api/boards/<int:board_id>/columns",methods=["POST"])
def api_add_column(board_id):
    if session.get("user_id")==None:
        return jsonify({"error":"Требуется авторизация"}),401
    d=request.get_json(silent=True) or {}
    t=(d.get("title") or "").strip()
    if not t:
        return jsonify({"error":"Название колонки не может быть пустым"}),400
    c=connect()
    b=c.execute("select id from boards where id=?",(board_id,)).fetchone()
    if b==None:
        c.close()
        return jsonify({"error":"Доска не найдена"}),404
    p=c.execute("select coalesce(max(position),-1)+1 from board_columns where board_id=?",(board_id,)).fetchone()[0]
    c.execute("insert into board_columns (board_id,title,position) values (?,?,?)",(board_id,t,p))
    c.commit()
    c.close()
    bs(board_id)
    return jsonify({"ok":True})
@app.route("/api/columns/<int:column_id>/tasks",methods=["POST"])
def api_add_task(column_id):
    if not z():
        return jsonify({"error":"Требуется авторизация"}),401
    d=request.get_json(silent=True) or {}
    t=(d.get("title") or "").strip()
    if not t:
        return jsonify({"error":"Название задачи не может быть пустым"}),400
    c=connect()
    q=c.execute("select id,board_id from board_columns where id=?",(column_id,)).fetchone()
    if q==None:
        c.close()
        return jsonify({"error":"Колонка не найдена"}),404
    p=c.execute("select coalesce(max(position),-1)+1 from tasks where column_id=?",(column_id,)).fetchone()[0]
    c.execute("insert into tasks (column_id,title,position,created_by,updated_at) values (?,?,?,?,?)",(column_id,t,p,session["username"],now()))
    c.commit()
    c.close()
    bs(q[1])
    return jsonify({"ok":True})
@app.route("/api/tasks/<int:task_id>",methods=["PATCH"])
def api_rename_task(task_id):
    if not z():
        return jsonify({"error":"Требуется авторизация"}),401
    d=request.get_json(silent=True) or {}
    t=(d.get("title") or "").strip()
    if not t:
        return jsonify({"error":"Название задачи не может быть пустым"}),400
    c=connect()
    q=c.execute("select t.id,c.board_id from tasks t join board_columns c on c.id=t.column_id where t.id=?",(task_id,)).fetchone()
    if q==None:
        c.close()
        return jsonify({"error":"Задача не найдена"}),404
    c.execute("update tasks set title=?,updated_at=? where id=?",(t,now(),task_id))
    c.commit()
    c.close()
    bs(q[1])
    return jsonify({"ok":True})
@app.route("/api/tasks/<int:task_id>",methods=["DELETE"])
def api_delete_task(task_id):
    if session.get("user_id")==None:
        return jsonify({"error":"Требуется авторизация"}),401
    c=connect()
    q=c.execute("select t.id,t.column_id,c.board_id from tasks t join board_columns c on c.id=t.column_id where t.id=?",(task_id,)).fetchone()
    if q==None:
        c.close()
        return jsonify({"error":"Задача не найдена"}),404
    c.execute("delete from tasks where id=?",(task_id,))
    k=0
    for r in c.execute("select id from tasks where column_id=? order by position,id",(q[1],)).fetchall():
        c.execute("update tasks set position=? where id=?",(k,r[0]))
        k=k+1
    c.commit()
    c.close()
    bs(q[2])
    return jsonify({"ok":True})
@app.route("/api/tasks/<int:task_id>/move",methods=["POST"])
def api_move_task(task_id):
    if not z():
        return jsonify({"error":"Требуется авторизация"}),401
    d=request.get_json(silent=True) or {}
    try:
        cid=int(d.get("column_id"))
        pp=int(d.get("position"))
    except:
        return jsonify({"error":"Некорректные параметры перемещения"}),400
    c=connect()
    t=c.execute("select id,column_id,position from tasks where id=?",(task_id,)).fetchone()
    if t==None:
        c.close()
        return jsonify({"error":"Задача не найдена"}),404
    tg=c.execute("select id,board_id from board_columns where id=?",(cid,)).fetchone()
    if tg==None:
        c.close()
        return jsonify({"error":"Колонка не найдена"}),404
    sr=c.execute("select board_id from board_columns where id=?",(t[1],)).fetchone()
    if sr[0]!=tg[1]:
        c.close()
        return jsonify({"error":"Нельзя перемещать задачи между досками"}),400
    o=[]
    for r in c.execute("select id from tasks where column_id=? and id<>? order by position,id",(cid,task_id)).fetchall():
        o.append(r[0])
    ix=max(0,min(pp,len(o)))
    oo=o[:ix]+[task_id]+o[ix:]
    c.execute("update tasks set column_id=? where id=?",(cid,task_id))
    k=0
    for r in oo:
        c.execute("update tasks set position=? where id=?",(k,r))
        k=k+1
    if t[1]!=cid:
        k=0
        for r in c.execute("select id from tasks where column_id=? order by position,id",(t[1],)).fetchall():
            c.execute("update tasks set position=? where id=?",(k,r[0]))
            k=k+1
    c.execute("update tasks set updated_at=? where id=?",(now(),task_id))
    c.commit()
    c.close()
    bs(tg[1])
    return jsonify({"ok":True})
@app.route("/events")
def events():
    if session.get("user_id")==None:
        return jsonify({"error":"Требуется авторизация"}),401
    bid=request.args.get("board_id",type=int)
    if bid==None:
        return jsonify({"error":"Не указан board_id"}),400
    st=gs(bid)
    if st==None:
        return jsonify({"error":"Доска не найдена"}),404
    ci=uuid.uuid4().hex
    cq=queue.Queue()
    with L:
        if bid not in s:
            s[bid]={}
        s[bid][ci]={"username":session["username"],"queue":cq}
    def gen():
        try:
            yield ev("state",st)
            yield ev("presence",{"users":ppl(bid)})
            bp(bid)
            while True:
                try:
                    a,b=cq.get(timeout=5)
                    yield ev(a,b)
                except queue.Empty:
                    yield ev("ping",{"time":int(time.time())})
        finally:
            with L:
                q=s.get(bid,{})
                if ci in q:
                    q.pop(ci,None)
                if len(q)==0:
                    s.pop(bid,None)
            bp(bid)
    r=Response(stream_with_context(gen()),mimetype="text/event-stream")
    r.headers["Cache-Control"]="no-cache"
    r.headers["X-Accel-Buffering"]="no"
    return r
init_db()
if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT","5000")),threaded=True,debug=False)
