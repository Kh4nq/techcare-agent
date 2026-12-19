# Checkpoint TechCare Agent — leader-owned

- Ngày: 2026-12-19 (Asia/Saigon).
- Phase 3.1 — Đã audit độc lập M04 và tích hợp M01 + M04.
- Checkpoint hiện tại INTEGRATION-M01-M04-DONE.
- PR #1 merge commit 8675bf8e8dae10af503e9feff3f9f4da1e5e81c8.
- PR #2 merge commit 0b651a50eec9318ab86b6cde0fd10294241150aa.
- Local main đã fast-forward từ origin/main và chạy post-merge validation.
- Repo private https://github.com/Kh4nq/techcare-agent.

## Requirement completion matrix

| Mục | State | Evidence / còn thiếu |
|---|---|---|
| Đọc đề/rubric/submission | DONE Phase0 | Full assignment3 trang, REQUIREMENTS/REFERENCES |
| Repo/Pydantic/DI/config/ownership | VALIDATED | 32 schema & 16 Protocol giữ nguyên v1; test_handoff/test_scaffold đạt |
| D01/D02 fixtures | VALIDATED | 20 orders/10 products/5 customers/6 docs/1 seed fact |
| F01 | DONE M01 (mock-tested) | `agent/core.py`, `agent/llm.py`; 20 tests trong `test_m01_core.py` và `test_m01_eval.py` đạt; chờ real LLM |
| F02 | PARTIAL (M01 DONE / TODO M02) | Loop, budget, repeat detection, dispatch xong ở M01; chờ business/gateway M02 |
| F03 | PARTIAL (M01 DONE / TODO M02) | Host provenance & memory flow xong ở M01; chờ `SQLiteMemoryStore` M02 |
| F04 | TODO M02/M04 | M01 loop hỗ trợ retry idempotent & structured error; chờ handler/store M02/M04 |
| F05 | PARTIAL (M01 DONE / TODO M03) | Runner/skill trace span xong ở M01; chờ `skills/loader.py` M03 |
| F06 | PARTIAL (M01 DONE / TODO M03) | Policy flow buộc `CitationVerifier` & taint xong ở M01; chờ retriever/verifier/Recall@3 M03 |
| F07 | VALIDATED M01+M04 với M02/M03 mocks | Approve/reject, persisted request, checkpoint thread_id, process restart, replay và một ledger effect đã kiểm. Cần ghép DB M02 và policy M03 cuối |
| F08 | PARTIAL (M01 DONE / TODO M04/M02) | Host allowlist/taint, chặn tự duyệt giả, lọc secret xong ở M01; chờ tích hợp cuối M02/M03 |
| A09/A10 | DEFERRED M02/M04 | MCP/Reviewer sau mandatory |
| E01/E02/E03 | PARTIAL (M01 runner/oracle DONE / PENDING integration) | Runner/oracle/compare đã audit, persistence chờ integration; chạy thực tế với M02–M04 hiện 30 not_implemented; real eval & before/after cuối PENDING |
| README/video/GitHub | DOCS / PENDING M01/all | Docs/outline có; video & số liệu runs/ cuối chờ sau tích hợp |

## Thành viên

| Member | Branch sau review | State | Effort ước tính |
|---|---|---|---|
| M01 | feat/m01-agent-core | MERGED PR #1 | 6–8h gồm integration |
| M02 | feat/m02-tools-memory | IN-PROGRESS (độc lập) | 4–6h |
| M03 | feat/m03-rag-skills | IN-PROGRESS (độc lập) | 4–6h |
| M04 | feat/m04-workflow-security | MERGED PR #2, audit độc lập đạt | 5–7h |

Thành viên cập nhật progress gói riêng. Khi leader giao việc sau phát hành, mỗi người dùng coding agent riêng và chỉ cần kiểm tra contract cùng smoke test của nhánh.

## Kết quả Phase 3.1

- M04 độc lập đạt 69 tests. M04 và integration đạt 75 tests. Full suite trước merge đạt 132 tests.
- Sau merge trên main đạt 132/132 tests trong 24.49s. main.py check đạt, provider_calls=0.
- Lỗi mức cao đã sửa là CLI/eval tạo decision không có provenance hoặc request không đúng payload M04 đã lưu. Host dùng pending_request để đọc dữ liệu persisted và read_staff_decision để cấp authority. Shared schemas/ports và dependencies giữ nguyên.
- Hai scaffold tests lỗi thời đã cập nhật để kiểm FORBIDDEN/no execution và noninteractive approval bị chặn. Có thêm sáu integration tests, gồm approve/reject từ process mới và runner đọc ledger/checkpoint thật với mocks M02/M03.
- Fix commits 3f421a0 và 54fd1cc. Giữ nguyên contributor commits và attribution, không force-push.
- Mock run runs/mock/20261219T040522Z-0584a1a3/ vẫn 30 not_implemented, feature_metrics=null, exit 1. Chưa có số đo toàn hệ thống hoặc API thật.

## Phụ thuộc và giới hạn còn lại

M02 cần ghép database orders/inventory/tickets và memory. Không mở nested write transaction từ get_order trong lúc M04 giữ BEGIN IMMEDIATE. M03 cung cấp retriever, citation verifier, skill loader và Recall@3. Audit/security và ba injection cases phải chạy lại toàn hệ thống sau khi hai module này có code thật.

M04 có refund_ledger và approval transaction thật trong SQLite local, workflow_id trùng checkpoint thread_id. Staff registry chỉ là trusted local demo, không authentication production. Restart cần quyết định tương tác mới, không chấp nhận decision JSON cũ.

Audit attempt thất bại chặn write. Nếu mất log outcome hoặc lỗi checkpoint sau business commit, caller đọc lại/retry idempotent; không giả định rollback dữ liệu đã commit. Physical-condition/FINAL-SALE cần nhân viên xác nhận vì schema đơn chưa có các trường này. Optional Reviewer F10 chưa triển khai.

## Bước tiếp theo

Tiếp nhận PR M02/M03, kiểm schema SQLite và ports, chạy integration/regression/security và eval k>=3, Recall@3, controlled before/after. Hoàn thiện README/video từ bằng chứng thật. Checkpoint này chỉ xác nhận M01+M04, không xác nhận toàn đồ án.
