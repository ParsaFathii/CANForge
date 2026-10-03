# راهنمای توسعه‌دهنده

> **CANForge — آزمایشگاه شبیه‌سازی، تحلیل و تشخیص شبکه CAN خودرو**
> کپی‌رایت © ۲۰۲۶ پارسا فتحی — مجوز Apache-2.0

این سند برای کسانی است که می‌خواهند در توسعه CANForge مشارکت کنند یا کد آن را مطالعه و تغییر دهند: نقشه مخزن، اجرای تست‌ها، ابزارهای کیفیت، قواعد کدنویسی و جریان کار.

---

## فهرست

- [نقشه مخزن](#نقشه-مخزن)
- [اجرای هر مجموعه تست](#اجرای-هر-مجموعه-تست)
- [ابزارهای کیفیت کد](#ابزارهای-کیفیت-کد)
- [قواعد پروژه](#قواعد-پروژه)
- [قرارداد commit (Conventional Commits)](#قرارداد-commit-conventional-commits)
- [جریان Pull Request](#جریان-pull-request)
- [مرور CI (پنج ورک‌فلو GitHub Actions)](#مرور-ci-پنج-ورکفلو-github-actions)

---

## نقشه مخزن

```text
CANForge/
├── LICENSE  NOTICE  README.md  .env.example  .gitignore
├── THIRD_PARTY_NOTICES.md  SECURITY.md  CONTRIBUTING.md
├── protocol/            # لایه پروتکل C11 — کتابخانه مستقل CMake
│   ├── include/canforge/    # frame.h codec.h filter.h ringbuffer.h canforge.h
│   ├── src/ tests/
│   └── README.md
├── engine/              # موتور C++20 + کتابخانه C ABI + pattern_dump
│   ├── include/canforge/    # 12 سرآیند (can_bus, virtual_ecu, signal_codec, ...)
│   ├── src/ tests/ tools/
│   └── README.md
├── backend/             # سرور FastAPI — pyproject.toml و تست‌های pytest
│   ├── canforge_backend/
│   │   ├── api/ (routes.py)     # همه endpointهای REST
│   │   ├── ws/ (endpoint, manager)
│   │   ├── services/ (simulation, replay, diagnostics, signal_db, log_store, stats, bridge, preset_loader)
│   │   ├── engine/ (native.py, fallback.py, manager.py, patterns.py)
│   │   ├── schemas/             # مدل‌های pydantic
│   │   └── data/                # assetهای دموی bundle شده
│   └── tests/           # تست‌های pytest (11 فایل: frames، signals، simulation، replay، logs، diagnostics، ws، native و …)
├── analytics/           # بسته تحلیل داده Python + CLI + تست‌های pytest
├── web/                 # داشبورد React 19 + Vite + TypeScript + Tailwind 4
│   └── src/{pages, components, api, ws, store, demo, hooks, utils}
├── mobile/flutter/      # کلاینت Flutter (Android + دسکتاپ) — 9 صفحه
├── mobile/android/      # کلاینت بومی Kotlin + Jetpack Compose + تست‌های Gradle
├── docs/                # assets/ (دیاگرام‌ها) و fa/ (مستندات فارسی)
├── examples/            # dbc/ ecus/ logs/ fixtures/ scripts/
├── scripts/             # اسکریپت‌های کمکی توسعه
└── .github/             # workflows/ (CI) و ISSUE_TEMPLATE/ و pull_request_template.md
```

## اجرای هر مجموعه تست

### لایه پروتکل C (ctest)

```bash
cmake -S protocol -B protocol/build
cmake --build protocol/build
ctest --test-dir protocol/build --output-on-failure
```

### موتور C++ (ctest)

```bash
cmake -S engine -B engine/build
cmake --build engine/build -j2
ctest --test-dir engine/build --output-on-failure
```

سه مجموعه تست موتور: `test_engine` (چرخه حیات، باس، ECU، الگوها، آمار)، `test_signals` (رمزگشایی/رمزگذاری intel و motorola و خطاها) و `test_replay` (بازپخش قطعی). اجرای با sanitizerها در توسعه:

```bash
cmake -S engine -B engine/build-asan \
  -DCMAKE_CXX_FLAGS="-fsanitize=address,undefined -g" \
  -DCMAKE_C_FLAGS="-fsanitize=address,undefined -g"
cmake --build engine/build-asan -j2
ctest --test-dir engine/build-asan --output-on-failure
```

بازتولید وکتورهای مرجع الگوها (پس از هر تغییر در فرمول‌ها — الزامی):

```bash
./engine/build/pattern_dump > examples/fixtures/pattern_vectors.json
```

تست‌های backend این فایل را مرجع تطابق بایت‌به‌بایت موتور پایتونی می‌دانند.

### backend (pytest)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e "backend[dev]"
pytest backend/tests
```

پوشش تست‌ها: health/config، buses/ecus، frames، signals، simulation، replay، logs، diagnostics، WebSocket و اتصال native (تطابق با وکتورهای الگو).

### analytics (pytest)

```bash
pytest analytics/tests        # از ریشه مخزن، با venv فعال
```

### داشبورد وب (vitest)

```bash
cd web
npm install
npm test          # vitest
npm run build     # بررسی کامل تایپ (tsc -b) + بیلد تولیدی
```

### کلاینت Flutter

```bash
cd mobile/flutter
flutter test
flutter analyze   # تحلیل استاتیک
```

### کلاینت Kotlin Android

```bash
cd mobile/android
./gradlew test
```

## ابزارهای کیفیت کد

| ابزار | حوزه | اجرا |
|---|---|---|
| ruff | backend (line-length 100، target py312) | `ruff check backend` |
| oxlint | web (React/TypeScript) | `cd web && npm run lint` |
| flutter analyze | کلاینت Flutter | `flutter analyze` |
| ctest + sanitizers | protocol و engine | در بخش قبل |
| -Wall -Wextra -Wpedantic | کامپایل C/C++ | به‌صورت پیش‌فرض در CMake فعال |

## قواعد پروژه

1. **هدر کپی‌رایت در ابتدای هر فایل اصلی** (وفادار به سینتکس زبان):

```c
/* CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0 */
```

```python
# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0
```

2. **زبان:** کامنت‌ها، شناسه‌ها و مستندات **انگلیسی** — تنها استثناء `docs/fa/**` است که فارسی است.
3. **ماهیت آموزشی:** هیچ بخشی از پروژه نباید به کنترل یا اتصال به خودروی واقعی اشاره یا امکان آن را القا کند؛ کدهای DTC مصنوعی با `CF` و VINها با `CFSIM` شروع می‌شوند.
4. **قطعیت:** هیچ داده تصادفی در مسیرهای تولیدی مجاز نیست؛ خروجی‌های demo باید seed‌شده و قطعی باشند.
5. **قراردادها را نشکنید:** قرارداد REST/WebSocket و C ABI و فرمول الگوها مرز سازگاری بین اجزاست؛ تغییرشان نیازمند هماهنگی و به‌روزرسانی تست‌های تطابق است.
6. **داده نمونه:** همه داده‌های نمونه باید اصلی/مصنوعی باشند — داده دارای حق نشر شخص ثالث ممنوع.

## قرارداد commit (Conventional Commits)

هر پیام commit با یک type و scope اختیاری شروع می‌شود:

```text
<type>(<scope>): <description>

feat: implement portable CAN frame protocol
fix(engine): clamp replay speed to the allowed range
docs(fa): add Persian signal decoding guide
test(backend): cover unknown DID rejection
chore: initialize CANForge repository
```

انواع رایج: `feat`، `fix`، `docs`، `test`، `refactor`، `perf`، `chore`، `ci`. توضیح باید در زمان حال و کوتاه باشد؛ برای تغییرات قراردادشکن، انگیزه و پیامدها را در بدنه commit شرح دهید.

## جریان Pull Request

1. از `main` یک شاخه موضوعی بسازید (`feat/signal-timeline`، `fix/replay-speed`، …).
2. تغییرات را با پیام‌های Conventional Commits کامیت کنید.
3. مطمئن شوید **همه تست‌های مجموعه‌های مرتبط** و ابزارهای کیفیت (ruff/oxlint/analyze) پاس می‌شوند و هدر کپی‌رایت به هر فایل جدید اضافه شده است.
4. PR باز کنید و قالب PR مخزن (`.github/pull_request_template.md`) را پر کنید: خلاصه تغییر، نوع تغییر و روش تست.
5. پس از سبزشدن CI و پذیرش بازبینی، ادغام انجام می‌شود.

قواعد طلایی PR: بدون secret در کد/لاگ/دستورات، بدون تغییر فایل‌های خارج از حوزه PR، و توصیف صادقانه قابلیت‌های پیاده‌شده (نه قابلیت‌های برنامه‌ریزی‌شده).

## مرور CI (پنج ورک‌فلو GitHub Actions)

زیر پوشه `.github/workflows/` پنج ورک‌فلو CI تعریف شده که هر کدام یک مجموعه‌مؤلفه را روی هر push/PR می‌سازد و می‌آزماید:

| ورک‌فلو | حوزه | کارهای اصلی |
|---|---|---|
| protocol | لایه C11 | build با CMake + اجرای ctest |
| engine | موتور C++20 | build کتابخانه + ctest + تولید/اعتبارسنجی وکتورهای الگو |
| backend | backend + analytics | نصب venv + ruff + pytest |
| web | داشبورد React | npm install + oxlint + vitest + بیلد تولیدی (tsc + vite build) |
| mobile | کلاینت‌های موبایل | flutter analyze + flutter test و تست‌های واحد Gradle کلاینت Kotlin |

CI علاوه بر build/test، سلامت قراردادها را هم محک می‌زند — به‌ویژه تطابق خروجی موتور fallback پایتونی با وکتورهای مرجع الگوها (`examples/fixtures/pattern_vectors.json`) که سازگاری پیاده‌سازی‌های C++ و Python را تضمین می‌کند.

مستندات مرتبط: [ARCHITECTURE_FA.md](ARCHITECTURE_FA.md) · [INSTALLATION_FA.md](INSTALLATION_FA.md) · [COPYRIGHT_FA.md](COPYRIGHT_FA.md)
