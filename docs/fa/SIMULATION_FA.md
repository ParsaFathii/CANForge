# شبیه‌سازی

> **CANForge: آزمایشگاه شبیه‌سازی، تحلیل و تشخیص شبکه CAN خودرو**
> کپی‌رایت © ۲۰۲۶ پارسا فتحی، مجوز Apache-2.0

این سند مدل شبیه‌سازی CANForge را شرح می‌دهد: preset «demo_vehicle»، ECUهای مجازی و الگوهای payload آن‌ها، مدیریت نشست، تزریق فریم دستی و بازپخش. همه‌چیز **شبیه‌سازی نرم‌افزاری و قطعی (deterministic)** است؛ هیچ داده تصادفی تولید نمی‌شود و هیچ خودروی واقعی‌ای در کار نیست.

---

## فهرست

- [پریست demo_vehicle](#پریست-demo_vehicle)
- [الگوهای payload و فرمول‌ها](#الگوهای-payload-و-فرمولها)
- [مقادیر مرجع واقعی](#مقادیر-مرجع-واقعی)
- [مدیریت نشست: شروع و توقف](#مدیریت-نشست-شروع-و-توقف)
- [آمار شبیه‌سازی](#آمار-شبیهسازی)
- [تزریق فریم دستی](#تزریق-فریم-دستی)
- [بازپخش (Replay)](#بازپخش-replay)

---

## پریست demo_vehicle

پریست پیش‌فرض و همراه پروژه، `examples/ecus/demo_vehicle.json` (نسخه‌ای داخلی از آن در backend هم bundle شده)، یک «خودروی نمایشی» کاملاً مصنوعی می‌سازد:

- **باس:** `sim_bus_1` با نرخ بیت **500000 bit/s** (500 kbit/s)
- **چهار ECU مجازی:**

| ECU | CAN ID پایه | پیام دوره‌ای | DLC | دوره تناوب | الگو |
|---|---|---|---|---|---|
| `EngineECU` | `0x100` (256) | `EngineStatus` | 8 | هر **10ms** | `rpm_sweep` |
| `TransmissionECU` | `0x200` (512) | `TransmissionStatus` | 8 | هر **50ms** | `counter` |
| `BodyECU` | `0x300` (768) | `BodyStatus` | 8 | هر **200ms** | `toggle` |
| `InstrumentClusterECU` | `0x400` (1024) | `InstrumentCluster` | 8 | هر **100ms** | `speed_profile` |

نرخ فریم اسمی این پریست برابر 100 (EngineECU) + 20 (TransmissionECU) + 5 (BodyECU) + 10 (InstrumentClusterECU) ≈ **135 فریم بر ثانیه** است (تزریق فریم و بازپخش در این عدد حساب نمی‌شود).

شروع شبیه‌سازی با این پریست:

```bash
curl -X POST http://localhost:8000/api/v1/simulation/start \
  -H "Content-Type: application/json" -d '{"preset":"demo_vehicle"}'
# {"started":true,"session_id":"<uuid>","preset":"demo_vehicle","engine_mode":"native"}
```

بدون body یا با `{}` همین پریست پیش‌فرض اجرا می‌شود. می‌توانید فایل پریست دیگری با همین ساختار JSON بنویسید و مسیرش را با متغیر محیطی `CANFORGE_PRESET` به سرور بدهید.

## الگوهای payload و فرمول‌ها

در همه فرمول‌ها `t` برابر **زمان فعالیت شبیه‌سازی بر حسب ثانیه (اعشاری)** است و `seq` شمارنده ارسال‌های یک پیام دوره‌ای است که از صفر شروع می‌شود. محاسبات با دقت double و به‌صورت قطعی انجام می‌شود. این فرمول‌ها در موتور C++ و موتور fallback پایتونی **یکسان** پیاده شده‌اند و با فایل وکتور مرجع `examples/fixtures/pattern_vectors.json` بایت‌به‌بایت تطبیق داده می‌شوند.

### counter

شمارنده افزایشی خطی؛ تنها به `seq` وابسته است:

```text
data[0] = seq & 0xFF
data[1] = (seq >> 8) & 0xFF
data[2..7] = 0x00
```

### rpm_sweep

جاروی سینوسی دور موتور (سیگنال `EngineRPM` با scale=0.25 روی بایت‌های 0–1 به ترتیب intel):

```text
raw_rpm = round( (800 + 700·sin(2π·t/10)) / 0.25 )   → u16 intel در بایت‌های 0-1
data[2] = 90 + round(5·sin(2π·t/10))                  → دمای coolant (s8)
data[3] = 20 + round(15·sin(2π·t/3))                  → موقعیت دریچه گاز (u8)
data[4..7] = 0x00
```

دور موتور با دوره 10 ثانیه بین حدود 100 تا 1500 rpm جارو می‌شود. توجه: بایت دمای coolant مقدار خام است؛ مقدار فیزیکی سیگنال `CoolantTempC` با offset −40 محاسبه می‌شود (بایت 90 → 50 °C).

### toggle

قطع‌ووصل هشت بایتی؛ تنها به `seq` وابسته است:

```text
seq زوج → data[0..7] = 0x00
seq فرد → data[0..7] = 0xFF
```

### speed_profile

پروفایل سرعت و کیلومترشمار (بایت‌های 0–1: `VehicleSpeed` با scale=0.01؛ بایت‌های 2–5: `OdometerKm` با scale=0.1 به‌صورت u32 intel):

```text
speed_kmh = 50 + 50·sin(2π·t/30)
data[0..1] = u16_intel( round(speed_kmh / 0.01) )
odo_km    = 12345.6 + 0.05·t
data[2..5] = u32_intel( round(odo_km / 0.1) )
data[6]   = max(0, round(75 − 0.01·t))                → سطح سوخت (خام)
data[7]   = 0x00
```

سرعت با دوره 30 ثانیه بین 0 تا 100 km/h نوسان می‌کند و کیلومترشمار به‌آرامی افزایش می‌یابد.

## مقادیر مرجع واقعی

جدول زیر از خروجی واقعی ابزار `pattern_dump` (و تطبیق‌یافته با موتور پایتونی) برداشته شده است:

| الگو | t | payload (بایت‌ها) | معنی |
|---|---|---|---|
| `rpm_sweep` | 0.0 | `80 0C 5A 14 00 00 00 00` | raw=3200 → **800.0 rpm**؛ coolant خام 90؛ throttle خام 20 |
| `rpm_sweep` | 0.5 | `E1 0F 5C 21 00 00 00 00` | raw=4065 → 1016.25 rpm |
| `rpm_sweep` | 2.25 | `4E 17 5F 05 00 00 00 00` | raw=5966 → 1491.5 rpm |
| `counter` | - (seq=1) | `01 00 00 00 00 00 00 00` | شمارنده = 1 |
| `toggle` | - (seq=1) | `FF FF FF FF FF FF FF FF` | حالت روشن |
| `speed_profile` | 0.0 | `88 13 40 E2 01 00 4B 00` | سرعت raw=5000 → **50.0 km/h**؛ odo raw=123456 → **12345.6 km**؛ سوخت خام 75 |

این مقادیر برای آزمودن دستی رمزگشایی سیگنال‌ها به کار می‌آیند؛ مثلاً payload ردیف اول را در صفحه Signal Explorer یا `POST /api/v1/signals/decode` وارد کنید.

## مدیریت نشست: شروع و توقف

هر `start` یک **نشست (session)** جدید با شناسه UUID می‌سازد و:

1. موتور reset می‌شود و توپولوژی preset (باس‌ها + ECUها + پیام‌های دوره‌ای) روی آن ساخته می‌شود؛
2. بافر لاگ خالی و `DTC`های شبیه‌سازی‌شده به حالت دمو بازمی‌گردند؛
3. tick موتور (رزولوشن 5ms) در پس‌زمینه راه می‌افتد.

توقف نشست:

```bash
curl -X POST http://localhost:8000/api/v1/simulation/stop
# {"stopped":true,"summary":{"duration_s":10.0,"total_frames":987,"avg_frames_per_second":98.7}}
```

`stop` یک عملیات ایدمپوتنت است؛ اگر نشستی در اجرا نباشد `{"stopped":false,"summary":null}` برمی‌گرداند. تلاش برای `start` تکراری هنگام اجرای نشست با خطای **409** رد می‌شود.

## آمار شبیه‌سازی

`GET /api/v1/statistics` در هر لحظه یک snapshot برمی‌گرداند:

- `frames_per_second` و `bytes_per_second`: محاسبه‌شده روی **پنجره لغزان 1 ثانیه‌ای**
- `bus_utilization_pct`: نسبت مجموع بیت‌های سیمی فریم‌های همان پنجره به پهنای‌باند باس (در 500 kbit/s مقدار بسیار کوچکی است)
- `error_frames`: فریم‌های ردشده (مثلاً تلاش ارسال نامعتبر)
- `per_id_counts`: شمارش فریم‌ها به تفکیک شناسه CAN
- `history`: نمونه 1-ثانیه‌ای از نرخ‌ها؛ حداکثر **600 نمونه** آخر نگه داشته می‌شود

همین داده‌ها از طریق کانال WebSocket `statistics` هم هر 1 ثانیه پخش می‌شود ([API_FA.md](API_FA.md)).

## تزریق فریم دستی

با `POST /api/v1/frames` می‌توانید یک فریم دلخواه را روی باس «تزریق» کنید؛ درست مثل یک ECU آزمایشی:

```bash
curl -X POST http://localhost:8000/api/v1/frames \
  -H "Content-Type: application/json" \
  -d '{"bus":"sim_bus_1","can_id":256,"dlc":8,"data":[16,39,0,0,0,0,0,0],"extended":false,"direction":"tx"}'
```

پاسخ با کد **202 Accepted** فریم پذیرفته‌شده را برمی‌گرداند. قیود اعتبارسنجی:

- `can_id`: عدد صحیح در بازه `0..0x1FFFFFFF` (بدون `extended` حداکثر `0x7FF`)
- `dlc`: 0 تا 8 و دقیقاً برابر طول آرایه `data`
- هر بایت `data`: 0 تا 255
- نشست شبیه‌سازی باید در حال اجرا باشد (در غیر این صورت 400)

فریم تزریقی بلافاصله در بافر لاگ، آمار، جریان WebSocket و رمزگشایی DIDهای پویا (مثل `0x2101`) ظاهر می‌شود.

## بازپخش (Replay)

بازپخش، فریم‌های ضبط‌شده را با **زمان‌بندی اصلی × ضریب سرعت** دوباره روی باس تزریق می‌کند: فاصله بین دو فریم متوالی برابر `(ts[i] − ts[i−1]) / speed` ثانیه است.

شروع:

```bash
curl -X POST http://localhost:8000/api/v1/simulation/replay \
  -H "Content-Type: application/json" \
  -d '{"source":"sample","speed":2.0}'
# {"started":true,"replay_id":"...","frame_count":500,"speed":2.0}
```

| پارامتر | مقدارها | توضیح |
|---|---|---|
| `source` | `sample` \| `session` | `sample` فایل `examples/logs/demo_session.json` را می‌خواند و اگر نبود از بافر جاری استفاده می‌کند؛ `session` فریم‌های یک نشست ضبط‌شده را برمی‌گرداند (پیش‌فرض: آخرین نشست) |
| `speed` | `0.1` تا `10` | ضریب سرعت بازپخش (پیش‌فرض 1.0) |

کنترل بازپخش جاری:

```bash
curl -X POST http://localhost:8000/api/v1/simulation/replay/control \
  -H "Content-Type: application/json" -d '{"action":"pause"}'
# {"ok":true,"state":"paused"}

curl -X POST http://localhost:8000/api/v1/simulation/replay/control \
  -H "Content-Type: application/json" -d '{"action":"resume","speed":4.0}'
# {"ok":true,"state":"running"}

curl -X POST http://localhost:8000/api/v1/simulation/replay/control \
  -H "Content-Type: application/json" -d '{"action":"stop"}'
# {"ok":true,"state":"stopped"}
```

نکته‌ها:

- فقط **یک بازپخش هم‌زمان** می‌تواند فعال باشد؛ برای شروع دوباره باید قبلی متوقف شود.
- بازپخش نیازمند نشست شبیه‌سازی در حال اجراست (بازپخش روی باس زنده تزریق می‌کند).
- تغییر `speed` در حین اجرا روی فاصله‌های بعدی اعمال می‌شود.
- توقف نشست شبیه‌سازی، بازپخش فعال را نیز لغو می‌کند.

مستندات مرتبط: [API_FA.md](API_FA.md) · [SIGNALS_FA.md](SIGNALS_FA.md) · [USER_GUIDE_FA.md](USER_GUIDE_FA.md)
