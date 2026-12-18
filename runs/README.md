# Artifact chạy cục bộ

`python -m eval.runner --mode mock --k 3` tạo `mock/<timestamp-id>/` với manifest, summary, results và trace/audit JSONL từng lượt. Phase 0 ghi 30 `not_implemented`, exit 1; đây không là baseline chất lượng. `real/` chỉ dùng sau triển khai và khi leader cho phép API.

Raw runs bị Git ignore. Trước nộp, leader sanitize dữ liệu/secret, thêm ngoại lệ Git cho đúng bộ artifact JSON/JSONL đã duyệt **dưới runs/** rồi commit khi được phép; README phải khớp artifact. Không force-add log thô. Hướng dẫn chi tiết ở docs/EVALUATION.md. Không trộn mock/real hoặc ghi đè baseline.
