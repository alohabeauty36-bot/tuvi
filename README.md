# AppTuVi – Tự động làm & đăng video tử vi lên TikTok

Phần mềm Python chạy trên Windows, tự động:

1. **Tìm chủ đề tử vi đang hot trong ngày.** Đọc tiêu đề Google News, gợi ý tìm kiếm Google và Google Trends Việt Nam, rồi đếm xem con giáp nào đang được nhắc nhiều.
2. **Viết kịch bản.** Ngày âm lịch, can chi, ngày tốt/xấu, giờ hoàng đạo… do phần mềm tự tính nên không bị sai. Nếu muốn, có thể bật AI (Gemini / OpenAI / Claude) để viết lại câu chữ cho đa dạng.
3. **Làm video dọc 9:16 kiểu "Thầy tử vi":** nhân vật ông thầy hoạt hình **nhép miệng theo giọng đọc VieNeu-TTS** và chớp mắt, khung phụ đề hiện đúng câu đang đọc, có thanh tiến trình và nhạc nền tự tổng hợp (không vướng bản quyền). Video có câu mở đầu "Đừng lướt qua!" với chữ to, phụ đề kiểu karaoke tô màu từ khóa, thầy đổi biểu cảm theo nội dung (cười, gật đầu khi tin vui; nhíu mày, lắc đầu khi cảnh báo), quả cầu hiện biểu tượng từng mục, và tiếng "ting", "vút", trống khi chuyển mục. Ngoài ra còn kiểu `cosmic` (đồ họa vũ trụ, vòng 12 con giáp), đổi bằng `video.style`.
4. **Đăng TikTok theo giờ vàng** bằng một Chrome profile riêng đã đăng nhập sẵn.

Mỗi ngày phần mềm làm các loại video sau (chỉnh trong `config.yaml`):

| Video | Ví dụ | Đăng lúc |
|---|---|---|
| Tử vi hôm nay 12 con giáp | con giáp may mắn, cần cẩn trọng, giờ hoàng đạo | sáng / trưa |
| Tử vi ngày mai | như trên, cho ngày hôm sau | tối |
| Tử vi tuổi X tháng này | chọn con giáp đang được nhắc nhiều | các khung còn lại |

---

## 1. Cách dùng: chỉ bấm 1 file

Giải nén (hoặc `git clone`) thư mục vào một chỗ cố định, ví dụ `D:\AppTuVi`. Máy cần có **Google Chrome**.

Sau đó bấm đúp **`AppTuVi.bat`**. Thế là xong.

**Lần đầu bấm**, file sẽ tự làm hết:
1. Nếu máy chưa có Python, tự cài Python 3.11 (bằng winget có sẵn trong Windows 10/11).
2. Tự tạo môi trường riêng và cài thư viện, mất 5–10 phút.
3. Mở một cửa sổ Chrome **riêng của tool** để bạn đăng nhập TikTok (QR, điện thoại hoặc email). Đăng nhập xong thì quay lại cửa sổ đen và nhấn **Enter**.

**Các lần sau**, file hiện menu:

```
  1. Chạy tự động: làm video + đăng TikTok giờ vàng  [mặc định]
  2. Làm thử 1 video ngay bây giờ
  3. Xem hàng đợi video
  4. Đăng nhập lại TikTok
  5. Bật / tắt tự chạy khi mở máy tính
  6. Thoát
```

Không chọn gì thì sau 15 giây file tự chạy mục 1. Chọn **mục 5** một lần để tool tự khởi động mỗi khi bật máy (khi đó tool bỏ qua menu, chạy thẳng chế độ tự động).

Khi chạy tự động, mỗi ngày phần mềm sẽ:
- Lúc `produce_at` (mặc định 04:30): tìm chủ đề hot và làm video.
- Ở mỗi giờ vàng (mặc định 06:45, 11:45, 19:30, 21:15): đăng video phù hợp nhất trong hàng đợi.

Máy phải bật và **không ở chế độ ngủ (Sleep)** vào giờ đăng. Lần đầu làm video, VieNeu-TTS sẽ tự tải model (vài trăm MB). Model chạy bằng CPU, không cần card NVIDIA.

Phiên đăng nhập TikTok được lưu trong `chrome_profiles/tiktok_main`. **Phần mềm không lưu mật khẩu.**
Profile này tách riêng với Chrome bạn dùng hằng ngày.

### Lệnh nâng cao (không bắt buộc)

Mở cửa sổ lệnh trong thư mục, gõ `.venv\Scripts\activate`, rồi:

```
python run.py voices                              # xem danh sách giọng đọc
python run.py trends                              # xem chủ đề đang hot
python run.py make ngay --date 2027-01-15         # video tử vi 1 ngày
python run.py make ngay --label "NGÀY MAI"
python run.py make thang --chi Ngo --month 2027-01   # tuổi Ngọ tháng 1/2027
python run.py make thang --chi Ti --month 2027-02    # Ti = Tỵ, Ty = Tý
python run.py produce                             # làm cả lô hôm nay
python run.py post --id 3                         # đăng ngay video số 3
```

Mã con giáp: `Ty` (Tý), `Suu`, `Dan`, `Mao`, `Thin`, `Ti` (Tỵ), `Ngo`, `Mui`, `Than`, `Dau`, `Tuat`, `Hoi`.

## 2. Cấu hình (`config.yaml`)

| Mục | Ý nghĩa |
|---|---|
| `video.style` | `thay` = thầy tử vi hoạt hình nhép miệng + phụ đề (mặc định), `cosmic` = đồ họa vũ trụ |
| `video.sfx`, `video.sfx_gain` | Bật/tắt và chỉnh độ lớn hiệu ứng âm thanh chuyển mục |
| `tts.voice` | Giọng đọc. Gợi ý cho tử vi: `Thiền Tâm Đức`, `Thiện Minh`, `Thanh Bình` (nam, kể chuyện), `Ngọc Linh` (nữ, kể chuyện) |
| `tts.ref_audio` | Đường dẫn file wav 3–8 giây để **nhân bản giọng riêng** (giọng của bạn hoặc người đã đồng ý) |
| `tts.mode` | `v3turbo` (chuẩn) hoặc `v3nano` (nếu máy quá chậm) |
| `llm.provider` | `none` (không dùng AI) hoặc `gemini` / `openai` / `anthropic`. Đặt API key vào biến môi trường `LLM_API_KEY` |
| `plan.*` | Số lượng và loại video mỗi ngày |
| `schedule.golden_hours` | Các giờ đăng |
| `tiktok.mode` | `post` = đăng luôn, `draft` = lưu nháp để bạn tự duyệt rồi bấm đăng |
| `channel_name` | Tên kênh hiện ở cuối video |

## 3. Lưu ý quan trọng

- **Nên chạy `tiktok.mode: draft` trong 1–2 tuần đầu.** Vào TikTok xem lại từng video trước khi đăng, vì nội dung tử vi là để tham khảo và giải trí, bạn chịu trách nhiệm với nội dung đăng lên kênh.
- **Giao diện TikTok Studio thay đổi thường xuyên.** Nếu đăng lỗi, xem ảnh chụp màn hình trong `logs/` và file `logs/apptuvi.log`. Các bộ chọn nút bấm nằm ở đầu file `tuvi/tiktok.py` (mục `SEL` và `TEXTS`) để dễ sửa.
- **Điều khoản TikTok** hạn chế việc dùng công cụ tự động để truy cập nền tảng. Đăng tự động có rủi ro bị giới hạn hoặc khóa tài khoản. Hãy dùng một tài khoản bạn chấp nhận rủi ro đó và đừng đăng quá dày. Cách chính thức, ít rủi ro hơn là TikTok Content Posting API (cần đăng ký app với TikTok).
- **Nhãn AI:** tool cố bật "Nội dung do AI tạo" vì video dùng giọng AI. Nếu TikTok đổi giao diện khiến tool không bật được, log sẽ báo và bạn bật tay.
- **Tránh nội dung lặp:** các nền tảng hạn chế phân phối với video na ná nhau. Nên bật `llm` để câu chữ đa dạng hơn, thỉnh thoảng đổi giọng và màu sắc, và tự quay thêm video thật xen kẽ.

## 4. Cấu trúc thư mục

```
AppTuVi/
  AppTuVi.bat         BẤM FILE NÀY
  run.py              lệnh chính
  config.yaml         cấu hình
  tuvi/amlich.py      âm lịch Việt Nam (thuật toán Hồ Ngọc Đức, múi giờ +7)
  tuvi/knowledge.py   con giáp, ngũ hành, hợp – xung – hại, giờ hoàng đạo
  tuvi/trends.py      tìm chủ đề hot
  tuvi/scriptgen.py   sinh kịch bản
  tuvi/llm.py         AI viết lại câu chữ (tùy chọn)
  tuvi/audio.py       VieNeu-TTS, nhạc nền, trộn âm
  tuvi/thay.py        dựng hình kiểu "Thầy tử vi" (nhân vật, nhép miệng, phụ đề)
  tuvi/render.py      dựng hình kiểu "cosmic"
  tuvi/composer.py    ghép video
  tuvi/tiktok.py      đăng TikTok
  tuvi/store.py       hàng đợi (SQLite)
  assets/             font (giấy phép OFL), emoji (Noto Emoji, OFL)
  output/             video đã làm
  logs/               nhật ký, ảnh chụp lỗi
```
