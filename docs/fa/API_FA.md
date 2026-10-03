# مرجع REST API و WebSocket

> **CANForge: آزمایشگاه شبیه‌سازی، تحلیل و تشخیص شبکه CAN خودرو**
> کپی‌رایت © ۲۰۲۶ پارسا فتحی، مجوز Apache-2.0

سرور CANForge (FastAPI) روی `http://localhost:8000` گوش می‌دهد. همه پاسخ‌ها JSON هستند و همه endpointها زیر پیشوند `/api/v1` قرار دارند. این سند همان چیزی را شرح می‌دهد که در `backend/canforge_backend/api/routes.py` پیاده‌سازی شده است.

---

## فهرست

- [قالب‌های پایه](#قالبهای-پایه)
- [جدول کامل endpointها](#جدول-کامل-endpointها)
- [جزئیات و قیدها](#جزئیات-و-قیدها)
- [پروتکل WebSocket](#پروتکل-websocket)
- [مثال‌های curl](#مثالهای-curl)
- [مستندات خودکار](#مستندات-خودکار)

---

## قالب‌های پایه

**FRAME**: واحد پایه فریم در همه پاسخ‌ها:

```json
{
  "can_id": 256,
  "can_id_hex": "0x100",
  "extended": false,
  "dlc": 8,
  "data": [16, 39, 0, 0, 0, 0, 0, 0],
  "data_hex": "10 27 00 00 00 00 00 00",
  "timestamp": 1234567890.123,
  "channel": 0,
  "direction": "tx",
  "flags": {"rtr": false, "error": false}
}
```

- `timestamp`: ثانیه اعشاری (epoch یونیکس با دقت میلی‌ثانیه)
- `data`: آرایه‌ای به طول `dlc`؛ `data_hex`: همان بایت‌ها به‌صورت هگز بزرگ که با فاصله از هم جدا شده‌اند

**MESSAGE / SIGNAL**: تعریف پیام و سیگنال DBC-like:

```json
{"can_id": 256, "name": "EngineStatus", "length": 8, "signals": [
  {"name": "EngineRPM", "start_bit": 0, "bit_length": 16, "byte_order": "intel",
   "is_signed": false, "scale": 0.25, "offset": 0.0,
   "minimum": 0.0, "maximum": 8000.0, "unit": "rpm"}
]}
```

**خطاها:** قالب خطای پیش‌فرض FastAPI (`{"detail": "..."}`)؛ کد 422 برای خطای اعتبارسنجی و کد 400 برای خطاهای معنایی (باس/ECU/DID ناشناخته و …). تلاش برای start تکراری 409 برمی‌گرداند.

## جدول کامل endpointها

| متد | مسیر | ورودی | شکل پاسخ |
|---|---|---|---|
| GET | `/api/v1/health` | - | `{"status":"ok","version":"1.0.0","engine":{"mode":"native"\|"fallback"},"uptime_s":12.3}` |
| GET | `/api/v1/config` | - | `{"version":"1.0.0","engine":{"mode_setting":"auto"},"defaults":{"preset":"demo_vehicle"},"limits":{"frame_buffer":10000,"ws_batch_ms":100}}` |
| GET | `/api/v1/buses` | - | `{"buses":[{"name":"sim_bus_1","bitrate":500000,"ecu_count":4,"frame_count":1234,"status":"running"\|"idle"}]}` |
| GET | `/api/v1/ecus` | - | `{"ecus":[{"name":"EngineECU","bus":"sim_bus_1","base_can_id":"0x100","tx_count":10,"rx_count":0,"status":"online","periodic_messages":[{"can_id":256,"dlc":8,"period_ms":10,"pattern":"rpm_sweep"}]}]}` |
| GET | `/api/v1/frames` | query: `limit` (1..1000، پیش‌فرض 200)، `can_id` (int)، `direction` (`tx`\|`rx`) | `{"frames":[FRAME,...],"total":1234,"returned":200}`؛ از جدیدترین |
| POST | `/api/v1/frames` | body: `{"bus":"sim_bus_1","can_id":256,"dlc":3,"data":[1,2,3],"extended":false,"direction":"tx"}` | **202** `{"accepted":true,"frame":FRAME}` |
| GET | `/api/v1/signals` | - | `{"database":{"namespace":"CANForgeDemoVehicle","messages":[MESSAGE,...]}}` |
| POST | `/api/v1/signals/decode` | body: `{"can_id":256,"data":[...]}` | `{"message":"EngineStatus","signals":[{"name":"EngineRPM","raw_value":4000,"physical_value":1000.0,"unit":"rpm","in_range":true}]}`؛ شناسه ناشناخته → 400 |
| GET | `/api/v1/statistics` | - | `{"total_frames":1234,"frames_per_second":98.7,"bytes_per_second":987.0,"bus_utilization_pct":0.16,"error_frames":0,"active_ecu_count":4,"uptime_s":12.5,"per_id_counts":{"0x100":310},"history":[{"t":1.0,"fps":99.1,"bytes_per_second":991.0}]}` |
| GET | `/api/v1/logs` | - | `{"current_buffer_frames":5000,"sessions":[{"session_id":"...","started_at":...,"duration_s":...,"total_frames":...}]}` |
| GET | `/api/v1/logs/export` | query: `format`=`json`\|`csv`\|`txt`، `session`=`current`\|\<id\> | `{"format":"csv","filename":"canforge_session_<id>.csv","content":"...","frame_count":500}` |
| POST | `/api/v1/simulation/start` | body: `{}` یا `{"preset":"demo_vehicle"}` | `{"started":true,"session_id":"<uuid>","preset":"demo_vehicle","engine_mode":"native"}` |
| POST | `/api/v1/simulation/stop` | - | `{"stopped":true,"summary":{"duration_s":10.0,"total_frames":987,"avg_frames_per_second":98.7}}` |
| POST | `/api/v1/simulation/replay` | body: `{"source":"sample"\|"session","speed":1.0}` (سرعت 0.1 تا 10) | `{"started":true,"replay_id":"...","frame_count":500,"speed":1.0}` |
| POST | `/api/v1/simulation/replay/control` | body: `{"action":"pause"\|"resume"\|"stop","speed":2.0}` (سرعت اختیاری) | `{"ok":true,"state":"paused"\|"running"\|"stopped"}` |
| POST | `/api/v1/diagnostics/read` | body: `{"ecu":"EngineECU","service":"identify"\|"read_data"\|"read_dtc","did":"0xF190"}` (`did` برای read_data الزامی است) | بسته به خدمت؛ ر.ک. [DIAGNOSTICS_FA.md](DIAGNOSTICS_FA.md) |
| POST | `/api/v1/diagnostics/clear` | body: `{"ecu":"EngineECU"}` | `{"ecu":"EngineECU","cleared":2,"remaining":0}` |

## جزئیات و قیدها

- **تزریق فریم (`POST /frames`):** شناسه باید در بازه `0..0x1FFFFFFF` باشد (بدون extended حداکثر `0x7FF`)، `dlc` بین 0 تا 8، طول آرایه `data` دقیقاً برابر `dlc` و هر بایت بین 0 تا 255. شبیه‌سازی باید در حال اجرا باشد؛ در غیر این صورت 400.
- **قوانین `GET /frames`:** `total` شمار فریم‌های منطبق با فیلترها (پیش از اعمال سقف) و `returned` شمار فریم‌های برگردانده‌شده است.
- **آمار:** `frames_per_second` و `bytes_per_second` روی پنجره لغزان 1 ثانیه‌ای محاسبه می‌شوند؛ `bus_utilization_pct` نسبت مجموع بیت‌های سیمی فریم‌های همان پنجره به پهنای‌باند باس است؛ `history` نمونه‌برداری 1-ثانیه‌ای است و حداکثر 600 نمونه آخر نگه داشته می‌شود.
- **خروجی لاگ:** کلاینت باید `content` را به فایل تبدیل کند (دانلود سمت مرورگر/اپ). در CSV، سرستون‌ها `timestamp,channel,direction,can_id,dlc,data_hex` هستند؛ در TXT هر فریم یک خط است.
- **بازپخش:** فقط یک بازپخش هم‌زمان فعال است؛ بازپخش نیازمند نشست شبیه‌سازی در حال اجراست. منبع `sample` فایل `examples/logs/demo_session.json` را می‌خواند و اگر موجود نباشد از بافر جاری استفاده می‌کند.

## پروتکل WebSocket

نشانی: `ws://localhost:8000/ws`

**پیام‌های کلاینت → سرور:**

```json
{"type": "subscribe", "channels": ["frames", "statistics", "ecu_status"]}
{"type": "unsubscribe", "channels": ["frames"]}
{"type": "ping"}
```

پاسخ تأیید: `{"type":"subscribed","channels":[...]}` و `{"type":"unsubscribed","channels":[...]}` و `{"type":"pong"}`. پیام نامعتبر → `{"type":"error","detail":"..."}`.

**پیام‌های سرور → کلاینت:**

| کانال | محتوا | نرخ ارسال |
|---|---|---|
| `frames` | `{"channel":"frames","data":[FRAME,...]}` | دسته‌ای هر ~100ms (قابل تنظیم با `CANFORGE_WS_BATCH_MS`)، حداکثر 100 فریم در هر دسته؛ برای کلاینت کند، قدیمی‌ترین‌ها حذف می‌شوند |
| `statistics` | `{"channel":"statistics","data":{...}}`؛ همان `GET /statistics` | هر 1 ثانیه |
| `ecu_status` | `{"channel":"ecu_status","data":[{"name":"EngineECU","bus":"sim_bus_1","status":"online","tx_count":10,"rx_count":0}]}` | هر 1 ثانیه |
| `status` | `{"channel":"status","data":{"connected":true,"engine_mode":"native","simulation_running":true}}` | هنگام اتصال و هنگام تغییر وضعیت |
| - | `{"type":"pong"}` | پاسخ `ping` |

اشتراک پیش‌فرض هیچ کانالی فعال نیست؛ کلاینت باید صریحاً `subscribe` بفرستد.

## مثال‌های curl

```bash
# سلامت سرور و حالت موتور
curl http://localhost:8000/api/v1/health

# شروع شبیه‌سازی با preset پیش‌فرض (demo_vehicle)
curl -X POST http://localhost:8000/api/v1/simulation/start \
  -H "Content-Type: application/json" -d '{}'

# فهرست ECUها همراه پیام‌های دوره‌ای
curl http://localhost:8000/api/v1/ecus

# 50 فریم آخر با شناسه 0x100 (256) و جهت tx
curl "http://localhost:8000/api/v1/frames?limit=50&can_id=256&direction=tx"

# تزریق یک فریم سه‌بایتی روی باس
curl -X POST http://localhost:8000/api/v1/frames \
  -H "Content-Type: application/json" \
  -d '{"bus":"sim_bus_1","can_id":256,"dlc":3,"data":[1,2,3],"extended":false,"direction":"tx"}'

# رمزگشایی payload پیام 0x100
curl -X POST http://localhost:8000/api/v1/signals/decode \
  -H "Content-Type: application/json" \
  -d '{"can_id":256,"data":[16,39,0,0,0,0,0,0]}'
# → EngineRPM: raw=10000, physical=2500.0 rpm

# خواندن DID شماره قطعه از EngineECU
curl -X POST http://localhost:8000/api/v1/diagnostics/read \
  -H "Content-Type: application/json" \
  -d '{"ecu":"EngineECU","service":"read_data","did":"0xF195"}'

# خروجی CSV از بافر جاری
curl "http://localhost:8000/api/v1/logs/export?format=csv&session=current"

# بازپخش نمونه با سرعت دوبرابر
curl -X POST http://localhost:8000/api/v1/simulation/replay \
  -H "Content-Type: application/json" -d '{"source":"sample","speed":2.0}'

# توقف نشست و دریافت خلاصه
curl -X POST http://localhost:8000/api/v1/simulation/stop
```

## مستندات خودکار

از آنجا که سرور با FastAPI ساخته شده، مستندات تعاملی به‌صورت خودکار تولید می‌شود:

- **Swagger UI:** `http://localhost:8000/docs`؛ آزمایش تعاملی همه endpointها
- **ReDoc:** `http://localhost:8000/redoc`؛ مستندات مرجع خوانا

مستندات مرتبط: [ARCHITECTURE_FA.md](ARCHITECTURE_FA.md) · [SIMULATION_FA.md](SIMULATION_FA.md) · [DIAGNOSTICS_FA.md](DIAGNOSTICS_FA.md)
