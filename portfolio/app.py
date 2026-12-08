import os, re, secrets, sqlite3, time
from datetime import timedelta, datetime
from functools import wraps
from werkzeug.security import check_password_hash, generate_password_hash
from flask import (Flask, abort, flash, g, redirect, render_template, request, session, url_for)

BASE = os.path.dirname(os.path.abspath(__file__))
INSTANCE = os.path.join(BASE, "instance"); os.makedirs(INSTANCE, exist_ok=True)
DB_PATH = os.path.join(INSTANCE, "portfolio.db")

def _secret():
    if os.environ.get("SECRET_KEY"): return os.environ["SECRET_KEY"]
    path = os.path.join(INSTANCE, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as f: f.write(secrets.token_hex(32))
    return open(path).read().strip()

app = Flask(__name__, instance_path=INSTANCE)
UPLOADS = os.path.join(BASE, "static", "uploads"); os.makedirs(UPLOADS, exist_ok=True)
app.config.update(MAX_CONTENT_LENGTH=30 * 1024 * 1024, SECRET_KEY=_secret(), PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=bool(os.environ.get("HTTPS")))

DEFAULT_PROFILE = dict(
    name="Alex Rivera", role="Full-stack developer", location="Manila, Philippines",
    status="Open to new projects", email="alex@example.com",
    tagline="I design and build dependable web applications, from the database to the interface.",
    about="I'm a full-stack developer with five years of experience shipping Python services and fast, accessible interfaces for startups and small teams.\n\nI care about clear requirements, tested code and software that is easy to maintain long after launch.",
    github="https://github.com/", linkedin="https://linkedin.com/", dedication="")
PROFILE_FIELDS = list(DEFAULT_PROFILE)

SEED_PROJECTS = [
 ("inventory-api","Inventory API","REST API tracking stock across 12 warehouses.",
  "Flask and PostgreSQL service handling 40k requests a day, with role-based access, audit logs and a nightly reconciliation job that cut stock discrepancies by 60%.",
  "Python, Flask, PostgreSQL",2024,"","#0f766e",1),
 ("budget-tracker","Budget Tracker","Personal finance dashboard with monthly reports.",
  "Imports bank CSV files, categorises transactions and charts spending over time. SQLite storage keeps it simple to self-host.",
  "Python, SQLite, Chart.js",2023,"","#b45309",1),
 ("study-planner","Study Planner","Builds revision schedules around exam dates.",
  "Takes exam dates and topics, then produces a balanced weekly plan that exports to a calendar.",
  "Flask, SQLAlchemy, JavaScript",2022,"","#1d4ed8",1),
 ("clinic-booking","Clinic Booking","Appointment system for a small medical clinic.",
  "Online booking with SMS reminders and a staff calendar. Reduced no-shows by a third in its first quarter.",
  "Django, PostgreSQL, Twilio",2022,"","#7c3aed",0)]
SEED_SKILLS = [("Backend","Python",95),("Backend","Flask / Django",90),("Backend","REST API design",90),
  ("Data","SQL & PostgreSQL",85),("Data","SQLite",90),("Frontend","HTML / CSS",85),
  ("Frontend","JavaScript",75),("Tools","Git & Docker",80)]
SEED_EXP = [("Senior Developer","Northwind Labs","2023 – Present","Lead a team of four building logistics software. Own architecture, code review and releases."),
  ("Software Developer","Bright Apps","2020 – 2023","Built and maintained client web apps in Flask and Django; introduced automated testing."),
  ("Junior Developer","Freelance","2019 – 2020","Delivered websites and small database apps for local businesses.")]

SEED_EDU = [("BS in Computer Science","State University","2015 – 2019","Graduated with honours. Focus on databases and software engineering.")]

TYPES = ("Project", "Lab", "Course output")
NEW_COLS = {"purpose": "TEXT DEFAULT ''", "contribution": "TEXT DEFAULT ''", "role": "TEXT DEFAULT ''",
            "kind": "TEXT DEFAULT 'Project'", "team": "TEXT DEFAULT 'Individual'",
            "repo_url": "TEXT DEFAULT ''", "docs_url": "TEXT DEFAULT ''", "docs_file": "TEXT DEFAULT ''"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
 summary TEXT NOT NULL, description TEXT NOT NULL, stack TEXT NOT NULL, year INTEGER NOT NULL,
 url TEXT DEFAULT '', color TEXT DEFAULT '#0f766e', featured INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS skills(id INTEGER PRIMARY KEY, category TEXT, name TEXT, level INTEGER);
CREATE TABLE IF NOT EXISTS experience(id INTEGER PRIMARY KEY, role TEXT, company TEXT, period TEXT, summary TEXT);
CREATE TABLE IF NOT EXISTS education(id INTEGER PRIMARY KEY, degree TEXT, school TEXT, period TEXT, summary TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, name TEXT, email TEXT, body TEXT,
 created TEXT DEFAULT CURRENT_TIMESTAMP, is_read INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS project_images(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL, filename TEXT NOT NULL, caption TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS certificates(id INTEGER PRIMARY KEY, title TEXT NOT NULL, issuer TEXT DEFAULT '', issued TEXT DEFAULT '',
 credential_url TEXT DEFAULT '', filename TEXT NOT NULL, kind TEXT DEFAULT 'image');
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);"""

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH); g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def _close(_):
    c = g.pop("db", None)
    if c: c.close()

def init_db():
    c = sqlite3.connect(DB_PATH); c.executescript(SCHEMA)
    have = {r[1] for r in c.execute("PRAGMA table_info(projects)")}  # upgrade older DBs
    for col, ddl in NEW_COLS.items():
        if col not in have: c.execute(f"ALTER TABLE projects ADD COLUMN {col} {ddl}")
    try: c.execute("ALTER TABLE messages ADD COLUMN is_read INTEGER DEFAULT 0")  # upgrade older DBs
    except sqlite3.OperationalError: pass
    try: c.execute("ALTER TABLE certificates ADD COLUMN description TEXT DEFAULT ''")  # upgrade older DBs
    except sqlite3.OperationalError: pass
    if not c.execute("SELECT 1 FROM projects").fetchone():
        c.executemany("INSERT INTO projects(slug,title,summary,description,stack,year,url,color,featured) VALUES(?,?,?,?,?,?,?,?,?)", SEED_PROJECTS)
        c.executemany("INSERT INTO skills(category,name,level) VALUES(?,?,?)", SEED_SKILLS)
        c.executemany("INSERT INTO experience(role,company,period,summary) VALUES(?,?,?,?)", SEED_EXP)
        c.executemany("INSERT INTO education(degree,school,period,summary) VALUES(?,?,?,?)", SEED_EDU)
    has = c.execute("SELECT 1 FROM settings WHERE key='admin_hash'").fetchone()
    pw = os.environ.get("ADMIN_PASSWORD")
    if pw or not has:
        generated = not pw
        pw = pw or secrets.token_urlsafe(9)
        c.execute("INSERT OR REPLACE INTO settings VALUES('admin_hash',?)", (generate_password_hash(pw),))
        if generated:
            print(f"\n  ADMIN PASSWORD (shown once): {pw}\n  Sign in at /admin, then change it under Settings.\n")
    c.commit(); c.close()

def setting(k):
    r = db().execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone()
    return r["value"] if r else None

def get_profile():
    if "profile" not in g:
        d = dict(DEFAULT_PROFILE)
        d.update({r["key"]: r["value"] for r in db().execute("SELECT * FROM settings") if r["key"] in PROFILE_FIELDS})
        d["about_text"] = d["about"]
        d["about"] = [x.strip() for x in d["about_text"].split("\n\n") if x.strip()]
        ph = setting("photo")
        d["photo"] = url_for("static", filename="uploads/" + ph, v=int(os.path.getmtime(os.path.join(UPLOADS, ph)))) \
            if ph and os.path.exists(os.path.join(UPLOADS, ph)) else ""
        g.profile = d
    return g.profile

def safe_url(u):
    u = (u or "").strip()
    return u if re.fullmatch(r"https?://[^\s]+", u) else ""

app.jinja_env.filters["initials"] = lambda s: "".join(w[0] for w in (s or "").split()[:2]).upper() or "?"
app.jinja_env.filters["tags"] = lambda s: [t.strip() for t in s.split(",") if t.strip()]

@app.context_processor
def _ctx():
    d = dict(p=get_profile(), year_now=datetime.now().year, today=datetime.now().strftime("%A, %d %B %Y"), csrf=session.get("csrf", ""))
    if session.get("admin") and request.path.startswith("/admin"):
        d["unread"] = db().execute("SELECT COUNT(*) FROM messages WHERE is_read=0").fetchone()[0]
    return d

@app.after_request
def _headers(r):
    if request.path.startswith("/admin"):
        r.headers.update({"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "X-Frame-Options": "DENY"})
    return r

# ---------------- public site ----------------
@app.route("/")
def index():
    return render_template("index.html",
        featured=db().execute("SELECT * FROM projects WHERE featured=1 ORDER BY year DESC, id DESC").fetchall(),
        skills=db().execute("SELECT * FROM skills ORDER BY id").fetchall())

@app.route("/about")
def about():
    return render_template("about.html",
        edu=db().execute("SELECT * FROM education ORDER BY id").fetchall())

@app.route("/experiences")
def experiences():
    return render_template("experiences.html",
        certs=db().execute("SELECT * FROM certificates ORDER BY id DESC").fetchall())

@app.route("/skills")
def skills():
    return render_template("skills.html", skills=db().execute("SELECT * FROM skills ORDER BY id").fetchall())

@app.route("/projects")
def projects():
    rows = db().execute("SELECT * FROM projects ORDER BY year DESC, id DESC").fetchall()
    alltags = sorted({t.strip() for r in rows for t in r["stack"].split(",") if t.strip()})
    tag = request.args.get("tag", "")
    if tag: rows = [r for r in rows if tag in [t.strip() for t in r["stack"].split(",")]]
    return render_template("projects.html", rows=rows, tags=alltags, tag=tag)

@app.route("/projects/<slug>")
def project(slug):
    r = db().execute("SELECT * FROM projects WHERE slug=?", (slug,)).fetchone()
    if r is None: abort(404)
    more = db().execute("SELECT * FROM projects WHERE slug!=? ORDER BY year DESC LIMIT 2", (slug,)).fetchall()
    imgs = db().execute("SELECT * FROM project_images WHERE project_id=? ORDER BY id", (r["id"],)).fetchall()
    return render_template("project.html", pr=r, more=more, imgs=imgs)

@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        n, e, b = (request.form.get(k, "").strip() for k in ("name", "email", "body"))
        if request.form.get("hp_trap"): return redirect(url_for("contact"))  # spam trap (hidden field)
        if not (n and b and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e)):
            flash("Enter your name, a valid email address and a message.", "error")
        else:
            db().execute("INSERT INTO messages(name,email,body) VALUES(?,?,?)", (n[:100], e[:200], b[:3000]))
            db().commit(); flash("Message sent. I'll reply within two working days.", "ok")
            return redirect(url_for("contact"))
    return render_template("contact.html")

# ---------------- owner dashboard ----------------
FAILS = {}  

def admin_only(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("admin"): return redirect(url_for("login"))
        if request.method == "POST" and not secrets.compare_digest(request.form.get("csrf", ""), session.get("csrf", "x")): abort(400)
        return f(*a, **k)
    return w

@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if session.get("admin"): return redirect(url_for("admin"))
    ip = request.remote_addr
    if request.method == "POST":
        n, until = FAILS.get(ip, (0, 0))
        if until > time.time():
            flash("Too many attempts. Try again in 5 minutes.", "error")
        elif check_password_hash(setting("admin_hash"), request.form.get("password", "")):
            FAILS.pop(ip, None); session.clear()
            session.update(admin=True, csrf=secrets.token_hex(16)); session.permanent = True
            return redirect(url_for("admin"))
        else:
            n += 1; FAILS[ip] = (0, time.time() + 300) if n >= 5 else (n, 0)
            flash("Incorrect password.", "error")
    return render_template("admin/login.html")

@app.post("/admin/logout")
@admin_only
def logout():
    session.clear(); return redirect(url_for("login"))

@app.route("/admin")
@admin_only
def admin():
    q = lambda s: db().execute(s).fetchone()[0]
    return render_template("admin/dashboard.html",
        stats=dict(projects=q("SELECT COUNT(*) FROM projects"), featured=q("SELECT COUNT(*) FROM projects WHERE featured=1"),
                   messages=q("SELECT COUNT(*) FROM messages"), skills=q("SELECT COUNT(*) FROM skills"), certs=q("SELECT COUNT(*) FROM certificates")),
        recent=db().execute("SELECT * FROM messages ORDER BY created DESC, id DESC LIMIT 5").fetchall())

@app.route("/admin/messages")
@admin_only
def messages():
    only = request.args.get("filter") == "unread"
    rows = db().execute("SELECT * FROM messages " + ("WHERE is_read=0 " if only else "") + "ORDER BY created DESC, id DESC").fetchall()
    return render_template("admin/messages.html", rows=rows, only=only)

@app.post("/admin/messages/<int:mid>/<action>")
@admin_only
def message_action(mid, action):
    if action == "delete": db().execute("DELETE FROM messages WHERE id=?", (mid,)); flash("Message deleted.", "ok")
    elif action in ("read", "unread"): db().execute("UPDATE messages SET is_read=? WHERE id=?", (action == "read", mid))
    else: abort(404)
    db().commit(); return redirect(request.referrer or url_for("messages"))

@app.route("/admin/projects")
@admin_only
def admin_projects():
    return render_template("admin/projects.html", rows=db().execute("SELECT * FROM projects ORDER BY year DESC, id DESC").fetchall())

def _store(prefix, data, ext):
    name = f"{prefix}-{secrets.token_hex(6)}.{ext}"
    with open(os.path.join(UPLOADS, name), "wb") as out: out.write(data)
    return name

def _rm_upload(name):
    if name:
        try: os.remove(os.path.join(UPLOADS, os.path.basename(name)))
        except OSError: pass

def _save_project(pid=None):
    """Only the title is required. Returns True when saved."""
    f = request.form; get = lambda k, n=2000: f.get(k, "").strip()[:n]
    errs, title, color = [], get("title", 120), f.get("color") or "#0f766e"
    try: year = int(f.get("year") or 0)
    except ValueError: year = -1
    links = {}
    for k in ("url", "repo_url", "docs_url"):
        raw = get(k, 500); links[k] = safe_url(raw)
        if raw and not links[k]: errs.append("Links must start with http:// or https://")
    if not title: errs.append("A title is required.")
    if not (year == 0 or 1990 <= year <= 2100): errs.append("Enter a valid year, or leave it blank.")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color): errs.append("Invalid card colour.")
    new_imgs = []
    for fl in request.files.getlist("images"):
        if not fl or not fl.filename: continue
        data = fl.read(); ext = _image_ext(data)
        if not ext or len(data) > 5 * 1024 * 1024: errs.append("Screenshots must be JPG, PNG or WebP images under 5 MB."); break
        new_imgs.append((data, ext))
    pdf = request.files.get("docs_file"); pdf_data = pdf.read() if pdf and pdf.filename else b""
    if pdf_data and (pdf_data[:5] != b"%PDF-" or len(pdf_data) > 10 * 1024 * 1024): errs.append("Documentation file must be a PDF under 10 MB.")
    rm = [int(x) for x in f.getlist("rm_img") if x.isdigit()]
    have = db().execute("SELECT COUNT(*) FROM project_images WHERE project_id=?", (pid or 0,)).fetchone()[0]
    if have - len(rm) + len(new_imgs) > 12: errs.append("A project can have up to 12 screenshots.")
    if errs: flash(errs[0], "error"); return False
    purpose, desc = get("purpose"), get("description", 5000)
    fields = dict(title=title, summary=(purpose or desc)[:160], description=desc, stack=get("stack", 300), year=year,
        url=links["url"], repo_url=links["repo_url"], docs_url=links["docs_url"], color=color, featured=1 if f.get("featured") else 0,
        purpose=purpose, contribution=get("contribution", 3000), role=get("role", 200),
        kind=f.get("kind") if f.get("kind") in TYPES else "Project", team="Team" if f.get("team") == "Team" else "Individual")
    if pid:
        db().execute("UPDATE projects SET " + ",".join(k + "=?" for k in fields) + " WHERE id=?", [*fields.values(), pid])
    else:
        base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "project"; slug, i = base, 2
        while db().execute("SELECT 1 FROM projects WHERE slug=?", (slug,)).fetchone(): slug = f"{base}-{i}"; i += 1
        cur = db().execute("INSERT INTO projects(" + ",".join(fields) + ",slug) VALUES(" + ",".join("?" * (len(fields) + 1)) + ")", [*fields.values(), slug])
        pid = cur.lastrowid
    for rid in rm:
        row = db().execute("SELECT filename FROM project_images WHERE id=? AND project_id=?", (rid, pid)).fetchone()
        if row: _rm_upload(row["filename"]); db().execute("DELETE FROM project_images WHERE id=?", (rid,))
    for data, ext in new_imgs:
        db().execute("INSERT INTO project_images(project_id,filename,caption) VALUES(?,?,?)", (pid, _store("proj", data, ext), get("caption", 150)))
    old = db().execute("SELECT docs_file FROM projects WHERE id=?", (pid,)).fetchone()["docs_file"]
    if pdf_data or f.get("rm_docs"):
        _rm_upload(old); db().execute("UPDATE projects SET docs_file=? WHERE id=?", (_store("doc", pdf_data, "pdf") if pdf_data else "", pid))
    db().commit(); return True

@app.route("/admin/projects/new", methods=["GET", "POST"])
@admin_only
def project_new():
    if request.method == "POST" and _save_project():
        flash("Project added. It is now live on your site.", "ok"); return redirect(url_for("admin_projects"))
    return render_template("admin/project_form.html", pr=request.form or None, action=url_for("project_new"), heading="Add project", types=TYPES, imgs=[])

@app.route("/admin/projects/<int:pid>/edit", methods=["GET", "POST"])
@admin_only
def project_edit(pid):
    row = db().execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone() or abort(404)
    if request.method == "POST" and _save_project(pid):
        flash("Changes saved.", "ok"); return redirect(url_for("admin_projects"))
    imgs = db().execute("SELECT * FROM project_images WHERE project_id=? ORDER BY id", (pid,)).fetchall()
    return render_template("admin/project_form.html", pr=request.form or row, action=url_for("project_edit", pid=pid),
                           heading="Edit project", editing=row, types=TYPES, imgs=imgs)

@app.post("/admin/projects/<int:pid>/feature")
@admin_only
def project_feature(pid):
    db().execute("UPDATE projects SET featured=1-featured WHERE id=?", (pid,)); db().commit()
    return redirect(url_for("admin_projects"))

@app.post("/admin/projects/<int:pid>/delete")
@admin_only
def project_delete(pid):
    row = db().execute("SELECT docs_file FROM projects WHERE id=?", (pid,)).fetchone()
    for im in db().execute("SELECT filename FROM project_images WHERE project_id=?", (pid,)).fetchall(): _rm_upload(im["filename"])
    if row: _rm_upload(row["docs_file"])
    db().execute("DELETE FROM project_images WHERE project_id=?", (pid,)); db().execute("DELETE FROM projects WHERE id=?", (pid,)); db().commit()
    flash("Project deleted.", "ok"); return redirect(url_for("admin_projects"))

KINDS = {"skills": ("category", "name", "level"), "experience": ("role", "company", "period", "summary"),
         "education": ("degree", "school", "period", "summary")}
BACK = {"skills": "admin_skills", "experience": "content", "education": "admin_about"}

@app.route("/admin/content")
@admin_only
def content():
    return render_template("admin/content.html",
        certs=db().execute("SELECT * FROM certificates ORDER BY id DESC").fetchall())

@app.route("/admin/about")
@admin_only
def admin_about():
    return render_template("admin/about.html",
        edu=db().execute("SELECT * FROM education ORDER BY id").fetchall())

@app.post("/admin/about")
@admin_only
def about_save():
    for k in ("about", "dedication"):
        db().execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, request.form.get(k, "").strip()[:3000]))
    db().commit(); flash("About page saved.", "ok")
    return redirect(url_for("admin_about"))

@app.route("/admin/skills")
@admin_only
def admin_skills():
    return render_template("admin/skills.html", skills=db().execute("SELECT * FROM skills ORDER BY category, id").fetchall())

@app.post("/admin/content/<kind>/add")
@admin_only
def content_add(kind):
    cols = KINDS.get(kind) or abort(404)
    vals = [request.form.get(c, "").strip()[:500] for c in cols]
    if kind == "skills":
        vals[2] = max(0, min(100, int(vals[2] or 0))) if vals[2].isdigit() else 50
    if not vals[0] or not vals[1]: flash("Fill in the required fields.", "error")
    else:
        db().execute(f"INSERT INTO {kind}({','.join(cols)}) VALUES({','.join('?'*len(cols))})", vals); db().commit(); flash("Added.", "ok")
    return redirect(url_for(BACK[kind]))

@app.post("/admin/content/<kind>/<int:rid>/delete")
@admin_only
def content_delete(kind, rid):
    KINDS.get(kind) or abort(404)
    db().execute(f"DELETE FROM {kind} WHERE id=?", (rid,)); db().commit(); flash("Removed.", "ok")
    return redirect(url_for(BACK[kind]))

@app.post("/admin/certificates/add")
@admin_only
def certificate_add():
    get = lambda k, n=200: request.form.get(k, "").strip()[:n]
    title = get("title")
    fl = request.files.get("file"); data = fl.read() if fl and fl.filename else b""
    ext = _image_ext(data) or ("pdf" if data[:5] == b"%PDF-" else None)
    if not title: flash("Give the certificate a title.", "error")
    elif not data: flash("Choose the certificate file to upload.", "error")
    elif not ext or len(data) > 8 * 1024 * 1024: flash("Certificate must be a JPG, PNG, WebP or PDF file under 8 MB.", "error")
    else:
        db().execute("INSERT INTO certificates(title,description,issued,filename,kind) VALUES(?,?,?,?,?)",
            (title, get("description", 1000), get("issued", 60), _store("cert", data, ext), "pdf" if ext == "pdf" else "image"))
        db().commit(); flash("Certificate added. Visitors can now view it on your Experiences page.", "ok")
    return redirect(url_for("content") + "#certificates")

@app.post("/admin/certificates/<int:cid>/delete")
@admin_only
def certificate_delete(cid):
    row = db().execute("SELECT filename FROM certificates WHERE id=?", (cid,)).fetchone()
    if row: _rm_upload(row["filename"])
    db().execute("DELETE FROM certificates WHERE id=?", (cid,)); db().commit(); flash("Certificate removed.", "ok")
    return redirect(url_for("content") + "#certificates")

@app.route("/admin/settings", methods=["GET", "POST"])
@admin_only
def settings():
    if request.method == "POST":
        for k in PROFILE_FIELDS:
            if k not in request.form: continue  # fields saved on other pages (about, dedication)
            v = request.form.get(k, "").strip()[:3000]
            if k in ("github", "linkedin"): v = safe_url(v)
            db().execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, v))
        db().commit(); flash("Profile saved.", "ok"); return redirect(url_for("settings"))
    return render_template("admin/settings.html")

def _image_ext(data):
    if data[:3] == b"\xff\xd8\xff": return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n": return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP": return "webp"
    return None

def _remove_photo():
    old = setting("photo")
    if old:
        try: os.remove(os.path.join(UPLOADS, os.path.basename(old)))
        except OSError: pass
        db().execute("DELETE FROM settings WHERE key='photo'")

@app.post("/admin/photo")
@admin_only
def photo():
    if request.form.get("remove"):
        _remove_photo(); db().commit(); flash("Photo removed.", "ok")
        return redirect(url_for("settings"))
    f = request.files.get("photo"); data = f.read() if f else b""
    ext = _image_ext(data)
    if not data: flash("Choose a photo to upload.", "error")
    elif not ext: flash("Photo must be a JPG, PNG or WebP image.", "error")
    else:
        _remove_photo(); name = f"profile-{secrets.token_hex(4)}.{ext}"
        with open(os.path.join(UPLOADS, name), "wb") as out: out.write(data)
        db().execute("INSERT OR REPLACE INTO settings VALUES('photo',?)", (name,)); db().commit()
        flash("Photo saved. It now appears on your About page.", "ok")
    return redirect(url_for("settings"))

@app.errorhandler(413)
def too_big(_):
    flash("Upload too large. Each screenshot must be under 5 MB and the whole form under 30 MB.", "error"); return redirect(request.referrer or url_for("admin"))

@app.post("/admin/password")
@admin_only
def change_password():
    cur, new, conf = (request.form.get(k, "") for k in ("current", "new", "confirm"))
    if not check_password_hash(setting("admin_hash"), cur): flash("Current password is wrong.", "error")
    elif len(new) < 10 or new != conf: flash("New password must be 10+ characters and match the confirmation.", "error")
    else:
        db().execute("INSERT OR REPLACE INTO settings VALUES('admin_hash',?)", (generate_password_hash(new),)); db().commit()
        flash("Password changed.", "ok")
    return redirect(url_for("settings"))

@app.errorhandler(404)
def nf(_): return render_template("404.html"), 404

init_db()
if __name__ == "__main__":
    app.run(debug=True)
