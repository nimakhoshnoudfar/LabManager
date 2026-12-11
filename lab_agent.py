import re


HELP_TEXT = (
    "می‌توانم آمار مراجعان و نمونه‌ها را بگویم، نمونه‌های در انتظار را پیدا کنم، "
    "نتایج خارج از محدودهٔ مرجع را خلاصه کنم یا دربارهٔ یک کد نمونه/مراجع پاسخ بدهم. "
    "مثال: «چند نمونه در حال انجام است؟» یا «وضعیت نمونه S-1001 چیست؟»"
)


def _normalize(text):
    return text.replace("ي", "ی").replace("ك", "ک").strip().lower()


def _format_sample(row):
    return (
        f"نمونهٔ {row['sample_code']} برای {row['full_name']}، "
        f"از نوع {row['sample_type']}، در وضعیت «{row['status']}» است "
        f"(تاریخ ثبت: {row['collected_at']})."
    )


def answer_question(db, question):
    """Answer a Persian lab-workflow question using read-only database queries."""
    question = question.strip()
    normalized = _normalize(question)
    if not normalized:
        return "لطفاً پرسشت را بنویس."

    if any(word in normalized for word in ("راهنما", "چه کار", "چه کاری", "قابلیت")):
        return HELP_TEXT

    codes = re.findall(r"[a-z0-9][a-z0-9._-]{1,}", question, re.IGNORECASE)
    for code in codes:
        sample = db.execute(
            """SELECT s.sample_code, s.sample_type, s.collected_at, s.status,
                      p.full_name
               FROM samples s JOIN patients p ON p.id = s.patient_id
               WHERE lower(s.sample_code) = lower(?)""",
            (code,),
        ).fetchone()
        if sample:
            results = db.execute(
                """SELECT test_name, value, unit, reference_min, reference_max
                   FROM results WHERE sample_id = (
                       SELECT id FROM samples WHERE sample_code = ?
                   ) ORDER BY id DESC""",
                (sample["sample_code"],),
            ).fetchall()
            response = _format_sample(sample)
            if results:
                details = []
                for result in results:
                    low, high = result["reference_min"], result["reference_max"]
                    if low is not None and result["value"] < low:
                        status = "پایین‌تر از محدوده"
                    elif high is not None and result["value"] > high:
                        status = "بالاتر از محدوده"
                    elif low is None and high is None:
                        status = "بدون محدودهٔ مرجع ثبت‌شده"
                    else:
                        status = "در محدودهٔ مرجع ثبت‌شده"
                    details.append(
                        f"{result['test_name']}: {result['value']} {result['unit']} "
                        f"({status})"
                    )
                response += " نتایج ثبت‌شده: " + "؛ ".join(details) + "."
            return response

        patient = db.execute(
            "SELECT patient_code, full_name FROM patients "
            "WHERE lower(patient_code) = lower(?)",
            (code,),
        ).fetchone()
        if patient:
            samples = db.execute(
                """SELECT sample_code, sample_type, collected_at, status
                   FROM samples WHERE patient_id = (
                       SELECT id FROM patients WHERE patient_code = ?
                   ) ORDER BY id DESC LIMIT 5""",
                (patient["patient_code"],),
            ).fetchall()
            if not samples:
                return f"برای مراجع {patient['patient_code']} نمونه‌ای ثبت نشده است."
            descriptions = [
                f"{item['sample_code']} ({item['sample_type']}، {item['status']})"
                for item in samples
            ]
            return (
                f"برای مراجع {patient['patient_code']}، {len(samples)} نمونهٔ اخیر "
                f"نمایش داده می‌شود: " + "؛ ".join(descriptions) + "."
            )

    if any(word in normalized for word in ("غیرطبیعی", "خارج از محدوده", "نامتعارف")):
        rows = db.execute(
            """SELECT r.test_name, r.value, r.unit, r.reference_min,
                      r.reference_max, s.sample_code
               FROM results r JOIN samples s ON s.id = r.sample_id
               WHERE (r.reference_min IS NOT NULL AND r.value < r.reference_min)
                  OR (r.reference_max IS NOT NULL AND r.value > r.reference_max)
               ORDER BY r.id DESC LIMIT 5"""
        ).fetchall()
        count = db.execute(
            """SELECT COUNT(*) FROM results
               WHERE (reference_min IS NOT NULL AND value < reference_min)
                  OR (reference_max IS NOT NULL AND value > reference_max)"""
        ).fetchone()[0]
        if not count:
            return "در داده‌های ثبت‌شده نتیجه‌ای خارج از محدودهٔ مرجع پیدا نشد."
        details = [
            f"{row['sample_code']} — {row['test_name']}: {row['value']} "
            f"{row['unit']}".strip()
            for row in rows
        ]
        return (
            f"{count} نتیجه خارج از محدودهٔ مرجع ثبت شده است. "
            "موارد اخیر: " + "؛ ".join(details)
            + ". این فقط مقایسه با محدودهٔ ثبت‌شده است و تشخیص پزشکی نیست."
        )

    waiting_question = any(
        word in normalized for word in ("در انتظار", "در حال انجام", "معوق", "صف")
    )
    if waiting_question and any(
        word in normalized for word in ("تعداد", "چند", "آمار")
    ):
        count = db.execute(
            "SELECT COUNT(*) FROM samples "
            "WHERE status IN ('دریافت‌شده', 'در حال انجام')"
        ).fetchone()[0]
        return f"{count} نمونه با وضعیت «دریافت‌شده» یا «در حال انجام» وجود دارد."

    if any(word in normalized for word in ("آمار", "تعداد", "چند", "وضعیت کلی")):
        patients = db.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
        samples = db.execute("SELECT COUNT(*) FROM samples").fetchone()[0]
        results = db.execute("SELECT COUNT(*) FROM results").fetchone()[0]
        statuses = db.execute(
            "SELECT status, COUNT(*) AS count FROM samples GROUP BY status "
            "ORDER BY count DESC, status"
        ).fetchall()
        status_text = "، ".join(
            f"{row['status']}: {row['count']}" for row in statuses
        ) or "نمونه‌ای ثبت نشده"
        return (
            f"آمار فعلی: {patients} مراجع، {samples} نمونه و {results} نتیجه. "
            f"وضعیت نمونه‌ها: {status_text}."
        )

    if waiting_question:
        rows = db.execute(
            """SELECT s.sample_code, s.sample_type, s.collected_at, s.status,
                      p.full_name
               FROM samples s JOIN patients p ON p.id = s.patient_id
               WHERE s.status IN ('دریافت‌شده', 'در حال انجام')
               ORDER BY s.id DESC LIMIT 10"""
        ).fetchall()
        if not rows:
            return "نمونه‌ای با وضعیت «دریافت‌شده» یا «در حال انجام» پیدا نشد."
        return (
            f"{len(rows)} نمونهٔ اخیر در انتظار تکمیل هستند: "
            + " ".join(_format_sample(row) for row in rows)
        )

    return (
        "برای پاسخ دقیق‌تر، کد نمونه یا مراجع را بنویس یا یکی از این موارد را بپرس: "
        "آمار کلی، نمونه‌های در انتظار، یا نتایج خارج از محدوده. " + HELP_TEXT
    )
