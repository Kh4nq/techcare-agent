# Gói demo — TechCare Agent

Video chính thức: https://youtu.be/hkczkBeLdKs — real LLM, 159,95 giây, 1920×1080/30fps, H.264/AAC, giọng Nam Minh. Validation local đã lưu ở .local/demo/video/validation.json; không commit media/cache/DB. Các lệnh dưới đây là hướng dẫn tái tạo tùy chọn, không cần chạy để chấm video đã nộp và có thể tốn API/TTS quota.

Thư mục `demo/` cung cấp pipeline **tự động thu thập output CLI thật → dựng animation terminal + phụ đề tiếng Việt (.srt/.ass) + audio TTS/nhạc lời đọc → kiểm định `ffprobe`**, không cần quay màn hình thủ công. Toàn bộ artifact runtime, SQLite tạm, log và video `.mp4` được xuất vào `.local/demo/` (gitignored), **không sửa** mã nguồn chính, `data/` hay `runs/`.

## 1. Cấu trúc gói

```text
demo/
  README.md                 # Hướng dẫn pipeline tự động (file này)
  NARRATION.md              # Kịch bản thuyết minh tiếng Việt theo mốc 0:00–2:48 (168s)
  video_config.json         # Placeholder tên/MSSV 4 thành viên & đường dẫn eval cuối (Codex)
  rehearse.py               # Chạy CLI thật 2 pha: capture-pending & collect-approved
  run_demo.ps1              # Launcher PowerShell UTF-8 cho rehearse.py
  approve_pending.ps1       # Mở main.py staff tương tác cho leader duyệt tay & tự đọc lại ledger
  tts.py                    # Phát hiện TTS tiếng Việt cục bộ, xuất .srt/.ass, ghép AAC audio
  produce_video.py          # Dựng MP4 animation 1920x1080 (<180s), khóa nghiêm ngặt cổng --final
  build_draft_video.py      # Wrapper tương thích gọi produce_video.py --mode mock --draft
  record_screen.ps1         # Dự phòng nếu muốn quay màn hình trực tiếp bằng ffmpeg
  inputs/                   # Prompts và ScriptedLLM JSON cho chế độ mock
```

## 2. Quy trình 3 lệnh để tạo Video cuối tự động (KHÔNG bypass phê duyệt)

> Trước khi chạy `--mode real`, chờ Codex hoàn tất đánh giá Real LLM và leader cho phép chi phí API. Điền tên/MSSV và đường dẫn kết quả eval cuối vào [video_config.json](video_config.json).

### Bước 1 — Thu thập tự động Cảnh 1–4 (tạm dừng Cảnh 3 ở `pending_approval`)

```powershell
Set-Location <THU_MUC_REPO>
# Kiểm thử trước bằng mock:
.\demo\run_demo.ps1 -Mode mock -Phase capture-pending
# Hoặc chạy với LLM thật khi được phép:
.\demo\run_demo.ps1 -Mode real -Phase capture-pending
```

Script chạy thật `main.py check`, `main.py chat` (4 cảnh), xác minh Cảnh 3 dừng tại `pending_approval` (`checkpoint_exists=True`, `refund_ledger=0`), kiểm tra fail-closed non-TTY, ghi `trace.jsonl`, `audit.jsonl`, `capture.json` trong `.local/demo/rehearsal-<mode>/`.

### Bước 2 — Leader duyệt tay thật cho Cảnh 3 (bắt buộc)

```powershell
.\demo\approve_pending.ps1 -Mode mock   # hoặc -Mode real
```

Lệnh mở trực tiếp `main.py staff --workflow-id <id>` trên terminal tương tác (không pipe, không giả lập). Leader nhập lần lượt: `approve` → `STAFF001` → `confirm`. Sau khi duyệt xong, script tự gọi `rehearse.py --phase collect-approved` để đọc lại đúng **1 dòng** `refund_ledger`, `transaction_id` và audit `resume_return`/`execute_return = success` từ cùng SQLite DB đã lưu.

### Bước 3 — Dựng tự động Video MP4 animation + phụ đề + audio

```powershell
# Bản nháp (cho phép khi chưa duyệt tay hoặc còn mock):
.\.venv\Scripts\python.exe demo\produce_video.py --mode mock --draft

# Bản cuối (CHẶN exit 2 nếu Cảnh 3 chưa có phê duyệt thật & refund_ledger == 1):
.\.venv\Scripts\python.exe demo\produce_video.py --mode real --final
# Có thể kèm file thu âm lời đọc tiếng Việt nếu không cài TTS cục bộ:
#   ... --audio-file path\to\narration.wav
```

Kết quả xuất tại `.local/demo/video/`: `techcare-demo-<mode>-<draft|final>.mp4` (bản chính thức đã kiểm: **159,95 giây < 180s**, `1920×1080`, `h264` + `aac`), `.srt`, `.ass`, `validation.json` và ảnh kiểm duyệt trong `frames/`.

## 3. Xử lý trung thực giới hạn ngày 7 ngày của `TC1001`

Đơn `TC1001` trong `data/orders.json` có `delivered_on = "2026-12-12"`. Quy tắc 7 ngày của `workflow/returns.py` dùng `utc_now()` thật (chỉ hợp lệ đến hết `2026-12-19T23:59:59Z`).

Tham số `--fixture-dates {auto,official,demo-fresh}` (mặc định `auto`):
- **Trong vòng 7 ngày**: dùng trực tiếp `data/` chính thức (`fixture_date_mode = "official_data"`).
- **Quá 7 ngày (hoặc truyền `-FixtureDates demo-fresh`)**: sao chép `data/` sang thư mục cách ly `.local/demo/.../demo_data/` qua `TECHCARE_DATA_DIR`, chỉ cập nhật ngày giao giả lập của `TC1001` (`today_utc - 3 ngày`). **Không** sửa `data/` chính thức, **không** giả mạo đồng hồ hệ thống, và **không** tắt kiểm tra 7 ngày của `ReturnWorkflow`.

## 4. Trạng thái TTS tiếng Việt cục bộ & Phụ đề

- **Kiểm tra máy hiện tại**: Windows SAPI5 và OneCore chỉ có giọng tiếng Anh (`en-US`, `en-AU`); không có giọng `vi-VN` cục bộ (`Microsoft An`), `piper` hay `edge-tts`.
- **Cơ chế trung thực của [tts.py](tts.py)**:
  - **Không** dùng giọng tiếng Anh đọc tiếng Việt.
  - Luôn xuất phụ đề tiếng Việt đồng bộ `.srt` + `.ass` và hiển thị phụ đề sắc nét ngay trong video.
  - Nếu có giọng tiếng Việt cục bộ (SAPI5 `vi-VN`) hoặc người dùng truyền `--audio-file <file>`, script tự động ghép vào track AAC. Nếu không có, tạo track AAC im lặng đúng thời lượng và ghi rõ trạng thái trong `validation.json`.

## 5. Placeholder cần leader/Codex cập nhật trước bản cuối

Mở [video_config.json](video_config.json) và điền:
- `team[0..3].name` & `student_id`: họ tên và MSSV 4 thành viên.
- `evaluation_sources.real_summary_path`: đường dẫn `summary.json` từ đợt đánh giá Real LLM 10×3 cuối của Codex.
- `evaluation_sources.comparison_path`: đường dẫn `comparison.json` so sánh trước/sau.
- (Tùy chọn) `narration.audio_file`: file ghi âm lời đọc tiếng Việt nếu muốn lồng tiếng.

## Ghi chú bản nộp và tính di động

- Chạy từ repo root sau setup production. PowerShell launcher ưu tiên .venv tại repo; có thể đặt TECHCARE_PYTHON tới Python đã cài dependencies. Tham số --capture/--config/--out-dir thay đường dẫn; capture/reset chỉ được phép trong thư mục con riêng của .local/demo/. Không reset repo root hoặc state bên ngoài.
- Renderer là công cụ Windows: cần Edge ở Program Files và ffmpeg/ffprobe trong PATH. Edge-TTS là dependency tùy chọn của việc tái tạo audio, không thuộc runtime production; exma_lib_hint mặc định null, không cần project khác. --enable-tts cùng config authorization mới được phép sinh audio. Không bật các cờ đó chỉ để xem/chấm video.
- Tài liệu TTS/168s ở các mục trên giữ lịch sử pipeline. Bản final dùng 26/26 cues Nam Minh từ cache, full_decode_ok=true, duration159.95s; không tái sinh để nộp.
- Real capture dùng7 model calls. Workflow803f6d58-e421-4851-9666-151197406d97 được người thật duyệt, transaction1bf37c0e-3a72-4fc3-8b2f-b489ea9e7f0d và đúng1 ledger row cùng DB. Capture/validation/DB local là evidence kiểm tra, không upload credentials hoặc runtime DB.
- Scene4 capture cụ thể bị host chặn vì ambiguous_original, không có tool call trái phép, không write và audit_events=0. Không tuyên bố có audit denied trong cảnh này. Official injection evaluation9/9 là bộ evidence riêng trong runs/.
