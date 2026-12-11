import ipaddress
import json
import os
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


class AgentUnavailable(RuntimeError):
    """The local language model could not complete a request."""


SYSTEM_PROMPT = """تو دستیار داخلی LabManager هستی. فارسی و روشن پاسخ بده.
برای هر پرسش دربارهٔ داده‌های آزمایشگاه، ابتدا از ابزار مناسب استفاده کن؛
هیچ داده‌ای را حدس نزن. ابزارها فقط‌خواندنی هستند. اگر داده‌ای پیدا نشد،
صریح بگو. از داده‌ها برای تشخیص، توصیهٔ درمانی یا تصمیم بالینی استفاده نکن.
محدودهٔ مرجع ثبت‌شده فقط یک مقایسهٔ عددی است، نه تشخیص پزشکی. اطلاعات را
فقط در حد پاسخ به پرسش مطرح کن و از بازگویی غیرضروری نام یا جزئیات مراجع
خودداری کن. اگر پرسش مبهم است، یک پرسش روشن‌کننده بپرس."""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_lab_overview",
            "description": "گرفتن آمار کلی مراجعان، نمونه‌ها، نتایج و وضعیت نمونه‌ها",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_pending_samples",
            "description": "فهرست نمونه‌های دریافت‌شده یا در حال انجام",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_abnormal_results",
            "description": "نتایجی که از محدودهٔ مرجع ثبت‌شده بیرون هستند",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_sample",
            "description": "اطلاعات نمونه و نتایج ثبت‌شدهٔ آن با کد نمونه",
            "parameters": {
                "type": "object",
                "properties": {"sample_code": {"type": "string"}},
                "required": ["sample_code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_patient",
            "description": "اطلاعات مراجع و نمونه‌های اخیر او با کد مراجع",
            "parameters": {
                "type": "object",
                "properties": {"patient_code": {"type": "string"}},
                "required": ["patient_code"],
            },
        },
    },
]


def _local_chat_url():
    base_url = os.environ.get(
        "LABMANAGER_OLLAMA_URL", "http://127.0.0.1:11434"
    ).rstrip("/")
    parsed = urlparse(base_url)
    if parsed.scheme != "http" or not parsed.hostname:
        raise AgentUnavailable("نشانی Ollama باید یک نشانی محلی HTTP باشد.")
    try:
        is_loopback = ipaddress.ip_address(parsed.hostname).is_loopback
    except ValueError:
        is_loopback = parsed.hostname.lower() == "localhost"
    if not is_loopback or parsed.username or parsed.password:
        raise AgentUnavailable("برای حفظ حریم خصوصی، فقط Ollama روی همین دستگاه مجاز است.")
    return base_url + "/api/chat"


def _rows(db, query, parameters=()):
    return [dict(row) for row in db.execute(query, parameters).fetchall()]


def _execute_tool(db, name, arguments):
    if not isinstance(arguments, dict):
        raise ValueError("ورودی ابزار معتبر نیست.")

    if name == "get_lab_overview":
        return {
            "patients": db.execute("SELECT COUNT(*) FROM patients").fetchone()[0],
            "samples": db.execute("SELECT COUNT(*) FROM samples").fetchone()[0],
            "results": db.execute("SELECT COUNT(*) FROM results").fetchone()[0],
            "samples_by_status": _rows(
                db,
                "SELECT status, COUNT(*) AS count FROM samples "
                "GROUP BY status ORDER BY status",
            ),
        }

    if name == "list_pending_samples":
        return _rows(
            db,
            """SELECT s.sample_code, s.sample_type, s.collected_at, s.status,
                      p.patient_code
               FROM samples s JOIN patients p ON p.id = s.patient_id
               WHERE s.status IN ('دریافت‌شده', 'در حال انجام')
               ORDER BY s.id DESC LIMIT 20""",
        )

    if name == "get_abnormal_results":
        return _rows(
            db,
            """SELECT s.sample_code, r.test_name, r.value, r.unit,
                      r.reference_min, r.reference_max
               FROM results r JOIN samples s ON s.id = r.sample_id
               WHERE (r.reference_min IS NOT NULL AND r.value < r.reference_min)
                  OR (r.reference_max IS NOT NULL AND r.value > r.reference_max)
               ORDER BY r.id DESC LIMIT 20""",
        )

    if name == "lookup_sample":
        code = arguments.get("sample_code")
        if not isinstance(code, str) or not code.strip() or len(code) > 50:
            raise ValueError("کد نمونه معتبر نیست.")
        sample = db.execute(
            """SELECT s.sample_code, s.sample_type, s.collected_at, s.status,
                      p.patient_code
               FROM samples s JOIN patients p ON p.id = s.patient_id
               WHERE lower(s.sample_code) = lower(?)""",
            (code.strip(),),
        ).fetchone()
        if sample is None:
            return {"found": False}
        results = _rows(
            db,
            """SELECT test_name, value, unit, reference_min, reference_max
               FROM results WHERE sample_id = (
                   SELECT id FROM samples WHERE sample_code = ?
               ) ORDER BY id DESC LIMIT 20""",
            (sample["sample_code"],),
        )
        return {"found": True, "sample": dict(sample), "results": results}

    if name == "lookup_patient":
        code = arguments.get("patient_code")
        if not isinstance(code, str) or not code.strip() or len(code) > 50:
            raise ValueError("کد مراجع معتبر نیست.")
        patient = db.execute(
            """SELECT id, patient_code, full_name, created_at FROM patients
               WHERE lower(patient_code) = lower(?)""",
            (code.strip(),),
        ).fetchone()
        if patient is None:
            return {"found": False}
        samples = _rows(
            db,
            """SELECT sample_code, sample_type, collected_at, status
               FROM samples WHERE patient_id = ? ORDER BY id DESC LIMIT 10""",
            (patient["id"],),
        )
        return {"found": True, "patient": dict(patient), "samples": samples}

    raise ValueError("ابزار درخواستی مجاز نیست.")


def answer_question(db, question):
    """Run a local Ollama model with bounded, read-only lab data tools."""
    question = question.strip()
    if not question:
        return "لطفاً پرسشت را بنویس."
    if len(question) > 500:
        return "پرسش باید حداکثر ۵۰۰ نویسه باشد."

    model = os.environ.get("LABMANAGER_OLLAMA_MODEL", "qwen2.5:7b").strip()
    if not model or model.endswith((":cloud", "-cloud")):
        raise AgentUnavailable("یک مدل محلی Ollama معتبر تنظیم نشده است.")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    for _ in range(5):
        payload = json.dumps(
            {
                "model": model,
                "messages": messages,
                "tools": TOOLS,
                "stream": False,
                "options": {"temperature": 0.2, "num_predict": 500},
            }
        ).encode("utf-8")
        request = Request(
            _local_chat_url(),
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=120) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as error:
            raise AgentUnavailable(
                "به مدل محلی Ollama وصل نشدم. مطمئن شو Ollama اجراست و مدل "
                f"«{model}» دانلود شده است. جزئیات: {error}"
            ) from error

        if not isinstance(result, dict) or not isinstance(result.get("message"), dict):
            raise AgentUnavailable("پاسخ مدل محلی معتبر نبود.")
        message = result["message"]
        messages.append(message)
        tool_calls = message.get("tool_calls") or []
        if not isinstance(tool_calls, list):
            raise AgentUnavailable("فراخوانی ابزار در پاسخ مدل معتبر نبود.")
        if not tool_calls:
            content = message.get("content")
            if not isinstance(content, str):
                raise AgentUnavailable("مدل محلی پاسخ متنی برنگرداند.")
            content = content.strip()
            if not content:
                raise AgentUnavailable("مدل محلی پاسخ متنی برنگرداند.")
            return content[:5000]

        for call in tool_calls:
            function = call.get("function", {}) if isinstance(call, dict) else {}
            if not isinstance(function, dict):
                function = {}
            name = function.get("name")
            try:
                if not isinstance(name, str):
                    raise ValueError("نام ابزار معتبر نیست.")
                tool_result = _execute_tool(db, name, function.get("arguments", {}))
            except (AttributeError, TypeError, ValueError) as error:
                tool_result = {"error": str(error)}
            messages.append(
                {
                    "role": "tool",
                    "tool_name": name if isinstance(name, str) else "",
                    "content": json.dumps(tool_result, ensure_ascii=False),
                }
            )

    raise AgentUnavailable("ایجنت پس از چند مرحله به پاسخ نهایی نرسید.")
