# Thông tin nộp bài — TechCare Agent

- Project: TechCare Agent — Agentic Engineering.
- Repository: https://github.com/Kh4nq/techcare-agent
- Video chính thức: https://youtu.be/hkczkBeLdKs (159,95 giây, dưới3 phút).
- 24120063 — Nguyễn Quốc Huy
- 24120189 — Nguyễn Phước Khang
- 24120353 — Phạm Trung Kiên
- 24120005 — Huỳnh Nguyên Phát

## Evidence và trạng thái

F01–F08 có implementation/tests/state/trace. Official real30/30, pass³10/10, ba injection9/9, Recall@3=1,00/golden8. Production262 passed/2 skipped đã verified tại86d3bd4; PR7 chỉ demo package, production code và dependencies không đổi. Không chạy lại eval/test suite/video/TTS trong submission pass.

Run official: runs/real/20261219T152549Z-d12c2e7b/summary.json. Focused before/after intent0/1→1/1, n=1 mỗi arm, không full-suite regression proof; đây là hạn chế rubric E03 được công bố, không bảo đảm điểm tối đa. F09/F10 chưa triển khai.

Video real7 calls, human approval trên cùng persisted workflow, ledger đúng1 row. Scene4 host-boundary blocked,0 unauthorized writes,0 audit events trong capture này; không mô tả audit-denied không có thật. Validation local đã được đối chiếu mà không regenerate.

## Việc leader thực hiện trên kênh lớp

1. Gửi chính xác hai URL repository/video ở trên cùng thông tin nhóm.
2. Repo hiện private: kiểm tra người chấm đã có quyền đọc; chỉ leader cấp quyền/đổi visibility khi được yêu cầu. Submission pass này không thay quyền.
3. Mở video bằng tài khoản phù hợp/ẩn danh để kiểm tra quyền xem và playback. Công cụ web không truy cập được YouTube ở lần kiểm tra này; link chính thức do leader cung cấp, local validation đã xác minh.
4. Nếu cần tái lập, dùng README và Python3.11/lock; real evaluation tốn quota và cần staff tương tác. Không gửi .env, runtime DB, cache, media hoặc reference materials.

SUBMISSION-READY là trạng thái chuẩn bị repository/documentation, không có nghĩa đã gửi bài lên hệ thống lớp hoặc bảo đảm điểm số.
