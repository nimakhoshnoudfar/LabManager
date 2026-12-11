from datetime import date
from pathlib import Path
import os
import secrets
import sqlite3

from flask import Flask, flash, g, redirect, render_template, request, url_for

from lab_agent import AgentUnavailable, answer_question, default_provider

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
INSTANCE_DIR.mkdir(exist_ok=True)
DATABASE = INSTANCE_DIR / "labmanager.sqlite3"

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("LABMANAGER_SECRET_KEY") or secrets.token_hex(32)


def get_db():
    if "db" not in g:
        db = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        g.db = db
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.route("/assistant", methods=["GET", "POST"])
def assistant():
    question = ""
    answer = ""
    agent_error = False
    provider = default_provider()
    if request.method == "POST":
        question = request.form.get("question", "").strip()
        provider = request.form.get("provider", provider)
        try:
            answer = answer_question(get_db(), question, provider=provider)
        except AgentUnavailable as error:
            app.logger.warning("Assistant unavailable: %s", error)
            if provider == "openrouter":
                answer = "OpenRouter در دسترس نیست؛ کلید API و اتصال اینترنت را بررسی کن."
            else:
                answer = (
                    "مدل محلی در دسترس نیست. Ollama را اجرا و مدل تنظیم‌شده را "
                    "دانلود کن؛ راه‌اندازی در README توضیح داده شده است."
                )
            agent_error = True
    if provider not in ("ollama", "openrouter"):
        provider = default_provider()
        answer = "ارائه‌دهندهٔ انتخاب‌شده معتبر نیست."
        agent_error = True
    return render_template(
        "assistant.html",
        question=question,
        answer=answer,
        agent_error=agent_error,
        provider=provider,
    )


def initialize_database():
    with app.app_context():
        _initialize_database_schema()


def _initialize_database_schema():
    with get_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_code TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS samples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sample_code TEXT NOT NULL UNIQUE,
                patient_id INTEGER NOT NULL,
                sample_type TEXT NOT NULL,
                collected_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'دریافت‌شده',
                FOREIGN KEY(patient_id) REFERENCES patients(id)
            );
            CREATE TABLE IF NOT EXISTS results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sample_id INTEGER NOT NULL,
                test_name TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT NOT NULL DEFAULT '',
                reference_min REAL,
                reference_max REAL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(sample_id) REFERENCES samples(id)
            );
        """)
        # Fictional starter records make the first launch easier to explore.
        if db.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 0:
            today = date.today().isoformat()
            db.execute(
                "INSERT INTO patients (patient_code, full_name, created_at) VALUES (?, ?, ?)",
                ("DEMO-001", "نمونهٔ آزمایشی یک", today),
            )
            db.execute(
                "INSERT INTO patients (patient_code, full_name, created_at) VALUES (?, ?, ?)",
                ("DEMO-002", "نمونهٔ آزمایشی دو", today),
            )
            patient_id = db.execute(
                "SELECT id FROM patients WHERE patient_code = ?", ("DEMO-001",)
            ).fetchone()[0]
            db.execute(
                "INSERT INTO samples (sample_code, patient_id, sample_type, collected_at, status) VALUES (?, ?, ?, ?, ?)",
                ("S-1001", patient_id, "خون", today, "تکمیل‌شده"),
            )
            sample_id = db.execute(
                "SELECT id FROM samples WHERE sample_code = ?", ("S-1001",)
            ).fetchone()[0]
            db.execute(
                "INSERT INTO results (sample_id, test_name, value, unit, reference_min, reference_max, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (sample_id, "هموگلوبین", 13.8, "g/dL", 12.0, 16.0, today),
            )


def result_status(result):
    value, low, high = result["value"], result["reference_min"], result["reference_max"]
    if low is not None and value < low:
        return "پایین‌تر از محدوده"
    if high is not None and value > high:
        return "بالاتر از محدوده"
    if low is None and high is None:
        return "بدون محدوده مرجع"
    return "طبیعی"


@app.route("/")
def dashboard():
    with get_db() as db:
        patients_count = db.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
        samples_count = db.execute("SELECT COUNT(*) FROM samples").fetchone()[0]
        results_count = db.execute("SELECT COUNT(*) FROM results").fetchone()[0]
        recent = db.execute("""
            SELECT r.*, s.sample_code, p.full_name
            FROM results r JOIN samples s ON s.id = r.sample_id
            JOIN patients p ON p.id = s.patient_id
            ORDER BY r.id DESC LIMIT 5
        """).fetchall()
    return render_template("dashboard.html", patient_count=patients_count,
                           sample_count=samples_count, result_count=results_count,
                           recent_results=recent, result_status=result_status)


@app.route("/patients", methods=["GET", "POST"])
def patients():
    if request.method == "POST":
        code = request.form.get("patient_code", "").strip()
        name = request.form.get("full_name", "").strip()
        if not code or not name:
            flash("کد و نام نمونه را وارد کن.", "error")
        else:
            try:
                with get_db() as db:
                    db.execute("INSERT INTO patients (patient_code, full_name, created_at) VALUES (?, ?, ?)",
                               (code, name, date.today().isoformat()))
                flash("مراجع با موفقیت ثبت شد.", "success")
                return redirect(url_for("patients"))
            except sqlite3.IntegrityError:
                flash("این کد قبلاً ثبت شده است؛ یک کد دیگر وارد کن.", "error")
    query = request.args.get("q", "").strip()
    with get_db() as db:
        if query:
            rows = db.execute("SELECT * FROM patients WHERE patient_code LIKE ? OR full_name LIKE ? ORDER BY id DESC",
                              (f"%{query}%", f"%{query}%")).fetchall()
        else:
            rows = db.execute("SELECT * FROM patients ORDER BY id DESC").fetchall()
    return render_template("patients.html", patients=rows, query=query)


@app.route("/samples", methods=["GET", "POST"])
def samples():
    if request.method == "POST":
        code = request.form.get("sample_code", "").strip()
        patient_id = request.form.get("patient_id", "").strip()
        sample_type = request.form.get("sample_type", "").strip()
        collected = request.form.get("collected_at", "").strip() or date.today().isoformat()
        status = request.form.get("status", "دریافت‌شده").strip()
        if not all([code, patient_id, sample_type]):
            flash("کد نمونه، مراجع و نوع نمونه را تکمیل کن.", "error")
        else:
            try:
                with get_db() as db:
                    db.execute("INSERT INTO samples (sample_code, patient_id, sample_type, collected_at, status) VALUES (?, ?, ?, ?, ?)",
                               (code, int(patient_id), sample_type, collected, status))
                flash("نمونه با موفقیت ثبت شد.", "success")
                return redirect(url_for("samples"))
            except (sqlite3.IntegrityError, ValueError):
                flash("کد نمونه تکراری است یا مراجع انتخاب‌شده معتبر نیست.", "error")
    with get_db() as db:
        people = db.execute("SELECT * FROM patients ORDER BY full_name").fetchall()
        rows = db.execute("""
            SELECT s.*, p.full_name, p.patient_code
            FROM samples s JOIN patients p ON p.id = s.patient_id ORDER BY s.id DESC
        """).fetchall()
    return render_template("samples.html", samples=rows, patients=people)


@app.route("/results", methods=["GET", "POST"])
def results():
    if request.method == "POST":
        sample_id = request.form.get("sample_id", "").strip()
        test_name = request.form.get("test_name", "").strip()
        value_text = request.form.get("value", "").strip()
        unit = request.form.get("unit", "").strip()
        low_text = request.form.get("reference_min", "").strip()
        high_text = request.form.get("reference_max", "").strip()
        try:
            value = float(value_text)
            low = float(low_text) if low_text else None
            high = float(high_text) if high_text else None
            if not sample_id or not test_name:
                raise ValueError("required")
            if low is not None and high is not None and low > high:
                raise ValueError("range")
            with get_db() as db:
                db.execute("INSERT INTO results (sample_id, test_name, value, unit, reference_min, reference_max, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (int(sample_id), test_name, value, unit, low, high, date.today().isoformat()))
                db.execute("UPDATE samples SET status = ? WHERE id = ?", ("تکمیل‌شده", int(sample_id)))
            flash("نتیجه با موفقیت ثبت شد.", "success")
            return redirect(url_for("results"))
        except ValueError as error:
            if str(error) == "range":
                flash("حد پایین محدودهٔ مرجع نباید از حد بالاتر بیشتر باشد.", "error")
            else:
                flash("اطلاعات نتیجه را بررسی کن و مقدار عددی معتبر وارد کن.", "error")
        except sqlite3.IntegrityError:
            flash("نمونهٔ انتخاب‌شده معتبر نیست.", "error")
    with get_db() as db:
        sample_list = db.execute("""
            SELECT s.id, s.sample_code, p.full_name
            FROM samples s JOIN patients p ON p.id = s.patient_id ORDER BY s.id DESC
        """).fetchall()
        rows = db.execute("""
            SELECT r.*, s.sample_code, p.full_name
            FROM results r JOIN samples s ON s.id = r.sample_id
            JOIN patients p ON p.id = s.patient_id ORDER BY r.id DESC
        """).fetchall()
    return render_template("results.html", results=rows, samples=sample_list,
                           result_status=result_status)


@app.route("/health")
def health():
    return {"status": "ok"}


initialize_database()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
