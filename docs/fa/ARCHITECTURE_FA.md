# معماری

> **CANForge — آزمایشگاه شبیه‌سازی، تحلیل و تشخیص شبکه CAN خودرو**
> کپی‌رایت © ۲۰۲۶ پارسا فتحی — مجوز Apache-2.0

این سند معماری **واقعی و پیاده‌سازی‌شده** CANForge را لایه‌به‌لایه شرح می‌دهد. مرجع انگلیسی لایه‌های C و C++ عبارت‌اند از [`../../protocol/README.md`](../../protocol/README.md) و [`../../engine/README.md`](../../engine/README.md).

---

## فهرست

- [نمای کلی](#نمای-کلی)
- [لایه 1 — پروتکل C11 (protocol/)](#لایه-1--پروتکل-c11-protocol)
- [لایه 2 — موتور C++20 (engine/)](#لایه-2--موتور-c20-engine)
- [لایه 3 — سرور FastAPI (backend/)](#لایه-3--سرور-fastapi-backend)
- [لایه 4 — کلاینت‌ها](#لایه-4--کلاینت‌ها)
- [دیاگرام‌ها](#دیاگرام‌ها)

---

## نمای کلی

CANForge یک زنجیره چهارلایه است که هر لایه فقط از لایه زیرین خود استفاده می‌کند و مرز هر لایه یک **قرارداد صریح** است (فرمت سیمی CFW، C ABI و REST/WebSocket):

```text
Clients (REST /api/v1 + WebSocket /ws)
  ├── React Dashboard   — web/
  ├── Flutter App       — mobile/flutter/
  └── Kotlin App        — mobile/android/
        │
        ▼
Backend (Python 3.12 + FastAPI)
  ├── engine/native.py   ── ctypes ──►  libcanforge_engine.so (C ABI v1)
  └── engine/fallback.py — pure-Python engine (same contract)
        │
        ▼
Engine (C++20): CanBus · VirtualECU · patterns
  SignalDecoder/Encoder · Statistics · Recorder · Replay
        │  (built on)
        ▼
Protocol (C11): cf_frame_t · CFW v1 codec
  acceptance filters · lock-free ring buffer
```

## لایه 1 — پروتکل C11 (protocol/)

کتابخانه‌ای قابل حمل و **بدون هیچ وابستگی** که زیربنای مشترک کل پروژه است:

| سرآیند | مسئولیت |
|---|---|
| `canforge/frame.h` | مدل فریم `cf_frame_t`، اعتبارسنجی و برآورد بیت‌های سیمی (`cf_frame_wire_bits`) |
| `canforge/codec.h` | کدک دودویی **CFW v1**: رکورد 24 بایتی با magic `CFW`، نسخه، شناسه u32le، flagها، DLC، `data[8]`، channel (u16le)، جهت و **چک‌سام XOR** |
| `canforge/filter.h` | فیلترهای acceptance به سبک سخت‌افزار (id/mask، عرض standard/extended، RTR) و مجموعه‌های فیلتر با حالت ALL/ANY |
| `canforge/ringbuffer.h` | بافر حلقه‌ای **lock-free** تک‌تولیدکننده/تک‌مصرف‌کننده با اتمیک‌های C11 و ظرفیت توانِ دو |
| `canforge.h` | سرآیند چتری |

اجزای پروتکل واحد هستند و مستقل از بقیه پروژه کامپایل می‌شوند؛ تست‌های آن با ctest اجرا می‌شود.

## لایه 2 — موتور C++20 (engine/)

موتور شبیه‌سازی روی لایه پروتکل بنا شده و **همه‌چیز را در نرم‌افزار شبیه‌سازی می‌کند** — هیچ ارتباطی با سخت‌افزار واقعی ندارد. اجزای اصلی (`engine/include/canforge/`):

| مؤلفه | نقش |
|---|---|
| `CanFrame` | پوشش نازک روی `cf_frame_t` با `hex_id()` / `hex_data()` و کدک CFW |
| `CanBus` | باس شبیه‌سازی‌شده: مسیریابی هر فریم ارسالی به سایر ECUها، کانال‌ها و قلاب فریم؛ آبشار پاسخ‌گوینده‌ها (responder) با سقف ایمنی |
| `CanChannel` | نقطه مشاهده نام‌دار با فهرست مشترک‌های thread-safe و فیلتر اختیاری |
| `CanFilter` | پوشش fluent روی `cf_filter_set_t` |
| `VirtualECU` | ECU مجازی: ارسال‌های دوره‌ای بر اساس الگو + قواعد responder و شمارنده‌های TX/RX |
| `cf_pattern_generate` | الگوهای قطعی payload: `counter`، `rpm_sweep`، `toggle`، `speed_profile` (توابع خالص `(t, seq)`) |
| `SignalDecoder` / `SignalEncoder` | رمزگشایی/رمزگذاری DBC-style با ترتیب بایت intel و motorola و `physical = raw × scale + offset` |
| `CanRecorder` | بافر محدود فریم (پیش‌فرض 10000) با خروجی JSON/CSV/TXT |
| `CanReplayEngine` | بازپخش فریم‌های ضبط‌شده با ضریب سرعت؛ حالت قطعی `step()` و زمان واقعی؛ pause/resume/stop |
| `StatisticsEngine` | مجموع/خطای فریم‌ها، نرخ فریم و بایت/ثانیه در پنجره لغزان 1 ثانیه‌ای، بهره‌وری باس، شمارش به‌تفکیک شناسه و تاریخچه 1Hz (حداکثر 600 نمونه) |
| `Engine` | نما (facade) مالک باس‌ها/ECUها/ثبت‌کننده/آمار؛ `step()` قطعی، tick پس‌زمینه با `std::jthread` و callback سراسری فریم |

### C ABI

نقطه اتصال موتور به زبان‌های دیگر، کتابخانه اشتراکی `libcanforge_engine.so` با **ABI نسخه 1** و 15 تابع `cf_engine_*` است:

```c
cf_engine_version();            cf_engine_abi_version();
cf_engine_create();             cf_engine_destroy();
cf_engine_add_bus();            cf_engine_add_ecu();
cf_engine_ecu_add_periodic();   cf_engine_ecu_add_responder();
cf_engine_send_frame();         cf_engine_set_callback();
cf_engine_start();              cf_engine_stop();
cf_engine_step();               cf_engine_stats_snapshot();
cf_engine_reset();
```

همه توابع در موفقیت `0` و در خطا یک کد منفی `cf_status_t` برمی‌گردانند. callback فریم به‌صورت هم‌زمان از نخ موتور با اشاره‌گر `cf_frame_t*` معتبر در طول فراخوانی صدا زده می‌شود.

### قطعیت و تطابق بین‌زبانی

- در حالت `step()` زمان‌بندی‌ها `timestamp_ns = now_ms × 1e6` هستند و هیچ داده تصادفی وجود ندارد؛ هر اجرا قابل بازتولید است.
- ابزار `pattern_dump` (هدف CMake در `engine/tools/`) وکتورهای مرجع چهار الگو را به JSON می‌ریزد (`examples/fixtures/pattern_vectors.json`). موتور fallback پایتونی باید **بایت‌به‌بایت** همان خروجی را بدهد — این فایل مرجع تست‌های تطابق است.

## لایه 3 — سرور FastAPI (backend/)

ساختار بسته `backend/canforge_backend/`:

| ماژول | نقش |
|---|---|
| `engine/native.py` | اتصال ctypes به C ABI: بازتاب ساختارهای `cf_frame_t` و `cf_engine_stats`، نصب callback، جریان فریم از نخ C++ به حلقه asyncio |
| `engine/fallback.py` | موتور pure-Python با همان قرارداد `EngineInterface` و همان فرمول‌های الگو |
| `engine/manager.py` | انتخاب حالت: `auto` (ابتدا native، در نبود کتابخانه fallback با هشدار)، `native` (خطا در نبود)، `fallback` |
| `services/simulation.py` | چرخه نشست: start (ساخت preset روی موتور، session id جدید) / stop (خلاصه آماری)؛ تزریق فریم |
| `services/replay.py` | بازپخش به‌صورت تسک asyncio با فاصله `(ts[i] − ts[i−1]) / speed`؛ pause/resume/stop |
| `services/signal_db.py` | بارگذاری و اعتبارسنجی پایگاه سیگنال DBC-like و رمزگشایی |
| `services/diagnostics.py` | خدمات تشخیص شبیه‌سازی‌شده (DIDهای ایستا از `data/diagnostics_demo.json` + DIDهای پویا از آخرین فریم رمزگشایی‌شده) |
| `services/log_store.py` | بافر حلقوی فریم + ثبت نشست‌ها + خروجی JSON/CSV/TXT |
| `services/stats.py` | آمار زنده با پنجره لغزان 1 ثانیه‌ای و تاریخچه 1Hz |
| `services/bridge.py` | پل نخِ موتور → حلقه asyncio برای مصرف‌کنندگان (لاگ، آمار، تشخیص، صف WebSocket) |
| `api/routes.py` | همه endpointهای REST زیر `/api/v1` |
| `ws/manager.py` + `ws/endpoint.py` | اتصال `/ws`، اشتراک کانال‌ها، دسته‌بندی فریم‌ها و پخش دوره‌ای |
| `main.py` | کارخانه اتصال (lifespan)، CORS برای مبدأهای localhost و تک‌نمونه `app` برای uvicorn |

جریان یک فریم در سرور: نخ موتور callback را صدا می‌زند → `FrameBridge` آن را به حلقه asyncio منتقل می‌کند → به‌ترتیب به لاگ، آمار، تشخیص (DIDهای پویا) و صف اتصال WebSocket تحویل می‌شود → دسته‌بند هر `ws_batch_ms` (پیش‌فرض 100ms، حداکثر 100 فریم در هر دسته) آن را روی کانال `frames` می‌فرستد.

## لایه 4 — کلاینت‌ها

- **داشبورد وب** (`web/`): React 19 + TypeScript + Vite + Tailwind CSS 4؛ مدیریت حالت با zustand (ذخیره تنظیمات در مرورگر)، نمودارها با Recharts و مسیریابی با react-router. لایه `api/dataSource.ts` یک facade است: هر فراخوانی REST را انجام می‌دهد و در صورت عدم دسترسی backend (یا فعال‌بودن Demo mode) به **موتور دموی قطعی داخل مرورگر** برمی‌گردد و نتیجه را با پرچم `demo` علامت می‌زند.
- **کلاینت Flutter** (`mobile/flutter/`): Dart + provider؛ `ApiClient` برای REST و `WsService` برای WebSocket با اتصال مجدد backoff نمایی (0.5 تا 15 ثانیه). رمزگشایی سیگنال روی خود دستگاه انجام می‌شود.
- **کلاینت Kotlin** (`mobile/android/`): Jetpack Compose، پیاده‌سازی مستقل از Flutter که فقط قرارداد backend را می‌شناسد؛ اتصال مجدد backoff نمایی 1 تا 30 ثانیه.

هر دو کلاینت موبایل **حالت Demo ندارند** — فقط داشبورد وب داده دمو تولید می‌کند.

## دیاگرام‌ها

- [نمای کلی معماری — `../assets/architecture.svg`](../assets/architecture.svg)
- دو دیاگرام مکمل (نمای لایه‌ها و نمای جریان داده) در [`../assets/`](../assets/) و مطابق الگوی نام‌گذاری `architecture*.svg` در کنار نمای کلی قرار دارند.

مرجع API: [API_FA.md](API_FA.md) · شرح شبیه‌سازی: [SIMULATION_FA.md](SIMULATION_FA.md) · سیستم سیگنال: [SIGNALS_FA.md](SIGNALS_FA.md)
