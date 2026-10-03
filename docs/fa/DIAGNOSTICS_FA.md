# تشخیص (شبیه‌سازی‌شده)

> **CANForge — آزمایشگاه شبیه‌سازی، تحلیل و تشخیص شبکه CAN خودرو**
> کپی‌رایت © ۲۰۲۶ پارسا فتحی — مجوز Apache-2.0

> ⚠️ **این سند را با دقت بخوانید:** تمام خدمات تشخیصی CANForge **شبیه‌سازی آموزشی** است. این خدمات روی **ECUهای مجازی و ساختگی** اجرا می‌شوند — نه روی خودروی واقعی. CANForge یک ابزار تشخیص واقعی (scan tool) نیست، به خودروی واقعی وصل نمی‌شود و هرگز برای کنترل یا تعمیر خودروی واقعی نباید استفاده شود. کدهای خطا با پیشوند `CF` و VINها با پیشوند `CFSIM` عمداً از استانداردهای واقعی متمایز شده‌اند.

---

## فهرست

- [مدل تشخیص CANForge](#مدل-تشخیص-canforge)
- [خدمت identify — شناسایی ECU](#خدمت-identify--شناسایی-ecu)
- [خدمت read_data — خواندن داده با DID](#خدمت-read_data--خواندن-داده-با-did)
- [خدمت read_dtc — خواندن کدهای خطا](#خدمت-read_dtc--خواندن-کدهای-خطا)
- [خدمت clear — پاک‌کردن کدهای خطا](#خدمت-clear--پاککردن-کدهای-خطا)
- [خطاها و نکات](#خطاها-و-نکات)

---

## مدل تشخیص CANForge

دو endpoint وجود دارد که هر دو فقط روی ECUهای مجازیِ preset (به‌طور پیش‌فرض چهار ECU دمو) کار می‌کنند:

```text
POST /api/v1/diagnostics/read   → {"ecu":"...","service":"identify"|"read_data"|"read_dtc","did":"0x..."}
POST /api/v1/diagnostics/clear  → {"ecu":"..."}
```

خدمات به سبک جریان‌های رایج تشخیص خودرو (مانند UDS) طراحی شده‌اند تا برای آموزش آشنا باشند، اما داده‌ها از فایل دموی داخلی `backend/canforge_backend/data/diagnostics_demo.json` می‌آیند و **کاملاً مصنوعی‌اند**. با هر شروع نشست شبیه‌سازی، وضعیت DTCها به حالت دموی اولیه بازمی‌گردد.

## خدمت identify — شناسایی ECU

اطلاعات هویتی ایستا (و ساختگی) یک ECU را برمی‌گرداند:

```bash
curl -X POST http://localhost:8000/api/v1/diagnostics/read \
  -H "Content-Type: application/json" \
  -d '{"ecu":"EngineECU","service":"identify"}'
```

پاسخ:

```json
{
  "ecu": "EngineECU",
  "service": "identify",
  "result": {
    "ecu_name": "EngineECU",
    "part_number": "CFG-ENG-01",
    "serial_number": "CF-SIM-0001",
    "synthetic_vin": "CFSIM2026ENG0001"
  }
}
```

داده‌های هویتی هر چهار ECU دمو:

| ECU | part_number | serial_number | synthetic_vin |
|---|---|---|---|
| `EngineECU` | `CFG-ENG-01` | `CF-SIM-0001` | `CFSIM2026ENG0001` |
| `TransmissionECU` | `CFG-TRX-01` | `CF-SIM-0002` | `CFSIM2026TRX0001` |
| `BodyECU` | `CFG-BDY-01` | `CF-SIM-0003` | `CFSIM2026BDY0001` |
| `InstrumentClusterECU` | `CFG-ICL-01` | `CF-SIM-0004` | `CFSIM2026ICL0001` |

**این شناسه‌ها ساختگی‌اند:** پیشوندهای `CFG-`، `CF-SIM-` و `CFSIM` تضمین می‌کنند که این داده‌ها هرگز با شماره قطعه یا VIN خودروی واقعی اشتباه گرفته نشوند.

## خدمت read_data — خواندن داده با DID

برای این خدمت فیلد `did` الزامی است و مقدار آن به‌صورت هگز (مثل `"0xF190"`) داده می‌شود:

| DID | معنا | پشتیبانی |
|---|---|---|
| `0xF190` | VIN مصنوعی | همه ECUها |
| `0xF195` | شماره قطعه | همه ECUها |
| `0xF197` | شماره سریال | همه ECUها |
| `0x2101` | **دور موتور زنده** (سیگنال `EngineRPM` از آخرین فریم رمزگشایی‌شده) | فقط `EngineECU` |
| `0x2102` | **سرعت خودرو زنده** (سیگنال `VehicleSpeed` از آخرین فریم رمزگشایی‌شده) | فقط `InstrumentClusterECU` |

مثال:

```bash
curl -X POST http://localhost:8000/api/v1/diagnostics/read \
  -H "Content-Type: application/json" \
  -d '{"ecu":"EngineECU","service":"read_data","did":"0x2101"}'
```

پاسخ (نمونه):

```json
{"ecu":"EngineECU","service":"read_data","did":"0x2101","value":"1021.25","unit":"rpm"}
```

نکته درباره DIDهای پویا (`0x2101`/`0x2102`): این مقادیر **زنده** از جریان شبیه‌سازی به‌روز می‌شوند — هر فریم جدید پیام مربوطه (`0x100` برای دور موتور و `0x400` برای سرعت) رمزگشایی می‌شود و آخرین مقدار فیزیکی نگه داشته می‌شود. تا وقتی فریمی نرسیده باشد مقدار `0` گزارش می‌شود. سه DID ایستا (F190/F195/F197) از داده هویتی همان ECU خوانده می‌شوند.

## خدمت read_dtc — خواندن کدهای خطا

فهرست کدهای خطای **شبیه‌سازی‌شده** هر ECU را با وضعیت و توضیح برمی‌گرداند:

```bash
curl -X POST http://localhost:8000/api/v1/diagnostics/read \
  -H "Content-Type: application/json" \
  -d '{"ecu":"BodyECU","service":"read_dtc"}'
```

پاسخ (نمونه):

```json
{
  "ecu": "BodyECU",
  "service": "read_dtc",
  "dtcs": [
    {"code": "CF301", "status": "active", "description": "Simulated: driver door ajar signal stuck low"},
    {"code": "CF302", "status": "passive", "description": "Simulated: interior light circuit intermittent open"}
  ]
}
```

کاتالوگ کامل کدهای دمو (همگی ساختگی و با پیشوند `CF`):

| کد | ECU | وضعیت | توضیح (ترجمه) |
|---|---|---|---|
| `CF101` | EngineECU | active | دمای مایع خنک‌کننده بالاتر از آستانه |
| `CF102` | EngineECU | passive | دور آرام موتور خارج از بازه مورد انتظار |
| `CF201` | TransmissionECU | active | انحراف نسبت دنده در دنده دوم |
| `CF301` | BodyECU | active | سیگنال «باز بودن درِ راننده» در سطح پایین گیر کرده |
| `CF302` | BodyECU | passive | قطع‌ووصل مدار چراغ داخل خودرو |
| `CF401` | InstrumentClusterECU | passive | قرائت سنسور سطح سوخت غیرقابل‌قبول |

وضعیت `active` یعنی «شرط خطا هم‌اکنون برقرار است» و `passive` یعنی «خطا رخ داده اما دیگر فعال نیست» — دقیقاً مانند مفهوم هم‌ارز در تشخیص واقعی؛ با این تفاوت که **اینجا هیچ خطای واقعی‌ای وجود ندارد** و همه توضیح‌ها با واژه `Simulated:` شروع می‌شوند.

## خدمت clear — پاک‌کردن کدهای خطا

همه DTCهای ذخیره‌شده یک ECU مجازی را پاک می‌کند:

```bash
curl -X POST http://localhost:8000/api/v1/diagnostics/clear \
  -H "Content-Type: application/json" -d '{"ecu":"EngineECU"}'
# {"ecu":"EngineECU","cleared":2,"remaining":0}
```

- `cleared`: شمار کدهای پاک‌شده
- `remaining`: همیشه `0` — پاک‌کردن همه کدها را برمی‌دارد
- با شروع نشست بعدی شبیه‌سازی، کدها دوباره به کاتالوگ دمو بازمی‌گردند (این رفتار برای تکرارپذیری سناریوهای آموزشی عمدی است)

## خطاها و نکات

- **ECU ناشناخته** → خطای 400 همراه با فهرست ECUهای معتبر.
- **DID نامعتبر یا ناشناخته** (یا خارج از بازه 0..0xFFFF) → خطای 400 همراه با فهرست DIDهای پشتیبانی‌شده همان ECU.
- برای `read_data` بدون `did` → خطای اعتبارسنجی.
- در رابط کاربری (داشبورد و Flutter)، صفحه Diagnostics فهرست سریع DIDها و یادآور دائمی «داده مصنوعی/شبیه‌سازی» را نشان می‌دهد.

یک بار دیگر: **هیچ‌یک از این داده‌ها از خودروی واقعی نمی‌آیند و CANForge ابزار تشخیص خودروی واقعی نیست.** هدف، تمرین جریان‌های تشخیصی (شناسایی، خواندن داده، خواندن و پاک‌کردن خطا) در محیطی امن و قابل تکرار است.

مستندات مرتبط: [API_FA.md](API_FA.md) · [SIMULATION_FA.md](SIMULATION_FA.md) · [USER_GUIDE_FA.md](USER_GUIDE_FA.md)
