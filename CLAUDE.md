# CLAUDE.md – Hướng dẫn cho Claude (hoặc lập trình viên) làm tiếp AppTuVi

File này tóm tắt đủ để một phiên Claude mới (tài khoản khác, máy khác) hiểu dự án và sửa tiếp mà không cần đọc lại lịch sử trò chuyện. Claude Code tự đọc file này khi mở thư mục dự án.

Repo: https://github.com/alohabeauty36-bot/tuvi (công khai, nhánh `main`).

---

## 1. Dự án là gì

Phần mềm Python chạy trên **Windows** của người dùng. Nó tự làm video tử vi dọc 9:16 rồi tự đăng lên **3–5 tài khoản TikTok** vào giờ vàng:

1. Tìm chủ đề tử vi đang hot (Google News RSS, gợi ý tìm kiếm, Google Trends RSS).
2. Viết kịch bản từ lịch âm do phần mềm tự tính (can chi, ngày tốt xấu, giờ hoàng đạo), nên không bịa dữ kiện. Có thể bật AI (mặc định Claude Sonnet 5.5) để viết lại câu chữ.
3. Đọc lời bằng **VieNeu-TTS** (chạy CPU, ONNX, 48 kHz).
4. Dựng video: kiểu **"Thầy tử vi"** (ông thầy hoạt hình nhép miệng theo giọng, phụ đề karaoke) hoặc kiểu **"Vũ trụ"** (đồ họa vòng 12 con giáp).
5. Đăng TikTok qua **TikTok Studio trên web**, dùng Playwright điều khiển Chrome thật. Mỗi tài khoản có Chrome profile riêng và có thể có proxy riêng.
6. Mọi thao tác và cài đặt làm qua **trang quản trị web** (FastAPI, http://127.0.0.1:8686).

### Máy của người dùng
- Windows 11, Intel i5-11400F, RAM 16 GB, **AMD Radeon RX 560 4 GB, không có NVIDIA** → mọi thứ chạy CPU, không dùng CUDA.
- Thư mục dự án trên máy: `D:\AYoutubeVuaTin\ANew\AppTuVi\tuvi`
- Người dùng nói tiếng Việt và không phải lập trình viên. Giao diện, log và thông báo lỗi đều viết **tiếng Việt, dễ hiểu**. Người dùng chỉ bấm đúp **`AppTuVi.bat`**.

---

## 2. Chạy và thử

### Trên Windows (người dùng)
- Bấm đúp `AppTuVi.bat`. File này tìm Python 3.10–3.13 (không có thì cài Python 3.11 bằng winget), tạo `.venv`, cài lại thư viện khi `requirements.txt` đổi, chạy `playwright install chromium`, rồi mở `pythonw -m tuvi.web` (không hiện cửa sổ đen).
  - `AppTuVi.bat auto` = bật chế độ tự động, không mở trình duyệt (dùng khi tự chạy lúc mở máy).
  - `AppTuVi.bat restart` = chờ bản cũ tắt rồi mở bản mới (updater gọi).
- Bấm đúp khi bản cũ đang chạy: bản mới so "dấu vân tay code" với `/api/status`.build, khác thì gọi `/api/system/shutdown` rồi tự chạy thay.

### Trên máy phát triển (Linux sandbox / máy dev)
```bash
pip install -r requirements.txt && playwright install chromium
python -m tuvi.web --no-browser          # trang quản trị ở 127.0.0.1:8686
python run.py check                      # các lệnh CLI xem đầu file run.py
python run.py ai-trends --force          # thử agent Claude tìm trend (cần API key)
```
- Không có VieNeu thì đặt `tts.engine: silent` (trong `data/settings.yaml`) để dựng video giọng câm.
- Mở Chrome có giao diện trên Linux: `xvfb-run -a python -m tuvi.web --no-browser`.
- Chụp màn hình giao diện để kiểm tra: dùng Playwright headless mở `http://127.0.0.1:8686/#/accounts` …, đồng thời bắt sự kiện `pageerror`.
- Kiểm tra cú pháp JS: `node --check tuvi/web/static/app.js`.
- **Giao diện được nạp vào RAM lúc máy chủ khởi động** (`STATIC_CACHE` trong server.py). Sửa file trong `static/` thì phải **khởi động lại máy chủ** mới thấy.
- Không truy cập được TikTok thật từ sandbox. Phần TikTok được thử bằng `ctx.route(...)` trả trang giả, và monkeypatch `tiktok._open` sang `headless=True`.
- Mọi đoạn code chạy multiprocessing (dựng hình dùng `spawn`) phải nằm trong `if __name__ == "__main__":`.

---

## 3. Bản đồ code

```
AppTuVi.bat            File duy nhất người dùng bấm (CRLF, chữ echo không dấu)
run.py                 CLI: check, login, accounts, proxy-test, voices, trends, make, produce, post, list, serve
config.yaml            GIÁ TRỊ MẶC ĐỊNH đi kèm code (app không bao giờ ghi file này)
accounts.example.yaml  Mẫu danh sách tài khoản
requirements.txt       vieneu, numpy, pillow, pyyaml, requests, soxr, imageio-ffmpeg, playwright, pysocks, fastapi, uvicorn, python-multipart
assets/emoji/*.png     Biểu tượng 12 con giáp + icon mục (congviec, taichinh, tinhcam, suckhoe, sao, la, hoasen, dongho, lich)
assets/fonts/          Lora, Montserrat (biến thể), Noto Serif CJK subset

tuvi/__init__.py       Windows + pythonw: chuyển stdout vào logs/console.log, thêm CREATE_NO_WINDOW cho subprocess
tuvi/amlich.py         Lịch âm Hồ Ngọc Đức (UTC+7)
tuvi/knowledge.py      CHI, EMOJI, quan hệ tam hợp/lục hợp/xung/hại, day_info(), good_bad_days(), lucky_colors(), HOANG_DAO
tuvi/trends.py         Quét tin/gợi ý/Trends, pick_chi() chọn con giáp hot
tuvi/scriptgen.py      build_day_script(), build_month_script() → dict có "scenes" (kiểu Vũ trụ) và "beats" (kiểu Thầy)
tuvi/cta.py            Chèn đoạn kêu gọi theo dõi cuối video (chạy SAU llm.polish để AI không sửa)
tuvi/llm.py            AI viết lại câu chữ: gemini | openai | anthropic. CLAUDE_MODELS, effort "low", test()
tuvi/agent.py          Agent AI Claude (SDK `anthropic`): find_trends() (Haiku + web_search, cache data/ai_trends.json),
                       write_script() (viết lại beats theo trend, prompt caching), usage_summary() (data/ai_usage.json)
tuvi/audio.py          TTS (VieNeu, giọng có sẵn hoặc nhân bản từ file), nhạc nền tự tổng hợp, ducking, SFX ting/whoosh/drum
tuvi/composer.py       make_video(): kịch bản → TTS từng đoạn → âm thanh → hình → ffmpeg ghép
tuvi/thay.py           Kiểu "Thầy tử vi": vẽ nhân vật, miệng theo RMS giọng, chớp mắt, gật/lắc đầu theo tone,
                       phụ đề karaoke, chữ to mở đầu, thẻ CTA (nút + THEO DÕI → ✓ ĐÃ THEO DÕI)
tuvi/render.py         Kiểu "Vũ trụ" + tiện ích chung: font(), emoji_img(), pill(), ffmpeg_exe()
tuvi/telegram.py       Gửi tin Bot API bằng requests: send() (HTML, tự chia tin dài), bot_name(), find_chats() (getUpdates → chat ID;
                       khi PhoneWatcher đang chạy thì dùng danh sách chat đã nhớ `_RECENT`, vì 2 getUpdates cùng lúc sẽ xung đột)
tuvi/phone.py          Đăng bằng điện thoại Android: send_job() (gửi tin #tuvi + file video sang bot điện thoại, nén <19 MB),
                       PhoneWatcher (getUpdates của bot máy tính → handle_update: result/stats/hello/ack), check_timeouts(), ping()
tuvi/report.py         Báo cáo hằng ngày + tăng trưởng kênh: bảng channel_stats (mỗi ngày/tài khoản 1 dòng, ghi từ
                       core.save_profile_info), growth(), refresh_all(), build(), send_report(), maybe_send(), notify()
tuvi/store.py          SQLite data/apptuvi.db: bảng videos (status ready|posting|posted|failed|expired, account), slots, runs
tuvi/accounts.py       Đọc accounts.yaml, trộn mặc định, parse_proxy() (ip:port:user:pass, http://u:p@ip:port, socks5)
tuvi/core.py           Trung tâm: cấu hình, khóa, produce(), tick(), post_row(), đăng nhập, mở Chrome, lấy thông tin kênh
tuvi/tiktok.py         Playwright: _open(), login_wait(), open_profile(), read_profile()/fetch_profile(), upload()
tuvi/updater.py        Tự cập nhật (git hoặc zip GitHub), code_fingerprint(), restart()
tuvi/web/server.py     FastAPI: Job/JOBS, Scheduler, UpdateWatcher, mọi /api/*, phục vụ giao diện từ RAM
tuvi/web/static/       index.html, app.css, app.js (SPA thuần, không framework, router theo hash #/...)
android/               App Android "AppTuVi Phone" (Kotlin, không thư viện ngoài). GitHub Actions (.github/workflows/android.yml)
                       build mỗi lần push thư mục android/ và đăng APK vào release `android-latest`.
```

### Luồng chính
```
Scheduler (server.py) → core.tick() mỗi ~30 giây khi bật "Tự động"
  ├─ tới schedule.produce_at → core.produce(): với mỗi tài khoản → account_jobs() → scriptgen
  │     (nếu bật agent: agent.find_trends() dùng cache → agent.boost_report() cộng điểm con giáp hot)
  │     → core.build_and_render(): agent.write_script() HOẶC llm.polish(style=…) → cta.apply() → composer.make_video() → store.add_video()
  └─ tới giờ vàng của tài khoản (trong window_minutes) → store.next_ready() → core.post_row() → tiktok.upload()
```

### Khóa (đừng phá)
- `RENDER_LOCK`: chỉ dựng 1 video một lúc (CPU yếu).
- `BROWSER_LOCK`: chỉ 1 lần đăng TikTok một lúc.
- `PRODUCE_LOCK`: chỉ 1 lô sản xuất một lúc.
- `account_lock(name)`: Chrome profile của một tài khoản chỉ được mở bởi 1 việc (đăng, đăng nhập, Mở Chrome, lấy thông tin). `tick()` bỏ qua tài khoản đang bận, `post_row()` chờ tối đa 120 giây.
- UpdateWatcher chỉ khởi động lại khi mọi khóa rảnh và không có job nào đang chạy.

### Dữ liệu trên máy người dùng (KHÔNG BAO GIỜ commit – repo công khai)
| Đường dẫn | Nội dung |
|---|---|
| `accounts.yaml` | Danh sách tài khoản, **có mật khẩu proxy** |
| `data/settings.yaml` | Cài đặt người dùng, đè lên config.yaml (`_deep_merge`, list thì thay cả list) |
| `data/secrets.json` | API key AI (`llm_api_key`), mã bot Telegram (`telegram_bot_token`) |
| `data/state.json` | Trạng thái: autorun, login/proxy_check/tiktok của từng tài khoản |
| `data/apptuvi.db` | Hàng đợi video |
| `data/avatars/`, `data/voices/` | Ảnh đại diện kênh, file giọng nhân bản |
| `chrome_profiles/<tên>/` | **Phiên đăng nhập TikTok** |
| `output/`, `logs/` | Video, nhật ký, ảnh chụp khi đăng lỗi |

Phần mềm **không lưu mật khẩu TikTok**: người dùng tự đăng nhập trong cửa sổ Chrome, phần mềm chỉ giữ profile.

### Cấu hình (config.yaml → data/settings.yaml)
`channel_name`, `video{style, fps, music_gain, sfx, sfx_gain, workers, keep_work}`, `cta{enabled, button, lines[]}` (dùng `{lich}` = "mỗi ngày"/"mỗi tháng"), `tts{engine, mode, voice, ref_audio}`, `llm{provider, model, api_key_env, api_key, effort}`, `agent{enabled, script_model, trend_model, web_search, max_searches, trend_cache_hours, monthly_budget_usd}`, `trends{enabled, queries}`, `plan{...}`, `schedule{produce_at, golden_hours, window_minutes}`, `tiktok{enabled, headless, mode, ai_label}`, `storage{delete_posted, delete_after_hours}`, `telegram{enabled, bot_token (cất trong secrets.json), chat_id, report_at, refresh_stats, notify_errors, follower_goal}`, `phone{enabled, bot_username, result_timeout_hours}`.
Tài khoản (`ACCOUNT_KEYS` trong core.py): `name, enabled, channel_name, proxy, golden_hours, content[ngay_homnay|ngay_mai|tuoi], tuoi_count, voice, style, mode(post|draft), cta[], device(pc|phone)`.
YAML đọc `06:45` không có ngoặc thành số (405) → accounts.py tự đổi lại thành "06:45".

### API (server.py)
`/api/status` (có `build` = dấu vân tay code), `/api/scheduler/{start|stop}`, `/api/schedule/today`,
`/api/accounts` (GET/POST), `/api/accounts/{name}` (PUT/DELETE), `…/login`, `…/open` (body `{page: studio|home|upload}`), `…/close`, `…/logout`, `…/proxy-test`, `…/profile`, `…/avatar`, `/api/accounts-profile`, `/api/proxy-test`,
`/api/videos` (+ `/{id}/file|thumb|post`, PATCH, DELETE), `/api/make`, `/api/produce`, `/api/trends` (+ `/scan`),
`/api/trends/ai` (Claude tìm trend, luôn tìm mới), `/api/agent/usage`, `/api/agent/test`,
`/api/settings` (GET trả kèm `llm_models`, `agent`, `agent_usage`, `agent_script_models`, `agent_trend_models`; PUT), `/api/llm/test`, `/api/upload-voice`, `/api/jobs` (+ `/{id}/cancel`), `/api/logs`,
`/api/telegram/{find-chat|test|report}`, `/api/report/preview`, `/api/channels/growth?days=30`, `/api/phone/{ping|stats}` (POST), `/api/phone/status`,
`/api/update` (+ `/check`, `/apply`, `/settings`), `/api/system` (+ `/autostart`, `/restart`, `/shutdown`), `/api/meta`.
Việc chạy lâu dùng `start_job(kind, title, fn)`; giao diện theo dõi qua `/api/jobs` và `watchJob(job, cb)` trong app.js.
Route bắt mọi `/api/*` không tồn tại trả 404 kèm lời nhắn "khởi động lại phần mềm". Route này phải nằm **sau** mọi API khác.

### Giao diện (app.js)
- Trang (hàm `pageDash`, `pageVideos`, `pageCreate`, `pageAccounts`, `pageTrends`, `pageSettings`, `pageLogs`): `#/`, `#/videos`, `#/create`, `#/accounts`, `#/trends`, `#/settings`, `#/logs`.
- Hàm dùng chung: `api()`, `toast()`, `openDrawer()`, `modal()`, `confirmBox()`, `watchJob()`, `pill()`, `ic()` (icon SVG), `avatar(name, url)`, `fmtWhen()`, `fmtK()`.
- Màu sơn mài: `#2A1420` (sidebar), `#A3262E` (đỏ), `#C9A253` (vàng), nền `#F3F2F7`. Tiêu đề font Lora.
- Trang tự tải lại khi `status.build` đổi (máy chủ vừa khởi động lại bằng code mới).

---

## 4. TikTok – những chỗ dễ vỡ

- Bộ chọn gom ở đầu `tuvi/tiktok.py`: `SEL` (file_input, caption `div[contenteditable]`, post_btn `button[data-e2e="post_video_button"]`, modal) và `TEXTS` (chữ tiếng Việt/Anh của các nút). TikTok đổi giao diện thì sửa ở đây trước.
- `_dismiss_modals()` đóng các hộp thoại bật lên. Danh sách nút **cố ý không có "Hủy"**, để không lỡ tay hủy video.
- Trang đăng có mục **"Kiểm tra" → "Kiểm tra nội dung nhanh"** (khoảng 10 phút). Đăng khi chưa kiểm tra xong thì video hiện "Chỉ mình tôi" + "Nội dung đang được xét duyệt". **TikTok tự chuyển công khai sau khi duyệt** → người dùng đã quyết định KHÔNG cần chức năng tự công khai.
- Lỗi đăng: ảnh chụp toàn trang lưu ở `logs/tiktok_loi_*.png`. `short_err()` rút gọn log lỗi Playwright.
- `read_profile()`: đọc @id qua `https://www.tiktok.com/passport/web/account/info/` (dùng cookie phiên), dự phòng bằng `__UNIVERSAL_DATA_FOR_REHYDRATION__` (`webapp.app-context`, `webapp.user-detail`). **Chưa thử trên TikTok thật.**
- `fetch_profile()` mở Chrome có giao diện nhưng đặt cửa sổ ngoài màn hình (`hidden=True`).

---

## 5. Quyết định đã chốt (đừng làm lại)

- **Không viết code tự giải captcha** (captcha xoay hình của TikTok). Đã đề xuất thay thế: phát hiện captcha → tạm dừng, báo người dùng tự kéo trong cửa sổ Chrome, quá 10–15 phút thì dời sang giờ vàng sau. **Người dùng chưa đồng ý làm.**
- **Bỏ** chức năng tự đổi "Chỉ mình tôi" → "Mọi người" sau khi TikTok duyệt (TikTok tự làm).
- Không lưu mật khẩu TikTok. Không commit dữ liệu ở mục 3.
- Cài đặt người dùng ghi vào `data/settings.yaml`, không ghi `config.yaml` (để git pull không xung đột). `migrate_user_config()` chuyển dữ liệu từ bản cũ.
- AI viết lại: mặc định `claude-sonnet-5-5`, `output_config.effort = "low"` (nếu API báo không nhận effort thì tự gửi lại không có). Kiểu Thầy chỉ gửi `beats` + `caption`, kiểu Vũ trụ chỉ gửi `scenes` + `caption`. Mỗi kịch bản ước tính 300–500 đ với Sonnet. Log ghi số token thật ("Claude … viết lại xong (X token vào, Y token ra)").
- **Agent AI Claude** (`tuvi/agent.py`, người dùng yêu cầu 12/2026: "agent tạo kịch bản gọi API Claude, tìm trend cũng dùng Claude, tối ưu chi phí"):
  - Dùng SDK chính thức `anthropic` (khác llm.py dùng requests). API key: lấy `llm.api_key` khi `llm.provider == anthropic`, nếu không thì biến môi trường `ANTHROPIC_API_KEY`.
  - Tìm trend: mặc định `claude-haiku-5-5`, công cụ `web_search_20260318` (max_uses = `max_searches`, mặc định 3, vị trí VN), effort "low", tắt thinking. Đưa sẵn tín hiệu miễn phí từ trends.gather() để Claude ít phải tìm. Xử lý `pause_turn` (tối đa 3 lần). Kết quả cache `trend_cache_hours` (12 giờ). Lưu `data/ai_trends.json`.
  - Viết kịch bản (kiểu Thầy): mặc định `claude-sonnet-5-5`, effort "low", tắt thinking (`between_tools` cho Sonnet 5.5, `disabled` cho Haiku; Opus 5.5 không tắt được), max_tokens 2000. System gồm 2 khối đều có `cache_control` (hướng dẫn cố định + bản tin trend trong ngày) để cả lô video dùng cache. Giữ đúng số beat; câu nào có con số không có trong bản nháp/dữ kiện thì giữ câu gốc. Viết lại overlay, caption, hashtags. Kiểu Vũ trụ thì gọi `llm.polish` với model của agent (phần này chưa được tính vào ngân sách).
  - Khi agent bật thì KHÔNG gọi `llm.polish` cho kiểu Thầy nữa (tránh trả tiền 2 lần).
  - Ngân sách tháng `monthly_budget_usd` (mặc định 5): tính từ `usage` thật (giá trong `PRICES`, web search 0,01 USD/lượt), vượt thì agent tự dừng, dùng kịch bản gốc.
  - Không dùng server-side fallbacks; Claude từ chối hoặc lỗi gì cũng dùng kịch bản gốc.
  - Chưa thử với API Claude thật (sandbox không có key), đã thử bằng máy chủ giả lập trả về đúng định dạng Messages API.
- **Dọn ổ đĩa** (người dùng yêu cầu 12/2026: "các video đã đăng xóa trong vòng 24h"): `core.cleanup_posted()` xóa file .mp4 (và ảnh thu nhỏ `data/thumbs/<id>.jpg`, thư mục trống) của video có status `posted` khi `posted_at` đã quá `storage.delete_after_hours` (mặc định 24, 0 = xóa ngay). Chỉ xóa file nằm trong `output_dir`. Không xóa video ready/failed/expired/saved. Dòng trong DB giữ lại để xem lịch sử. Chạy bởi luồng `cleanup_loop` trong server.py mỗi 15 phút (cả khi tắt "Tự động"). Ô cài đặt nằm trong mục "Đăng TikTok".
- Câu CTA chèn sau AI, mỗi video chọn ngẫu nhiên một câu (seed theo `script["key"]`).
- Cập nhật: UpdateWatcher so `code_fingerprint()` (đường dẫn + mtime + dung lượng các file .py/.html/.js/.css + requirements/config/bat) mỗi 30 giây. Đổi thì khởi động lại khi rảnh. Tự cập nhật từ GitHub mỗi `check_hours` (mặc định 6) nếu bật.

- **Báo cáo Telegram** (người dùng yêu cầu 12/2026: "bot telegram báo cáo công việc mỗi ngày, theo dõi phát triển từng kênh tiktok"):
  - `ReportWatcher` (server.py) chạy mỗi phút, **cả khi chế độ tự động tắt**. Tới `report_at` thì `report.maybe_send()`: mỗi ngày 1 lần, lỗi thì thử lại sau 30 phút, tối đa 3 lần (nhớ ở `state.json` → `report_try`).
  - Trước khi gửi, `refresh_all()` mở Chrome ẩn từng tài khoản (giữ `BROWSER_LOCK`, bỏ qua tài khoản đang bận) để lấy số follower mới.
  - Lượt xem: TikTok không cho tổng lượt xem kênh → cộng `[data-e2e="video-views"]` của các video đang hiện trên trang cá nhân (`views`, `views_videos`). **Chưa thử trên TikTok thật.**
  - Chi phí AI "từ báo cáo trước" = `agent.usage_summary().usd` trừ số đã lưu lần gửi trước (`state.json` → `report_ai`). llm.py cũ vẫn chưa tính tiền.
  - `post_row()` đăng lỗi → `report.notify()` nhắn ngay (luồng nền). Lỗi kết nối không được để lộ token trong log (telegram._call thay bằng ***).
  - Sandbox không vào được api.telegram.org: đã thử bằng máy chủ giả lập (đổi `telegram.API`).

- **Đăng bằng điện thoại Android** (người dùng yêu cầu 12/2026: "app apk tự động đăng video tiktok và báo cáo dữ liệu kênh, app và web gọi nhau qua telegram", chọn "tự động hoàn toàn, có lỗi thì nhắn lên tele, app trên điện thoại là một máy chủ AI độc lập"):
  - Tài khoản `device: phone` → `core.post_row()` gọi `phone.send_job()` thay vì Chrome. Khung giờ ghi `sent`, khi điện thoại báo `result` thì đổi video sang `posted/failed` và khung giờ `sent` → `posted/failed`. Quá `result_timeout_hours` không có kết quả → `failed` + `report.notify()`. Danh sách video đang chờ kết quả: `state.json` → `phone_sent`.
  - Hai bot: bot máy tính (mục telegram) và bot điện thoại (token chỉ nằm trong app). Cả hai phải bật **Bot-to-Bot Communication** trong @BotFather (Bot API 10.0, 5/2026: bot nhắn bot khác qua `chat_id="@username"`). Máy tính chỉ nhận tin `#tuvi {json}` từ đúng `phone.bot_username`; điện thoại chỉ nhận từ đúng tên bot máy tính.
  - Giao thức (text `#tuvi {json}`): máy tính → điện thoại: `job{id, account, handle, nickname, caption, title, post_at, expires_at}` + document (caption `#tuvi {"t":"file","id"}`), `accounts{items}`, `ping`, `stats_request`, `cancel{id}`. Điện thoại → máy tính: `ack{id}`, `result{id, ok, msg}`, `stats{account, handle, followers, following, likes}`, `hello{version, queue, paused, tiktok, ai_usd}` (mỗi 30 phút).
  - Bot chỉ tải được file ≤ 20 MB (getFile) → `phone._shrink()` nén bằng ffmpeg nếu > 19 MB. Đã thử: 29 MB → 16,7 MB.
  - App Android (`android/app/src/main/java/vn/apptuvi/phone/`): `Server` chạy bên trong `TuviAccessibilityService` (dịch vụ Trợ năng được hệ thống giữ sống, không cần foreground service). `TikTokFlow` tự bấm: mở TikTok → Hồ sơ → đổi tài khoản theo @handle → nút + → Tải lên → chọn video đầu lưới → Tiếp → điền mô tả → Đăng. Mỗi bước có cách bấm theo chữ Việt/Anh; sau 9 giây chưa xong thì gọi Claude (công cụ `act`, model mặc định Haiku 5.5, tắt thinking) với danh sách phần tử màn hình. Video chỉ được chép vào thư viện (Movies/AppTuVi) ngay trước khi đăng để là video mới nhất, đăng xong thì xóa. Gặp captcha: chụp màn hình nhắn chủ máy, chờ 15 phút, KHÔNG giải. Đăng lỗi thử lại 1 lần sau 10 phút (trừ bị đăng xuất/thiếu quyền). Đọc số liệu mỗi ngày lúc `statsAt` (mặc định 21:45). Chủ máy ghép đôi bằng `/start <mã 6 số>`; lệnh `/status /queue /stats /pause /resume /retry`, nhắn tự do thì Claude trả lời (có công cụ xem trạng thái, đăng lại, tạm dừng). Ngân sách AI riêng của điện thoại (mặc định 3 USD/tháng).
  - Khóa ký APK `android/apptuvi.keystore` (mật khẩu `android`) được commit để bản mới cài đè được bản cũ. Repo công khai nên ai cũng ký được APK cùng khóa: chỉ cài APK từ release `android-latest` của repo này.
  - **Chưa thử trên điện thoại và TikTok thật** (sandbox không có Android SDK/emulator, build chạy trên GitHub Actions). Phần máy tính đã thử bằng máy chủ Telegram giả lập. Chữ trên nút TikTok gom ở đầu `TikTokFlow.kt` (`PROFILE_TAB`, `CREATE_BTN`, `UPLOAD_BTN`, `NEXT_BTN`, `POST_BTN`...): TikTok đổi giao diện thì sửa ở đó trước.

## 6. Việc có thể làm tiếp (người dùng chưa yêu cầu chốt)

1. Bỏ cờ `--no-sandbox` mà Playwright tự thêm (Chrome hiện thanh cảnh báo vàng): truyền `chromium_sandbox=True` vào `launch_persistent_context` trên Windows (`os.name == "nt"`). **Đã đề xuất, đang chờ người dùng trả lời.**
2. Phát hiện captcha khi đăng → tạm dừng và báo người dùng (xem mục 5).
3. ~~Đo chi phí AI thật~~: đã có cho Agent Claude (`data/ai_usage.json`, hiện trong Cài đặt). Bước "AI viết lại câu chữ" cũ (llm.py) vẫn chỉ ghi log token.
4. Có thể dùng Message Batches API (rẻ 50%) cho lô làm video rạng sáng nếu cần rẻ hơn nữa (kết quả có thể chậm vài phút đến vài giờ).

---

## 7. Quy ước khi sửa code

- Viết chữ giao diện bằng tiếng Việt, câu ngắn, nói rõ việc cần làm. Lỗi thì nói chuyện gì xảy ra và cách sửa. Tránh thuật ngữ kỹ thuật.
- Thêm cài đặt mới: giá trị mặc định đặt trong `config.yaml`, đọc bằng `cfg.get(...)` có mặc định, thêm ô trong trang Cài đặt (`pageSettings` trong app.js), và thêm tên mục vào vòng `for sec in (...)` trong `api_settings_save`.
- Thêm trường tài khoản: thêm vào `ACCOUNT_KEYS` (core.py), `_validate_account` + `account_public` (server.py), form `accountForm` và bảng trong `pageAccounts` (app.js).
- Sau khi sửa: `python -c "import tuvi.web.server"`, `node --check tuvi/web/static/app.js`, chạy máy chủ và chụp màn hình trang đã sửa, dựng thử video bằng `tts.engine: silent` nếu có đụng phần video.
- Commit message tiếng Việt, ngắn gọn. Push lên `main`: máy người dùng tự cập nhật trong vài giờ, hoặc ngay khi người dùng `git pull` (khoảng 1 phút sau thì tự khởi động lại).
- README.md là hướng dẫn cho người dùng cuối. File này (CLAUDE.md) là hướng dẫn cho người sửa code.
