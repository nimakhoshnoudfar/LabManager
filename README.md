# LabManager

> **Project status:** Initial educational prototype; actively being refined.

[![Tests](https://github.com/nimakhoshnoudfar/LabManager/actions/workflows/tests.yml/badge.svg)](https://github.com/nimakhoshnoudfar/LabManager/actions/workflows/tests.yml)

**English | [فارسی](#فارسی) | [راهنمای فارسی کامل](README_FA.md)**

## English

LabManager is a small educational laboratory-management demo with a Persian right-to-left interface, built with Python, Flask, and SQLite.

### Preview

![LabManager Persian RTL dashboard](https://github.com/user-attachments/assets/5b3906cc-8c47-41a6-a1d1-cdc3419b7d65)

### Features

- Dashboard with counts and recent results
- Patient and sample registration
- Lab result entry with reference-range status
- Persian AI assistant powered by a local Ollama model, with read-only lab data tools
- SQLite storage created automatically on first run
- Fictional starter records for exploring the app

### Quick start on Windows

1. Install Python 3 and extract the ZIP.
2. Double-click <code>run.bat</code>. On first launch, it creates a virtual environment and installs Flask, so an internet connection is needed.
3. Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

Keep the command window open while using the app. Press <code>Ctrl+C</code> there to stop it.

To start it from PowerShell instead:

~~~powershell
py -3 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe app.py
~~~

On macOS or Linux, use <code>python3 -m venv .venv</code>, then <code>.venv/bin/python -m pip install -r requirements.txt</code> and <code>.venv/bin/python app.py</code>.

### Local AI assistant

The assistant uses Ollama on the same machine by default. Install Ollama, then download the default model:

~~~sh
ollama pull qwen2.5:7b
~~~

Ollama normally starts its local service automatically. If needed, start it with <code>ollama serve</code> in a separate terminal. The assistant uses <code>http://127.0.0.1:11434</code> and the <code>qwen2.5:7b</code> model by default. Override these with <code>LABMANAGER_OLLAMA_URL</code> (loopback only) and <code>LABMANAGER_OLLAMA_MODEL</code>.

An optional OpenRouter provider is also available in the assistant form. It uses <code>nvidia/nemotron-3-ultra-550b-a55b</code>. Set <code>OPENROUTER_API_KEY</code> in the environment where LabManager runs, then select OpenRouter for a request. For example, on macOS/Linux: <code>export OPENROUTER_API_KEY="your-key"</code>; in PowerShell: <code>$env:OPENROUTER_API_KEY="your-key"</code>. Never put the key in source control or paste it into the app. OpenRouter sends the question and any lab data fetched by the agent to an external provider and may incur charges or rate limits; use Ollama for local-only processing. The app sends requests only to the official OpenRouter endpoint.

Both providers can call narrowly scoped, read-only tools for lab statistics, pending samples, out-of-range results, and lookups. The assistant cannot change records and is not for clinical decisions. The app itself remains usable when a model provider is unavailable; assistant requests show an availability error.

### Run tests

After installing the requirements, run the automated checks with:

~~~powershell
.venv/Scripts/python.exe -m unittest discover -s tests -v
~~~

GitHub Actions runs the same test suite on pushes and pull requests.

### Data and configuration

- The SQLite database is stored at <code>instance/labmanager.sqlite3</code>.
- The app listens only on <code>127.0.0.1</code> and is intended for local learning and portfolio demos.
- <code>LABMANAGER_SECRET_KEY</code> is optional. If unset, a random key is generated at startup. Set it in the environment if sessions should remain valid across restarts; never commit its value.

### Note

Language direction follows the language: English content and technical values are left-to-right (LTR), while Persian interface text is right-to-left (RTL). Mixed-language fields use automatic direction where appropriate.

This is a portfolio and learning project. Use the included fictional records; the app is not intended for real patient data or clinical use.

### Roadmap

Planned improvements are tracked in [ROADMAP.md](ROADMAP.md); the Persian version is [ROADMAP_FA.md](ROADMAP_FA.md).

---

## فارسی

> **وضعیت پروژه:** نسخهٔ اولیهٔ آموزشی؛ در حال توسعه.

### معرفی

LabManager نمونه‌ای آموزشی برای ثبت مراجعان، نمونه‌های آزمایشگاهی و نتایج است. برنامه با Python، Flask و SQLite ساخته شده و رابط فارسی آن راست‌به‌چپ است.

![پیشخوان فارسی LabManager](https://github.com/user-attachments/assets/5b3906cc-8c47-41a6-a1d1-cdc3419b7d65)

### امکانات

- داشبورد برای نمایش آمار و آخرین نتایج
- ثبت مراجعان و نمونه‌های آزمایشگاهی
- ثبت نتایج آزمایش و نمایش وضعیت بر اساس محدودهٔ مرجع
- ساخت خودکار پایگاه دادهٔ SQLite در اولین اجرا
- چند دادهٔ کاملاً آزمایشی برای آشنایی با برنامه

### شروع سریع در ویندوز

1. Python 3 را نصب و فایل ZIP را استخراج کنید.
2. روی <code>run.bat</code> دوبار کلیک کنید. در اجرای نخست، برنامه محیط مجازی را می‌سازد و Flask را نصب می‌کند؛ برای این مرحله اینترنت لازم است.
3. نشانی [http://127.0.0.1:5000](http://127.0.0.1:5000) را در مرورگر باز کنید.

هنگام استفاده از برنامه، پنجرهٔ فرمان را باز نگه دارید. برای بستن برنامه، <code>Ctrl+C</code> را در همان پنجره بزنید.

برای اجرای دستی از PowerShell:

~~~powershell
py -3 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe app.py
~~~

در macOS و Linux از <code>python3 -m venv .venv</code>، سپس <code>.venv/bin/python -m pip install -r requirements.txt</code> و <code>.venv/bin/python app.py</code> استفاده کنید.

### اجرای آزمون‌ها

پس از نصب وابستگی‌ها، آزمون‌های خودکار را با این دستور اجرا کنید:

~~~powershell
.venv/Scripts/python.exe -m unittest discover -s tests -v
~~~

GitHub Actions همین آزمون‌ها را پس از هر push و برای pull request اجرا می‌کند.

### داده‌ها و تنظیمات

- پایگاه دادهٔ SQLite در مسیر <code>instance/labmanager.sqlite3</code> ذخیره می‌شود.
- برنامه فقط روی <code>127.0.0.1</code> گوش می‌دهد و برای یادگیری و نمونه‌کار محلی ساخته شده است.
- متغیر محیطی <code>LABMANAGER_SECRET_KEY</code> اختیاری است. اگر تنظیم نشود، برنامه هنگام اجرا یک کلید تصادفی می‌سازد. برای ماندگاری نشست‌ها پس از راه‌اندازی مجدد، آن را در محیط سیستم تنظیم کنید؛ مقدار کلید را در GitHub قرار ندهید.

### نکته

جهت نوشتار بر اساس زبان تنظیم شده است: متن و مقادیر فنی انگلیسی چپ‌به‌راست (LTR) هستند و رابط فارسی راست‌به‌چپ (RTL) نمایش داده می‌شود. جهت فیلدهای ترکیبی در صورت مناسب بودن، خودکار تشخیص داده می‌شود.

این پروژه برای یادگیری و نمونه‌کار است. از داده‌های آزمایشی همراه برنامه استفاده کنید؛ برنامه برای اطلاعات واقعی بیماران یا کاربرد بالینی طراحی نشده است.

برای راهنمای کامل‌تر نصب و اجرا، [README_FA.md](README_FA.md) را ببینید.

