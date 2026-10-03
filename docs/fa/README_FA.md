# CANForge — فارسی

> **CANForge — آزمایشگاه شبیه‌سازی، تحلیل و تشخیص شبکه CAN خودرو**
> کپی‌رایت © ۲۰۲۶ پارسا فتحی — مجوز Apache-2.0

**CANForge** یک پلتفرم متن‌باز و آموزشی برای یادگیری، شبیه‌سازی، تحلیل و آزمون ارتباطات **شبکه CAN (Controller Area Network)** است. این پروژه یک آزمایشگاه کامل نرم‌افزاری فراهم می‌کند: موتور شبیه‌سازی بومی C++، سرور FastAPI، داشبورد وب React، کلاینت‌های موبایل Flutter و Kotlin، و یک لایه پروتکل قابل حمل به زبان C.

> ⚠️ **تأکید مهم:** CANForge صرفاً یک **شبیه‌ساز آموزشی** است. هیچ بخشی از آن با خودروی واقعی، سخت‌افزار واقعی CAN یا شبکه‌های واقعی خودرو ارتباط برقرار نمی‌کند. تمام ECUها، باس‌ها، فریم‌ها و داده‌های تشخیصی در این پروژه **مصنوعی** هستند.

---

## فهرست

- [چرا CANForge؟](#چرا-canforge)
- [امکانات کلیدی](#امکانات-کلیدی)
- [معماری](#معماری)
- [پشته فناوری](#پشته-فناوری)
- [ساختار مخزن](#ساختار-مخزن)
- [راه‌اندازی سریع](#راه‌اندازی-سریع)
- [مستندات فارسی](#مستندات-فارسی)
- [لایسنس و حق مؤلف](#لایسنس-و-حق-مؤلف)

---

## چرا CANForge؟

یادگیری پروتکل CAN به‌طور سنتی به سخت‌افزار (آداپتور CAN، ECU واقعی یا خودرو) نیاز دارد؛ سخت‌افزاری که هم گران است و هم خطاپذیر. CANForge این مانع را برمی‌دارد و یک **آزمایشگاه مجازی و قطعی (deterministic)** در اختیار دانشجو، مدرس، مهندس تست و علاقه‌مند قرار می‌دهد:

- **بدون سخت‌افزار:** کل شبکه CAN — باس، گره‌ها، فریم‌ها، زمان‌بندی‌ها — در نرم‌افزار شبیه‌سازی می‌شود.
- **کاملاً قطعی:** خروجی الگوهای payload تابع خالص زمان و شمارنده است؛ هیچ داده تصادفی‌ای در جریان نیست و هر اجرا قابل بازتولید است. دو پیاده‌سازی مستقل (C++ و Python) بایت‌به‌بایت با هم تطبیق داده می‌شوند.
- **چندزبانه از پایه:** از لایه پروتکل C تا موتور C++، سرور Python و رابط‌های React/Flutter/Kotlin — پروژه یک نمونه واقعی از معماری چندلایه با قرارداد (contract) مشترک است.
- **ایمنی آموزشی:** کدهای خطای شبیه‌سازی‌شده با پیشوند `CF` و VINهای مصنوعی با پیشوند `CFSIM` مشخص می‌شوند تا هرگز با داده خودروی واقعی اشتباه گرفته نشوند.

## امکانات کلیدی

| حوزه | امکانات |
|---|---|
| شبیه‌سازی | باس مجازی با نرخ بیت قابل تنظیم (پیش‌فرض 500000 bit/s)، ECUهای مجازی با پیام‌های دوره‌ای، تزریق فریم دستی، بازپخش (replay) ضبط‌ها با سرعت 0.1× تا 10× |
| الگوهای payload | چهار الگوی قطعی: `counter`، `rpm_sweep`، `toggle` و `speed_profile` با فرمول‌های مشخص و مستند |
| تحلیل سیگنال | پایگاه داده سیگنال DBC-like با فرمت JSON، رمزگشایی/رمزگذاری سیگنال با ترتیب بایت intel و motorola، پشتیبانی سیگنال‌های signed، محدوده min/max |
| REST API | سرور FastAPI با پوشه `/api/v1/…` برای سلامت، توپولوژی، فریم‌ها، سیگنال‌ها، آمار، لاگ‌ها، شبیه‌سازی و تشخیص |
| WebSocket | کانال‌های `frames` (دسته‌ای هر 100ms)، `statistics` و `ecu_status` (هر 1s) و `status` |
| داشبورد وب | 10 صفحه: Dashboard، CAN Monitor، Frame Explorer، Signal Explorer، ECU Monitor، Replay، Diagnostics، Statistics، Logs، Settings + حالت Demo آفلاین |
| موبایل | کلاینت Flutter (Android + دسکتاپ) با 9 صفحه و کلاینت بومی Kotlin/Jetpack Compose برای Android |
| ثبت و خروجی | بافر حلقوی 10000 فریمی، مدیریت نشست (session)، خروجی JSON / CSV / TXT |
| تشخیص (شبیه‌سازی‌شده) | خدمات `identify`، `read_data` (با DID)، `read_dtc` و `clear` — همه کاملاً مصنوعی و آموزشی |
| کیفیت | تست برای همه اجزا (ctest، pytest، vitest، flutter test، gradle test)، CI پنج‌ورک‌فلویی، ابزارهای ruff و oxlint و flutter analyze |

## معماری

CANForge یک معماری چندلایه با قراردادهای صریح دارد:

```text
Clients (REST /api/v1 + WebSocket /ws)
  ├── React Dashboard   — web/
  ├── Flutter App       — mobile/flutter/
  └── Kotlin App        — mobile/android/
        │
        ▼
Backend (Python 3.12 + FastAPI)
  ├── engine/native.py   ── ctypes ──►  libcanforge_engine.so (C ABI v1)
  └── engine/fallback.py — موتور pure-Python با همان قرارداد
        │
        ▼
Engine (C++20): CanBus · VirtualECU · patterns
  SignalDecoder/Encoder · Statistics · Recorder · Replay
        │  (بر بستر)
        ▼
Protocol (C11): cf_frame_t · CFW v1 codec
  acceptance filters · lock-free ring buffer
```

نمای کامل معماری: [![CANForge Architecture](../assets/architecture.svg)](../assets/architecture.svg)

دو دیاگرام مکمل دیگر — نمای لایه‌ها و نمای جریان داده — نیز در پوشه [`../assets/`](../assets/) و مطابق الگوی نام‌گذاری `architecture*.svg` در کنار این تصویر قرار دارند. شرح کامل هر لایه در سند [ARCHITECTURE_FA.md](ARCHITECTURE_FA.md) آمده است.

## پشته فناوری

| لایه | فناوری |
|---|---|
| پروتکل | C11 (بدون وابستگی)، CMake ≥ 3.16 |
| موتور شبیه‌سازی | C++20 با C ABI (`libcanforge_engine.so`) |
| سرور | Python 3.12، FastAPI، Pydantic، uvicorn، ctypes |
| داشبورد وب | React 19، TypeScript، Vite، Tailwind CSS، Recharts، react-router |
| کلاینت موبایل | Flutter/Dart (+ provider) و Kotlin/Jetpack Compose |
| تست | ctest، pytest، vitest، flutter test، Gradle test |
| کیفیت کد | ruff، oxlint، flutter analyze |

## ساختار مخزن

```text
CANForge/
├── protocol/            # لایه پروتکل C11 (کتابخانه مستقل CMake)
├── engine/              # موتور C++20 + کتابخانه اشتراکی C ABI + تست‌ها
├── backend/             # سرور FastAPI (pyproject.toml و venv مستقل)
├── analytics/           # بسته تحلیل داده Python + CLI
├── web/                 # داشبورد React 19 + Vite + TypeScript (npm)
├── mobile/flutter/      # کلاینت Flutter (Android + دسکتاپ)
├── mobile/android/      # کلاینت بومی Kotlin برای Android
├── docs/                # assets/ (دیاگرام‌ها و تصاویر) و fa/ (مستندات فارسی)
├── examples/            # dbc/ ecus/ logs/ fixtures/ scripts/
├── scripts/             # اسکریپت‌های کمکی توسعه
└── .github/             # ورک‌فلوهای CI و قالب‌های GitHub
```

## راه‌اندازی سریع

پیش‌نیازها: Python 3.12+، Node 20+ (با npm)، و برای موتور بومی CMake + کامپایلر C11/C++20. راهنمای کامل در [INSTALLATION_FA.md](INSTALLATION_FA.md) است.

```bash
# 1) کلون مخزن
git clone https://github.com/ParsaFathii/CANForge.git
cd CANForge

# 2) ساخت موتور بومی (اختیاری — در نبود آن backend از
#    موتور pure-Python به‌صورت خودکار استفاده می‌کند)
cmake -S engine -B engine/build
cmake --build engine/build -j2

# 3) اجرای سرور backend
python3 -m venv .venv
source .venv/bin/activate        # ویندوز: .venv\Scripts\activate
pip install -e "backend[dev]"
uvicorn canforge_backend.main:app --port 8000
# سلامت سرور:  http://localhost:8000/api/v1/health
# مستندات خودکار: http://localhost:8000/docs

# 4) اجرای داشبورد وب (در ترمینال جدید)
cd web
npm install
npm run dev
# → http://localhost:5173
```

سپس در داشبورد، دکمه **Start** را در کارت «Simulation session» بزنید تا preset پیش‌فرض `demo_vehicle` با چهار ECU مجازی راه‌بیفتد. کلاینت موبایل (Flutter) با `flutter run` در پوشه `mobile/flutter` اجرا می‌شود.

## مستندات فارسی

| سند | محتوا |
|---|---|
| [README_FA.md](README_FA.md) | همین سند — معرفی پروژه |
| [INSTALLATION_FA.md](INSTALLATION_FA.md) | نصب پیش‌نیازها و اجرای هر بخش روی لینوکس/مک‌او‌اس/ویندوز |
| [USER_GUIDE_FA.md](USER_GUIDE_FA.md) | راهنمای کاربری داشبورد وب و اپلیکیشن Flutter، صفحه‌به‌صفحه |
| [ARCHITECTURE_FA.md](ARCHITECTURE_FA.md) | معماری واقعی: پروتکل C، موتور C++، پل ctypes، FastAPI، کلاینت‌ها |
| [API_FA.md](API_FA.md) | مرجع کامل REST API و پروتکل WebSocket با مثال curl |
| [SIMULATION_FA.md](SIMULATION_FA.md) | preset دمو، ECUهای مجازی، فرمول الگوها، تزریق فریم و بازپخش |
| [SIGNALS_FA.md](SIGNALS_FA.md) | سیستم سیگنال DBC-like، ترتیب بیت intel/motorola، مثال عددی گام‌به‌گام |
| [DIAGNOSTICS_FA.md](DIAGNOSTICS_FA.md) | شبیه‌سازی تشخیص: identify، read_data، read_dtc، clear |
| [DEVELOPMENT_FA.md](DEVELOPMENT_FA.md) | راهنمای توسعه‌دهنده: نقشه مخزن، تست‌ها، ابزار کیفیت، CI |
| [COPYRIGHT_FA.md](COPYRIGHT_FA.md) | حق مؤلف، مجوز Apache-2.0 و ارجاع صحیح به پروژه |

نسخه انگلیسی این مستندات: [`../../README.md`](../../README.md)

## لایسنس و حق مؤلف

- تمام محتواهای اصلی پروژه (کد، مستندات، دیاگرام‌ها، داده‌های نمونه و برندینگ) — **کپی‌رایت © ۲۰۲۶ پارسا فتحی**.
- مجوز: **Apache License 2.0** — متن کامل در [`LICENSE`](../../LICENSE) و اطلاع‌رسانی در [`NOTICE`](../../NOTICE).
- وابستگی‌های شخص ثالث با مجوزهای خودشان باقی می‌مانند (ر.ک. `THIRD_PARTY_NOTICES.md`).
- جزئیات کامل: [COPYRIGHT_FA.md](COPYRIGHT_FA.md)

مخزن پروژه: <https://github.com/ParsaFathii/CANForge>
