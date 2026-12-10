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

## 1. Cách dùng: bấm 1 file, làm mọi thứ trên trang quản trị

Giải nén (hoặc `git clone`) thư mục vào một chỗ cố định, ví dụ `D:\AppTuVi`. Máy cần có **Google Chrome**.

Bấm đúp **`AppTuVi.bat`**:
- **Lần đầu:** file tự cài Python (nếu máy chưa có) và thư viện, mất 5–10 phút. Đừng tắt cửa sổ đen trong lúc cài.
- **Sau đó:** trình duyệt tự mở **trang quản trị** tại `http://127.0.0.1:8686`. Phần mềm chạy nền, không còn cửa sổ đen. Bấm lại `AppTuVi.bat` bất cứ lúc nào để mở lại trang.

Trang quản trị chỉ mở được trên chính máy này, người khác trong mạng không vào được.

| Trang | Làm được gì |
|---|---|
| **Tổng quan** | Lịch đăng hôm nay theo 12 canh giờ (giờ hoàng đạo tô vàng), số video đã làm, đã đăng, chờ đăng, lỗi; những việc cần bạn xử lý; hoạt động gần đây |
| **Video** | Xem trước từng video, sửa nội dung bài đăng và hashtag, đổi tài khoản, đăng ngay, đưa lại vào hàng chờ, xóa |
| **Tạo video** | Tạo ngay video tử vi theo ngày hoặc theo tuổi (chọn con giáp, tháng, tài khoản); làm cả lô hôm nay cho mọi tài khoản |
| **Tài khoản** | Thêm, sửa, xóa tài khoản; proxy và nút kiểm tra IP; giờ đăng; loại video; giọng đọc (kể cả tải lên giọng riêng); kiểu video; đăng luôn hay lưu nháp; **đăng nhập TikTok** (phần mềm mở Chrome riêng của tài khoản và tự nhận ra khi bạn đăng nhập xong) |
| **Xu hướng** | Quét con giáp và chủ đề tử vi đang hot |
| **Cài đặt** | Giọng đọc, nhạc nền, hiệu ứng âm thanh, giờ làm video hằng ngày, đăng TikTok, AI viết lại câu chữ, **tự chạy khi mở máy**, tắt phần mềm |
| **Nhật ký** | Xem và tìm trong nhật ký hoạt động |

Công tắc **"Tự động"** ở góc trên bật hoặc tắt chế độ tự động. Khi bật, mỗi ngày phần mềm sẽ:
- Đến giờ làm video (mặc định 04:30): tìm chủ đề hot và làm video cho mọi tài khoản.
- Đến mỗi giờ đăng của từng tài khoản: đăng video phù hợp nhất trong hàng chờ.

Máy phải bật và **không ở chế độ ngủ (Sleep)** vào giờ đăng. Lần đầu làm video, VieNeu-TTS tự tải model (vài trăm MB). Model chạy bằng CPU, không cần card NVIDIA.

## 2. Nhiều tài khoản TikTok & proxy

Mỗi tài khoản có:
- **Chrome riêng** (`chrome_profiles/<tên>`): đăng nhập 1 lần, các tài khoản không dính cookie của nhau. **Phần mềm không lưu mật khẩu TikTok.**
- **Proxy riêng (tùy chọn):** `ip:port:user:pass`, `http://user:pass@ip:port`, `ip:port` hoặc `socks5://ip:port`. SOCKS5 chỉ dùng được loại không mật khẩu, vì Chrome không hỗ trợ SOCKS5 có mật khẩu. Nút **Kiểm tra** cho biết IP và quốc gia mà tài khoản đang dùng.
- **Giờ đăng riêng.** Nên lệch nhau 15–25 phút giữa các tài khoản. Phần mềm đăng lần lượt, không mở nhiều Chrome cùng lúc.
- **Nội dung, giọng đọc và kiểu video riêng.** Mỗi tài khoản luôn nhận **video riêng**, con giáp khác nhau trong cùng ngày, câu chữ khác nhau. Đăng y hệt một video lên nhiều tài khoản sẽ bị TikTok coi là trùng lặp hoặc spam.

Danh sách tài khoản lưu trong `accounts.yaml`. API key AI lưu trong `data/secrets.json`. Cả hai đều đã được loại khỏi Git, không bị đẩy lên GitHub.

### Đăng bằng điện thoại Android (tự động hoàn toàn)

Thay vì mở Chrome trên máy tính, một tài khoản có thể **đăng bằng app TikTok trên điện thoại Android**. Máy tính vẫn làm video. Tới giờ vàng, máy tính gửi video qua Telegram sang app **AppTuVi Phone**, app tự bấm đăng trong TikTok, rồi báo kết quả và số follower về máy tính. Có lỗi (captcha, bị đăng xuất, không tìm thấy nút) thì app nhắn bạn trên Telegram kèm ảnh chụp màn hình.

Cài một lần:
1. Cài bot Telegram của máy tính (Cài đặt > Báo cáo Telegram).
2. Trong **@BotFather**: tạo thêm 1 bot MỚI cho điện thoại (`/newbot`). Vào `/mybots` → chọn từng bot → **Bot Settings** → bật **Bot-to-Bot Communication** cho **cả hai** bot.
3. Trên điện thoại (Android 10 trở lên), tải và cài **[AppTuViPhone.apk](https://github.com/alohabeauty36-bot/tuvi/releases/download/android-latest/AppTuViPhone.apk)** (cho phép "Cài ứng dụng không rõ nguồn gốc").
4. Mở app: dán mã bot điện thoại, tên bot máy tính, (tùy chọn) API key Claude → **Lưu**. Bấm **Mở cài đặt Trợ năng**, bật "AppTuVi tự đăng TikTok". Android 13 trở lên có thể báo "Cài đặt bị hạn chế": vào Cài đặt > Ứng dụng > AppTuVi Phone > dấu ⋮ > Cho phép cài đặt bị hạn chế, rồi bật lại. Bấm **Cho chạy nền không bị tắt**.
5. Mở bot điện thoại trong Telegram, gửi `/start <mã ghép đôi>` (mã hiện trong app). Từ giờ lỗi sẽ được nhắn về đây.
6. Trong app TikTok trên điện thoại: đăng nhập các tài khoản (TikTok cho thêm nhiều tài khoản và chuyển qua lại), **tự đăng tay 1 video** để TikTok xin xong các quyền (ảnh, máy ảnh, micro).
7. Trên máy tính: Cài đặt > Điện thoại Android: nhập tên bot điện thoại, bật, Lưu, bấm **Gửi thử**. Sửa từng tài khoản: **Đăng bằng: Điện thoại Android**, ô Tên kênh điền đúng `@tenkenh`.

Để điện thoại chạy ổn: **cắm sạc**, bật Wi-Fi/4G, đặt khóa màn hình là **Không có** (hoặc Vuốt), bật "Không khóa màn hình khi sạc" trong Tùy chọn nhà phát triển nếu được. Gửi `/status`, `/queue`, `/pause`, `/resume`, `/retry`, `/stats` cho bot điện thoại để điều khiển, hoặc nhắn tự do để AI trả lời.

Lưu ý: điện thoại luôn **đăng luôn** (không lưu nháp). Tự bấm trong app TikTok cũng là tự động hóa, có rủi ro bị TikTok hạn chế hoặc khóa như cách đăng bằng Chrome. Để nhiều tài khoản trên cùng một điện thoại thì TikTok dễ biết chúng cùng một chủ. App **không bao giờ tự giải captcha**: gặp captcha thì nhắn bạn và chờ 15 phút cho bạn tự kéo.

### Lệnh nâng cao (không bắt buộc)

Vẫn dùng được bằng dòng lệnh. Mở cửa sổ lệnh trong thư mục, gõ `.venv\Scripts\activate`, rồi:

```
python -m tuvi.web                                # mở trang quản trị
python run.py accounts                            # xem danh sách tài khoản
python run.py login --account kenh2               # đăng nhập 1 tài khoản
python run.py proxy-test                          # kiểm tra proxy
python run.py make ngay --account kenh2           # làm thử theo giọng/kiểu của kenh2
python run.py make thang --chi Ngo --month 2027-01
python run.py produce                             # làm cả lô hôm nay
python run.py list                                # xem hàng chờ
python run.py serve                               # chạy tự động không cần trang quản trị
```

## 3. Cấu hình

Mọi cài đặt đều sửa trong trang quản trị (Cài đặt, Tài khoản). Cài đặt của bạn lưu ở `data/settings.yaml`, đè lên giá trị mặc định trong `config.yaml`.

**Thông tin kênh TikTok:** sau khi đăng nhập, phần mềm tự đọc @id, tên hiển thị, ảnh đại diện, số follower, lượt thích và số video của kênh, rồi điền @id vào ô "Tên kênh TikTok". Muốn cập nhật số liệu thì bấm **Cập nhật từ TikTok** ở trang Tài khoản (hoặc **Lấy từ TikTok** trong mục Sửa). Phần mềm mở Chrome của tài khoản ở chế độ ẩn khoảng 15 giây rồi tự đóng.

**AI viết lại câu chữ với Claude:** vào **Cài đặt > AI viết lại câu chữ**, chọn Anthropic Claude, chọn model, dán API key rồi bấm **Thử kết nối**. Nên dùng **Claude Sonnet 5.5** (mặc định): câu tiếng Việt tự nhiên, nhanh, mỗi video tốn khoảng 1–2 xu Mỹ. **Haiku 5.5** rẻ hơn nhiều, hợp khi làm rất nhiều video. **Opus 5.5** viết trau chuốt nhất nhưng giá gấp đôi Sonnet. Phần mềm gọi Claude ở mức suy nghĩ thấp và chỉ gửi phần lời mà kiểu video thật sự dùng, nên nhanh và ít tốn token. AI lỗi thì phần mềm tự dùng kịch bản gốc.

**Agent AI Claude (tự tìm trend + tự viết kịch bản):** vào **Cài đặt > Agent AI Claude**, bật lên (cần API key Claude ở mục trên). Mỗi sáng khi làm video, Claude Haiku 5.5 tìm trend tử vi trên web, rồi Claude (mặc định Sonnet 5.5) viết lại toàn bộ lời thoại bắt trend cho từng video. Ngày tháng, can chi vẫn do phần mềm tính; câu nào Claude tự thêm con số lạ sẽ bị bỏ, giữ câu gốc. Xem kết quả trend ở trang **Xu hướng > Tìm trend bằng Claude**.
Chi phí ước tính: tìm trend khoảng 500–1.000 đồng mỗi lần (kết quả dùng lại 12 giờ), viết kịch bản khoảng 300–500 đồng mỗi video với Sonnet, 10–20 đồng với Haiku. Phần mềm tắt chế độ suy nghĩ, dùng bộ nhớ đệm (prompt caching) và có **ngân sách tháng** (mặc định 5 USD): tiêu tới mức đó thì tự ngừng gọi Claude, video vẫn làm bằng kịch bản gốc. Chi phí thật của tháng hiện trong Cài đặt.

**Báo cáo hằng ngày qua Telegram:** vào **Cài đặt > Báo cáo Telegram** và làm theo 4 bước hướng dẫn ngay trên trang (tạo bot bằng @BotFather, dán mã bot, nhắn Start cho bot, bấm **Tìm chat ID** và **Gửi thử**). Mỗi tối (mặc định 22:30, phần mềm phải đang mở) bot gửi: số video đã làm và đã đăng của từng tài khoản, chi phí AI, các lỗi cần xử lý, và **tăng trưởng từng kênh** (follower, lượt thích, lượt xem các video mới nhất, tăng bao nhiêu so với hôm qua và 7 ngày trước, đạt bao nhiêu phần trăm mục tiêu 1.000 follower và còn khoảng bao nhiêu ngày). Đăng video lỗi thì bot nhắn ngay. Biểu đồ tăng trưởng từng kênh cũng hiện ở trang **Tổng quan**. Số liệu kênh được lưu mỗi ngày một lần, lúc phần mềm mở Chrome ẩn đọc số follower trước giờ gửi báo cáo.

**Kêu gọi cuối video (CTA):** mọi video đều kết thúc bằng một câu thầy nhắc thả tim, chia sẻ và theo dõi kênh, kèm thẻ kênh có nút "+ THEO DÕI" tự chuyển thành "ĐÃ THEO DÕI". Sửa câu đọc, chữ trên nút hoặc tắt ở **Cài đặt > Kêu gọi cuối video**. Mỗi tài khoản có thể đặt câu riêng trong **Tài khoản > Sửa**. Viết `{lich}` trong câu để phần mềm tự thay bằng "mỗi ngày" hoặc "mỗi tháng". Thẻ kênh lấy tên từ ô "Tên kênh TikTok" của tài khoản.

## 4. Cập nhật phần mềm

Phần mềm **tự cập nhật**, bạn không cần làm gì:
- Vài giờ một lần, phần mềm kiểm tra GitHub. Có bản mới thì nó tự tải về, tự cài thêm thư viện nếu cần, rồi tự khởi động lại. Việc này chỉ diễn ra lúc phần mềm đang rảnh (không đang làm video, không đang đăng). Tắt được trong **Cài đặt > Hệ thống > Tự động cập nhật**.
- Nếu bạn tự kéo code về (`git pull`, GitHub Desktop hay chép đè file), khoảng 1 phút sau phần mềm nhận ra code đã đổi và tự khởi động lại để chạy code mới. Nếu đang làm video, đang đăng hoặc đang mở Chrome, nó chờ xong việc rồi mới khởi động lại.
- Bấm đúp `AppTuVi.bat` lúc phần mềm đang chạy bản cũ thì bản cũ tự tắt và bản mới chạy thay.
- Muốn khởi động lại bằng tay: **Cài đặt > Hệ thống > Khởi động lại**.
- Muốn cập nhật ngay: **Cài đặt > Hệ thống > Kiểm tra ngay > Cập nhật ngay**. Trang quản trị tự tải lại khi xong.

Khi cập nhật, phần mềm giữ nguyên: cài đặt (`data/settings.yaml`), danh sách tài khoản (`accounts.yaml`), API key, video, nhật ký và phiên đăng nhập TikTok. File `config.yaml` chỉ chứa giá trị mặc định đi kèm code. Đừng sửa tay file này; muốn đổi gì thì sửa trong trang quản trị.

Bản cài bằng `git clone` cập nhật bằng git. Bản giải nén từ file zip cập nhật bằng cách tải bản zip mới nhất từ GitHub.

## 5. Lưu ý quan trọng

- **Nên để chế độ "Lưu nháp" trong 1–2 tuần đầu** (Tài khoản > Sửa > Khi tới giờ đăng). Vào TikTok xem lại từng video trước khi đăng, vì nội dung tử vi là để tham khảo và giải trí, bạn chịu trách nhiệm với nội dung đăng lên kênh.
- **Giao diện TikTok Studio thay đổi thường xuyên.** Nếu đăng lỗi, xem ảnh chụp màn hình trong `logs/` và file `logs/apptuvi.log`. Các bộ chọn nút bấm nằm ở đầu file `tuvi/tiktok.py` (mục `SEL` và `TEXTS`) để dễ sửa.
- **Nhiều tài khoản:** TikTok cấm dùng nhiều tài khoản để thổi phồng tương tác (tự like, tự share chéo, đăng trùng lặp). Mỗi kênh nên có nội dung và bản sắc riêng.
- **Điều khoản TikTok** hạn chế việc dùng công cụ tự động để truy cập nền tảng. Đăng tự động có rủi ro bị giới hạn hoặc khóa tài khoản. Hãy dùng một tài khoản bạn chấp nhận rủi ro đó và đừng đăng quá dày. Cách chính thức, ít rủi ro hơn là TikTok Content Posting API (cần đăng ký app với TikTok).
- **Nhãn AI:** tool cố bật "Nội dung do AI tạo" vì video dùng giọng AI. Nếu TikTok đổi giao diện khiến tool không bật được, log sẽ báo và bạn bật tay.
- **Tránh nội dung lặp:** các nền tảng hạn chế phân phối với video na ná nhau. Nên bật `llm` để câu chữ đa dạng hơn, thỉnh thoảng đổi giọng và màu sắc, và tự quay thêm video thật xen kẽ.

## 6. Cấu trúc thư mục

```
AppTuVi/
  AppTuVi.bat         BẤM FILE NÀY (mở trang quản trị)
  run.py              lệnh chính
  config.yaml         cấu hình chung
  accounts.yaml       danh sách tài khoản TikTok + proxy (tự tạo từ accounts.example.yaml)
  tuvi/amlich.py      âm lịch Việt Nam (thuật toán Hồ Ngọc Đức, múi giờ +7)
  tuvi/knowledge.py   con giáp, ngũ hành, hợp – xung – hại, giờ hoàng đạo
  tuvi/trends.py      tìm chủ đề hot
  tuvi/scriptgen.py   sinh kịch bản
  tuvi/llm.py         AI viết lại câu chữ (tùy chọn)
  tuvi/agent.py       Agent AI Claude: tìm trend trên web + viết kịch bản (tùy chọn)
  tuvi/audio.py       VieNeu-TTS, nhạc nền, trộn âm
  tuvi/thay.py        dựng hình kiểu "Thầy tử vi" (nhân vật, nhép miệng, phụ đề)
  tuvi/render.py      dựng hình kiểu "cosmic"
  tuvi/phone.py       gửi video sang điện thoại Android qua Telegram, nhận kết quả + số liệu
  android/            mã nguồn app Android AppTuVi Phone (GitHub tự build ra file APK)
  tuvi/composer.py    ghép video
  tuvi/tiktok.py      đăng TikTok
  tuvi/store.py       hàng đợi (SQLite)
  tuvi/accounts.py    đọc danh sách tài khoản, proxy
  tuvi/core.py        lõi điều khiển (dùng chung cho trang quản trị và dòng lệnh)
  tuvi/web/           trang quản trị (máy chủ + giao diện)
  tuvi/updater.py     tự cập nhật từ GitHub
  assets/             font (giấy phép OFL), emoji (Noto Emoji, OFL)
  output/             video đã làm (video đã đăng được tự xóa sau 24 giờ, đổi trong Cài đặt > Đăng TikTok)
  logs/               nhật ký, ảnh chụp lỗi
```
