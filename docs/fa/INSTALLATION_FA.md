# نصب و راه‌اندازی

> **CANForge — آزمایشگاه شبیه‌سازی، تحلیل و تشخیص شبکه CAN خودرو**
> کپی‌رایت © ۲۰۲۶ پارسا فتحی — مجوز Apache-2.0

این سند نصب پیش‌نیازها، راه‌اندازی تک‌تک بخش‌های CANForge و اجرای تست‌ها را روی **لینوکس**، **macOS** و **ویندوز** شرح می‌دهد. برای معرفی کلی پروژه [README_FA.md](README_FA.md) و برای راهنمای کاربری [USER_GUIDE_FA.md](USER_GUIDE_FA.md) را ببینید.

---

## فهرست

- [پیش‌نیازها](#پیش‌نیازها)
- [نصب پیش‌نیازها روی هر سیستم‌عامل](#نصب-پیش‌نیازها-روی-هر-سیستم-عامل)
- [کلون مخزن](#کلون-مخزن)
- [لایه پروتکل C (protocol/)](#لایه-پروتکل-c-protocol)
- [موتور بومی C++ (engine/)](#موتور-بومی-c-engine)
- [سرور FastAPI (backend/)](#سرور-fastapi-backend)
- [داشبورد وب React (web/)](#داشبورد-وب-react-web)
- [کلاینت Flutter (mobile/flutter/)](#کلاینت-flutter-mobileflutter)
- [کلاینت Kotlin Android (mobile/android/)](#کلاینت-kotlin-android-mobileandroid)
- [اجرای تست‌ها](#اجرای-تست‌ها)
- [متغیرهای محیطی](#متغیرهای-محیطی)
- [عیب‌یابی رایج](#عیب‌یابی-رایج)

---

## پیش‌نیازها

| بخش | پیش‌نیاز | حداقل نسخه | الزامی؟ |
|---|---|---|---|
| backend | Python | 3.12 | بله |
| web | Node.js + npm | 20 | برای داشبورد بله |
| protocol + engine | CMake | 3.16 | برای موتور بومی |
| protocol | کامپایلر C | C11 (GCC/Clang/MSVC) | برای موتور بومی |
| engine | کامپایلر C++ | C++20 (GCC ≥ 10، Clang ≥ 10، MSVC 2022) | برای موتور بومی |
| mobile/flutter | Flutter SDK | کانال stable | برای کلاینت Flutter |
| mobile/android | JDK + Android Studio | JDK 17 + آخرین SDK Android | برای هر دو کلاینت موبایل |

> **نکته:** موتور بومی **اختیاری** است. اگر `libcanforge_engine.so` ساخته نشود، سرور به‌صورت خودکار (در حالت پیش‌فرض `auto`) به موتور pure-Python منتقل می‌شود و همه قابلیت‌ها — با عملکرد کمتر — در دسترس می‌ماند.

## نصب پیش‌نیازها روی هر سیستم‌عامل

### لینوکس (Debian/Ubuntu)

```bash
sudo apt update
sudo apt install -y build-essential cmake python3 python3-venv python3-pip nodejs npm
```

- `build-essential` شامل gcc/g++ با پشتیبانی C11 و C++20 است.
- اگر نسخه cmake مخزن شما قدیمی است، می‌توانید از `pip` نصب کنید: `pip install --user cmake`

### macOS

```bash
xcode-select --install            # clang + ابزارهای کامندلاین
brew install cmake python@3.12 node
```

### ویندوز

1. **Python 3.12+** از [python.org](https://www.python.org/downloads/) (در نصب، گزینه «Add python.exe to PATH» را فعال کنید).
2. **Node.js 20+** از [nodejs.org](https://nodejs.org/) (شامل npm).
3. **CMake** از [cmake.org](https://cmake.org/download/) یا `winget install Kitware.CMake`.
4. **کامپایلر:** «Visual Studio 2022» با workload «Desktop development with C++» (شامل MSVC با پشتیبانی C11/C++20) یا LLVM/MinGW.

نام فایل کتابخانه بومی در ویندوز `canforge_engine.dll` است؛ در سایر پلتفرم‌ها `libcanforge_engine.so` (macOS: `.dylib`). توالی ساخت و اجرا در همه‌جا یکسان است.

## کلون مخزن

```bash
git clone https://github.com/ParsaFathii/CANForge.git
cd CANForge
```

در ادامه، همه دستورات از ریشه مخزن اجرا می‌شوند.

## لایه پروتکل C (protocol/)

کتابخانه‌ای مستقل و بدون وابستگی که مدل فریم، کدک CFW، فیلترهای acceptance و بافر حلقوی lock-free را فراهم می‌کند. ساخت جداگانه‌اش برای توسعه/آزمایش خود کتابخانه است (موتور C++ آن را به‌صورت خودکار با خود می‌سازد):

```bash
cmake -S protocol -B protocol/build
cmake --build protocol/build
ctest --test-dir protocol/build --output-on-failure
```

## موتور بومی C++ (engine/)

موتور شبیه‌سازی روی لایه پروتکل ساخته می‌شود و کتابخانه اشتراکی **C ABI** تولید می‌کند:

```bash
cmake -S engine -B engine/build
cmake --build engine/build -j2
ctest --test-dir engine/build --output-on-failure
```

خروجی‌های کلیدی:

- `engine/build/libcanforge_engine.so` — کتابخانه‌ای که backend با ctypes بارگذاری می‌کند.
- `engine/build/pattern_dump` — ابزار CLI برای برداشت وکتورهای مرجع الگوها.

> سرور در مسیرهای `engine/build/libcanforge_engine.so` و کنار بسته backend دنبال کتابخانه می‌گردد؛ با متغیر `CANFORGE_ENGINE_LIB` می‌توانید مسیر صریح بدهید.

## سرور FastAPI (backend/)

Python 3.12+ لازم است. نصب باید درون یک **محیط مجازی (venv)** انجام شود:

```bash
python3 -m venv .venv
source .venv/bin/activate          # ویندوز: .venv\Scripts\activate
pip install -e "backend[dev]"
```

سوئیچ `[dev]` علاوه بر وابستگی‌های اجرایی (fastapi، uvicorn، pydantic)، ابزارهای توسعه (pytest، httpx، ruff) را هم نصب می‌کند.

اجرای سرور:

```bash
uvicorn canforge_backend.main:app --port 8000
```

بررسی سلامت:

```bash
curl http://localhost:8000/api/v1/health
# {"status":"ok","version":"1.0.0","engine":{"mode":"native"},"uptime_s":12.3}
```

مقدار `engine.mode` یا `native` است (کتابخانه C++ پیدا شد) یا `fallback` (موتور pure-Python). مستندات تعاملی API در `http://localhost:8000/docs` (Swagger UI) و `http://localhost:8000/redoc` در دسترس است.

## داشبورد وب React (web/)

Node.js 20+ و npm لازم است:

```bash
cd web
npm install
npm run dev        # → http://localhost:5173
```

سرور توسعه Vite درخواست‌های `/api` و `/ws` را به `http://localhost:8000` پروکسی می‌کند؛ پس ابتدا backend را اجرا کنید. برای حالت آفلاین، داشبورد دارای **حالت Demo** با داده مصنوعی قطعی است (ر.ک. [USER_GUIDE_FA.md](USER_GUIDE_FA.md)).

## کلاینت Flutter (mobile/flutter/)

```bash
cd mobile/flutter
flutter pub get
flutter run
```

پیش‌فرضِ آدرس backend در شبیه‌ساز Android `http://10.0.2.2:8000` است (مستعار loopback میزبان)؛ روی دسکتاپ `http://localhost:8000`. آدرس از صفحه **Settings** اپ قابل تغییر است. برای ساخت APK:

```bash
flutter build apk
```

## کلاینت Kotlin Android (mobile/android/)

پیش‌نیاز: JDK 17 و Android Studio (شامل Android SDK و Gradle):

```bash
cd mobile/android
./gradlew :app:assembleDebug        # ساخت APK دیباگ
./gradlew test                      # تست‌های واحد
```

این کلاینت از Flutter مستقل است و فقط قرارداد مشترک REST/WebSocket را با backend دارد. آدرس پیش‌فرض آن نیز `http://10.0.2.2:8000` است و از طریق صفحه Settings تغییر می‌کند.

## اجرای تست‌ها

خلاصه دستورها (شرح کامل در [DEVELOPMENT_FA.md](DEVELOPMENT_FA.md)):

```bash
# لایه پروتکل C
ctest --test-dir protocol/build --output-on-failure

# موتور C++
ctest --test-dir engine/build --output-on-failure

# backend (pytest) — از ریشه مخزن با venv فعال
pytest backend/tests

# بسته analytics (pytest)
pytest analytics/tests

# داشبورد وب (vitest)
cd web && npm test

# کلاینت Flutter
cd mobile/flutter && flutter test

# کلاینت Kotlin
cd mobile/android && ./gradlew test
```

## متغیرهای محیطی

پیکربندی backend با متغیرهای محیطی انجام می‌شود (نمونه مستند: [`../../.env.example`](../../.env.example)):

| متغیر | پیش‌فرض | توضیح |
|---|---|---|
| `CANFORGE_HOST` | `127.0.0.1` | آدرس شنیدن سرور |
| `CANFORGE_PORT` | `8000` | پورت سرور |
| `CANFORGE_ENGINE_MODE` | `auto` | `auto` \| `native` \| `fallback` |
| `CANFORGE_ENGINE_LIB` | — | مسیر صریح کتابخانه موتور بومی |
| `CANFORGE_PRESET` | preset داخلی | مسیر فایل JSON پریست (باس‌ها + ECUها) |
| `CANFORGE_DBC` | DBC داخلی | مسیر فایل JSON پایگاه سیگنال |
| `CANFORGE_FRAME_BUFFER` | `10000` | ظرفیت بافر حلقوی لاگ (فریم) |
| `CANFORGE_WS_BATCH_MS` | `100` | بازه دسته‌بندی کانال `frames` (میلی‌ثانیه) |
| `CANFORGE_SAMPLE_LOG` | `examples/logs/demo_session.json` | فایل نمونه بازپخش (source=sample) |

## عیب‌یابی رایج

- **`engine: fallback` در پاسخ health** — کتابخانه بومی پیدا نشد. `engine/build/` را بسازید یا `CANFORGE_ENGINE_LIB` را تنظیم کنید؛ در حالت `native` سرور هنگام نبود کتابخانه با خطا متوقف می‌شود.
- **داشبورد «Demo» نشان می‌دهد** — backend در دسترس نیست؛ سرور را روی پورت 8000 اجرا کنید یا در Settings حالت Demo را خاموش کنید.
- **اپ موبایل به backend وصل نمی‌شود** — روی شبیه‌ساز Android از `10.0.2.2` (نه `localhost`) استفاده کنید و مطمئن شوید سرور روی `0.0.0.0` یا IP در دسترس شبکه گوشی می‌شنود.
- **خطای کامپایل موتور** — نسخه کامپایلر باید C++20 را پشتیبانی کند (GCC ≥ 10 یا Clang ≥ 10 یا MSVC 2022).
