# سیستم سیگنال (DBC-like)

> **CANForge — آزمایشگاه شبیه‌سازی، تحلیل و تشخیص شبکه CAN خودرو**
> کپی‌رایت © ۲۰۲۶ پارسا فتحی — مجوز Apache-2.0

این سند سیستم تعریف و رمزگشایی سیگنال CANForge را شرح می‌دهد: ساختار JSON شبیه DBC، دو روش شماره‌گذاری بیت (intel و motorola)، فرمول تبدیل مقدار خام به فیزیکی، علامت‌دار بودن، محدوده‌ها و رمزگذاری معکوس. مرجع پیاده‌سازی: `backend/canforge_backend/services/signal_db.py` و `engine/include/canforge/signal_codec.hpp`.

---

## فهرست

- [ساختار فایل JSON](#ساختار-فایل-json)
- [فیلدهای سیگنال](#فیلدهای-سیگنال)
- [شماره‌گذاری بیت: intel در برابر motorola](#شماره‌گذاری-بیت-intel-در-برابر-motorola)
- [مثال عددی گام‌به‌گام: رمزگشایی EngineRPM](#مثال-عددی-گامبهگام-رمزگشایی-enginerpm)
- [علامت‌دار بودن و sign-extension](#علامت‌دار-بودن-و-sign-extension)
- [فرمول فیزیکی، min/max و in_range](#فرمول-فیزیکی-minmax-و-in_range)
- [رمزگذاری معکوس (encode)](#رمزگذاری-معکوس-encode)
- [قواعد اعتبارسنجی](#قواعد-اعتبارسنجی)
- [پایگاه سیگنال دمو](#پایگاه-سیگنال-دمو)

---

## ساختار فایل JSON

پایگاه سیگنال یک فایل JSON با این ساختار است (نمونه: `examples/dbc/canforge_demo_dbc.json`):

```json
{
  "format": "canforge-dbc-json",
  "version": 1,
  "namespace": "CANForgeDemoVehicle",
  "messages": [
    {
      "can_id": 256,
      "name": "EngineStatus",
      "length": 8,
      "signals": [ ... ]
    }
  ]
}
```

- هر **پیام** با یک `can_id` عددی یکتا (در دمو: 256 = `0x100`، 512 = `0x200`، 768 = `0x300`، 1024 = `0x400`) تعریف می‌شود؛ `length` طول پیام بر حسب بایت است (حداکثر 8).
- هر پیام فهرستی از **سیگنال‌ها** دارد که هر کدام یک ناحیه بیتی پیوسته از payload را توصیف می‌کنند.
- مسیر فایل با متغیر `CANFORGE_DBC` قابل تعویض است؛ سرور نسخه‌ای داخلی از همان فایل را به‌صورت پیش‌فرض بار می‌کند.

## فیلدهای سیگنال

| فیلد | معنا |
|---|---|
| `name` | نام یکتا در پیام (مثل `EngineRPM`) |
| `start_bit` | بیت شروع — معنایش به `byte_order` بستگی دارد (پایین را ببینید) |
| `bit_length` | طول سیگنال بر حسب بیت (1 تا 64) |
| `byte_order` | `intel` یا `motorola` |
| `is_signed` | اگر true باشد، مقدار خام با مکمل دو تفسیر می‌شود |
| `scale` / `offset` | ضریب و آفست تبدیل به مقدار فیزیکی |
| `minimum` / `maximum` | محدوده قابل‌قبول فیزیکی (اختیاری) |
| `unit` | واحد (مثل `rpm`، `km/h`) |

## شماره‌گذاری بیت: intel در برابر motorola

تفسیر `start_bit` به ترتیب بایت بستگی دارد — این دقیقاً همان قرارداد DBC استاندارد است:

### intel (کم‌ارزش‌پایه / little-endian پیوسته)

`start_bit` از **LSB بایت صفر** به بالا می‌شمارد و بیت‌ها به‌صورت پیوسته در payload قرار می‌گیرند: بیت `start_bit + i` در بایت `(start_bit + i) / 8`، بیتِ `(start_bit + i) % 8` است. مقدار خام طوری ساخته می‌شود که کم‌ارزش‌ترین بیت سیگنال، کم‌ارزش‌ترین بیتِ بایت شروع باشد — یعنی بایت‌های کم‌ارزش در آدرس کمتر می‌نشینند.

```text
مثال: بایت‌های payload  = [0x10, 0x27, ...] (بایت 0 = 0x10)
سیگنال EngineRPM: start_bit=0, bit_length=16 → بیت‌های 0..15
بایت 0 بیت‌های 0-7 را می‌دهد (0x10) و بایت 1 بیت‌های 8-15 را (0x27)
raw = 0x2710 = 10000
```

### motorola (پُرارزش‌پایه / شماره‌گذاری استاندارد DBC)

`start_bit` جایگاه **MSB** سیگنال در شماره‌گذاری استاندارد DBC است: بیت شماره `n` در بایت `n / 8` و در جایگاه `n % 8` (شمارش از LSB بایت) قرار دارد. بیت‌ها ابتدا از MSB تا LSB **درون یک بایت** پایین می‌آیند و پس از رسیدن به LSB آن بایت، از MSB بایت بعدی ادامه می‌یابند (الگوی «دندان‌اره»).

```text
مثال کلاسیک: start_bit=7, bit_length=16 روی payload [0xAB, 0xCD]
k=0..7  → بایت 0، بیت‌های 7..0 = 0xAB
k=8..15 → بایت 1، بیت‌های 15..8 = 0xCD
raw = 0xABCD
```

در هر دو حالت، خروجی `_extract_intel` / `_extract_motorola` در backend و `SignalDecoder` در موتور C++ یکسان است — این تعریف‌ها با تست‌های دستی محاسبه‌شده در هر دو پیاده‌سازی قفل شده‌اند.

## مثال عددی گام‌به‌گام: رمزگشایی EngineRPM

پیام `EngineStatus` با `can_id` 256 (`0x100`) و سیگنال `EngineRPM` با `start_bit=0`، `bit_length=16`، `byte_order=intel`، `scale=0.25`، `offset=0.0`، `minimum=0.0`، `maximum=8000.0` و `unit=rpm`.

فرض کنید payload فریم این باشد (پیش‌فرض فرم تزریق در داشبورد):

```text
data = 10 27 00 00 00 00 00 00
```

گام‌های رمزگشایی:

1. **استخراج بیتی (intel):** بیت‌های 0..15 از بایت‌های 0 و 1 خوانده می‌شوند؛ بایت 0 (`0x10`) بیت‌های کم‌ارزش و بایت 1 (`0x27`) بیت‌های پُرارزش است.
2. **مقدار خام:** `raw = 0x10 + 0x27×256 = 0x2710 = 10000`
3. **علامت:** `is_signed=false` → بدون تغییر.
4. **تبدیل فیزیکی:** `physical = raw × scale + offset = 10000 × 0.25 + 0.0 = 2500.0`
5. **بررسی محدوده:** `0.0 ≤ 2500.0 ≤ 8000.0` → `in_range = true`

پاسخ `POST /api/v1/signals/decode` با `{"can_id":256,"data":[16,39,0,0,0,0,0,0]}`:

```json
{
  "message": "EngineStatus",
  "signals": [
    {"name": "EngineRPM", "raw_value": 10000, "physical_value": 2500.0, "unit": "rpm", "in_range": true},
    {"name": "CoolantTempC", "raw_value": 0, "physical_value": -40.0, "unit": "degC", "in_range": true},
    {"name": "ThrottlePositionPct", "raw_value": 0, "physical_value": 0.0, "unit": "%", "in_range": true}
  ]
}
```

یک مثال «زنده» هم داریم: در `t = 0` الگوی `rpm_sweep` بایت‌های `80 0C` تولید می‌کند → `raw = 0x0C80 = 3200` → `3200 × 0.25 = 800.0 rpm` (حد پایین جاروی دور موتور).

## علامت‌دار بودن و sign-extension

اگر `is_signed=true` باشد، مقدار خام با **مکمل دو** تفسیر می‌شود: اگر بیت پُرارزشِ سیگنال (بیت شماره `bit_length − 1`) یک باشد، از مقدار خام `2^bit_length` کم می‌شود.

مثال از سیگنال `CoolantTempC` (8 بیت، signed، scale=1، offset=−40):

- بایت 2 برابر `0x5F` (95) باشد → `raw = 95` → `physical = 95 × 1 − 40 = 55.0 °C` → در محدوده [−40, 150] ✓
- بایت 2 برابر `0xE0` (224) باشد → بیت علامت روشن است → `raw = 224 − 256 = −32` → `physical = −32 − 40 = −72.0 °C` → **خارج از محدوده** → `in_range = false` و در رابط کاربری با برچسب «OUT» نشان داده می‌شود.

## فرمول فیزیکی، min/max و in_range

فرمول واحد در همه پیاده‌سازی‌ها (C++، Python و حتی رمزگشایی داخل داشبورد/اپ):

```text
physical = raw × scale + offset
in_range = (minimum ≤ physical ≤ maximum)   — فقط وقتی هر دو حد تعریف شده باشند
```

اگر `minimum`/`maximum` تعریف نشده باشند، سیگنال همیشه «در محدوده» در نظر گرفته می‌شود.

## رمزگذاری معکوس (encode)

عملیات معکوس — تبدیل مقدار فیزیکی به بیت‌های payload — برای ابزارهای ساخت فریم (مثل «send again» در اپ Flutter و تست‌های رفت‌وبرگشتی) استفاده می‌شود:

```text
raw = round( (physical − offset) / scale )
سپس raw در همان ناحیه بیتی (intel یا motorola) نوشته می‌شود
```

مثال: برای `EngineRPM = 2500.0` → `raw = (2500 − 0) / 0.25 = 10000 = 0x2710` → بایت 0 = `0x10` و بایت 1 = `0x27` — دقیقاً همان payload ابتدای مثال. گرد کردن رفت‌وبرگشتی (round-trip) برای همه سیگنال‌های دمو در تست‌ها تأیید شده است.

## قواعد اعتبارسنجی

هنگام بارگذاری پایگاه سیگنال، این موارد رد می‌شوند (خطای `SignalValidationError`):

- `bit_length` برابر 0 یا بزرگ‌تر از 64
- در intel: `start_bit + bit_length` فراتر از 64 بیت payload
- `byte_order` ناشناخته (فقط `intel` و `motorola`)
- `scale` یا `offset` غیرعددی
- نام سیگنال تکراری در یک پیام
- طول پیام 0 یا بزرگ‌تر از 8
- `can_id` تکراری بین پیام‌ها

## پایگاه سیگنال دمو

چهار پیام پیش‌فرض `CANForgeDemoVehicle`:

| پیام | CAN ID | سیگنال‌ها |
|---|---|---|
| `EngineStatus` | `0x100` | `EngineRPM` (0, 16, intel, ×0.25, rpm)، `CoolantTempC` (16, 8, intel, signed, ×1 −40, degC)، `ThrottlePositionPct` (24, 8, intel, ×0.4, %) |
| `TransmissionStatus` | `0x200` | `GearPosition` (0, 8, gear)، `OutputTorque` (8, 16, signed, Nm)، `ClutchLocked` (24, 1) |
| `BodyStatus` | `0x300` | `DoorFrontLeftOpen` (0, 1)، `DoorFrontRightOpen` (1, 1)، `HeadlightsOn` (8, 1)، `BatteryVoltage` (16, 8, ×0.1, V) |
| `InstrumentCluster` | `0x400` | `VehicleSpeed` (0, 16, ×0.01, km/h)، `OdometerKm` (16, 32, ×0.1, km)، `FuelLevelPct` (48, 8, ×0.5, %) |

مستندات مرتبط: [SIMULATION_FA.md](SIMULATION_FA.md) · [API_FA.md](API_FA.md) · [USER_GUIDE_FA.md](USER_GUIDE_FA.md)
