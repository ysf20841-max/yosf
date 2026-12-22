import io, os, re, secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_file, session, url_for
from flask_sqlalchemy import SQLAlchemy
from openpyxl import Workbook, load_workbook
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
# SQLite مدمجة مع بايثون، والملف يُنشأ تلقائياً داخل مجلد instance
db_url = os.getenv("DATABASE_URL", "sqlite:///raqmiyat.db")
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    SQLALCHEMY_DATABASE_URI=db_url,
    SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.getenv("RENDER")),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
)
db = SQLAlchemy(app)
KINDS = {"screen": "شاشات", "glass": "لزقات"}

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    pw = db.Column(db.String(255), nullable=False)
    admin = db.Column(db.Boolean, default=False)

class Group(db.Model):
    """سطر واحد من الإكسل: موديلات تركب على بعضها"""
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(10), nullable=False)
    models = db.Column(db.Text, nullable=False)  # موديل في كل سطر
    note = db.Column(db.Text, default="")

class Gmail(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(200), unique=True, nullable=False)
    password = db.Column(db.String(200))  # تُمسح بعد التسليم
    used_by = db.Column(db.String(50))
    used_at = db.Column(db.DateTime)

with app.app_context():
    db.create_all()
    if not User.query.filter_by(admin=True).first():
        # حساب المدير الأول (محفوظة البصمة فقط، لا كلمة السر)
        first_pw = os.getenv("ADMIN_PASSWORD")
        db.session.add(User(name=os.getenv("ADMIN_USER", "admin@raqmiyat.local"), admin=True,
                            pw=generate_password_hash(first_pw) if first_pw else "scrypt:32768:8:1$IO8pMyXrkCGkDSCI$d583a8666ab4487564f39b16cc4366a4b1e0e93f273ba088b73bde4eecc8b91951a471162711f3adbbd37b662d4bbf87e70c0c54feb8da11fadf76ed70465379"))
        db.session.commit()

def current_user():
    return db.session.get(User, session.get("uid", 0))

@app.context_processor
def inject():
    session.setdefault("csrf", secrets.token_hex(16))
    return {"me": current_user(), "csrf": session["csrf"], "KINDS": KINDS}

@app.before_request
def csrf_check():
    if request.method == "POST":
        sent = request.form.get("csrf") or request.headers.get("X-CSRF")
        if not sent or sent != session.get("csrf"):
            abort(400)

def need(admin=False):
    def deco(f):
        @wraps(f)
        def inner(*a, **k):
            u = current_user()
            if not u:
                return redirect(url_for("login"))
            if admin and not u.admin:
                abort(403)
            return f(*a, **k)
        return inner
    return deco

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = User.query.filter_by(name=request.form["name"].strip()).first()
        if u and check_password_hash(u.pw, request.form["password"]):
            session.clear()
            session.permanent = True
            session["uid"] = u.id
            return redirect(url_for("home"))
        flash("اسم المستخدم أو كلمة السر غير صحيحة")
    return render_template("login.html")

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ---------- البحث ----------
def words(s):
    s = s.lower().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    return " ".join(re.sub(r"[-_()]", " ", s).split())

def match(query, model):
    q, m = words(query), words(model)
    return f" {q} " in f" {m} " or q.replace(" ", "") == m.replace(" ", "")

@app.route("/")
@need()
def home():
    q = request.args.get("q", "").strip()[:60]
    kind = request.args.get("kind") if request.args.get("kind") in KINDS else "screen"
    results, suggestions = [], set()
    if words(q):
        for g in Group.query.filter_by(kind=kind):
            models = g.models.split("\n")
            hits = [m for m in models if match(q, m)]
            if hits:
                results.append({"hits": hits, "others": [m for m in models if m not in hits], "note": g.note})
            else:
                suggestions.update(m for m in models if words(q).replace(" ", "") in words(m).replace(" ", ""))
    return render_template("home.html", q=q, kind=kind, results=results, suggestions=sorted(suggestions)[:12])

# ---------- حسابات Gmail ----------
@app.route("/gmail")
@need()
def gmail():
    return render_template("gmail.html")

@app.post("/gmail/create")
@need()
def gmail_create():
    for row in Gmail.query.filter_by(used_by=None).order_by(Gmail.id).limit(10).all():
        data = {"email": row.email, "password": row.password}
        # تحديث مشروط حتى لا يأخذ موظفان نفس الحساب
        taken = Gmail.query.filter_by(id=row.id, used_by=None).update(
            {"used_by": current_user().name, "used_at": datetime.utcnow(), "password": None})
        db.session.commit()
        if taken:
            return jsonify(data), 200, {"Cache-Control": "no-store"}
    return jsonify(error="لا يوجد حساب متاح حالياً، راجع المدير"), 409

# ---------- لوحة المدير ----------
def add_group(kind, cells, note=""):
    parts = [p.strip() for c in cells if c is not None for p in re.split(r"[,،/\n]", str(c))]
    models = "\n".join(dict.fromkeys(p for p in parts if p))
    if "\n" not in models or Group.query.filter_by(kind=kind, models=models).first():
        return 0
    db.session.add(Group(kind=kind, models=models, note=note))
    return 1

@app.route("/admin")
@need(admin=True)
def admin():
    return render_template("admin.html", users=User.query.order_by(User.id).all(),
        free=Gmail.query.filter_by(used_by=None).count(),
        used=Gmail.query.filter(Gmail.used_by.isnot(None)).order_by(Gmail.used_at.desc()).limit(50).all(),
        counts={k: Group.query.filter_by(kind=k).count() for k in KINDS})

@app.post("/admin/<action>")
@need(admin=True)
def admin_action(action):
    f = request.form
    if action == "password":
        if len(f["password"]) < 8:
            flash("كلمة السر يجب أن تكون 8 أحرف على الأقل")
        else:
            current_user().pw = generate_password_hash(f["password"])
            flash("تم تغيير كلمة السر")
    elif action == "user":
        name, pw = f["name"].strip(), f["password"]
        if not name or len(pw) < 6:
            flash("اكتب اسماً وكلمة سر من 6 أحرف على الأقل")
        elif User.query.filter_by(name=name).first():
            flash("الاسم مستخدم من قبل")
        else:
            db.session.add(User(name=name, pw=generate_password_hash(pw)))
            flash("تم إنشاء الحساب")
    elif action == "delete-user":
        u = db.session.get(User, int(f["id"]))
        if u and not u.admin:
            db.session.delete(u)
            flash("تم حذف الحساب")
    elif action == "gmail":
        n, seen = 0, set()
        for line in (f.get("lines") or f"{f.get('email', '')},{f.get('secret', '')}").splitlines():
            p = re.split(r"[\s,;:|]+", line.strip(), maxsplit=1)
            if len(p) == 2 and "@" in p[0] and p[0] not in seen and not Gmail.query.filter_by(email=p[0]).first():
                seen.add(p[0])
                db.session.add(Gmail(email=p[0], password=p[1]))
                n += 1
        flash(f"أضيف {n} حساب")
    elif action == "row" and f["kind"] in KINDS:
        flash("تمت الإضافة" if add_group(f["kind"], f.getlist("models"), f.get("note", "").strip())
              else "لم تتم الإضافة: اكتب موديلين على الأقل، أو أن السطر موجود")
    elif action == "excel":
        try:
            wb = load_workbook(request.files["file"], read_only=True, data_only=True)
        except Exception:
            flash("الملف غير صالح، ارفع ملف xlsx")
            return redirect(url_for("admin"))
        if f.get("replace"):
            Group.query.filter(Group.kind.in_([k for k, v in KINDS.items() if v in wb.sheetnames])).delete()
        n = 0
        for kind, sheet in KINDS.items():
            if sheet not in wb.sheetnames:
                continue
            rows = wb[sheet].iter_rows(values_only=True)
            head = [str(h or "").strip() for h in next(rows, [])]
            ni = head.index("ملاحظات") if "ملاحظات" in head else None
            for r in rows:
                note = str(r[ni] or "") if ni is not None and ni < len(r) else ""
                n += add_group(kind, [c for i, c in enumerate(r) if i != ni], note)
        flash(f"تم استيراد {n} سطر" if n else "لم يُستورد شيء: تأكد من أسماء الأوراق (شاشات، لزقات)")
    db.session.commit()
    return redirect(url_for("admin"))

def workbook(rows_by_kind):
    wb = Workbook()
    wb.remove(wb.active)
    for kind, sheet in KINDS.items():
        ws = wb.create_sheet(sheet)
        ws.sheet_view.rightToLeft = True
        ws.append(["ملاحظات", "الموديل", "بديل 1", "بديل 2", "بديل 3"])
        for r in rows_by_kind.get(kind, []):
            ws.append(r)
        for col in "ABCDE":
            ws.column_dimensions[col].width = 22
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return send_file(out, as_attachment=True, download_name="raqmiyat.xlsx")

@app.route("/admin/export")
@need(admin=True)
def export():
    return workbook({k: [[g.note, *g.models.split("\n")] for g in Group.query.filter_by(kind=k)] for k in KINDS})

if __name__ == "__main__":
    app.run(debug=False)
