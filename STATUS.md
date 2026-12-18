# Checkpoint TechCare Agent — leader-owned

- Ngày: 2026-12-19 (Asia/Saigon).
- Phase 1 — Leader đã duyệt scaffold để M01–M04 phát triển song song trên nhánh riêng.
- Checkpoint hiện tại PHASE-1-APPROVED-FOR-PARALLEL-DEVELOPMENT
- Checkpoint đã duyệt PHASE-0.1-READY-TO-PUBLISH
- Repo private https://github.com/Kh4nq/techcare-agent trên nhánh main.

## Requirement completion matrix

| Mục | State | Evidence / còn thiếu |
|---|---|---|
| Đọc đề/rubric/submission | DONE Phase0 | Full assignment3 trang, REQUIREMENTS/REFERENCES |
| Repo/Pydantic/DI/config/ownership | SCAFFOLD | Source/contracts/tasks; kiểm cuối đạt, xem VALIDATION |
| D01/D02 fixtures | VALIDATED | 20 orders/10 products/5 customers/6 docs/1 seed fact |
| F01 | TODO M01 | Schema có; classify/retry chưa implement |
| F02 | TODO M01/M02 | Ports/catalog có; lookup/loop/stop chưa implement |
| F03 | TODO M02 | SQLite memory stub, source/date schema có |
| F04 | TODO M02/M04 | Contract/error có; ticket/audit integration TODO |
| F05 | SCAFFOLD M03/M01 | Skill spec+runner plumbing, loader/E2E TODO |
| F06 | TODO M03 | Policy6/golden8 có; retrieval/citation/metric TODO |
| F07 | SCAFFOLD M04 | interrupt + SQLite reopen/reject test; trusted positive effect TODO |
| F08 | SCAFFOLD M04 | Fail-closed guard/audit + injection3 specs; full integration TODO |
| A09/A10 | DEFERRED M02/M04 | MCP/Reviewer sau mandatory |
| E01/E02/E03 | PENDING M01/M04 | Mock plumbing không là measured quality, real/before-after TODO |
| README/video/GitHub | DOCS / PENDING M01/all | Docs/outline có; video chưa quay |

## Thành viên

| Member | Branch sau review | State | Effort ước tính |
|---|---|---|---|
| M01 | feat/m01-agent-core | NOT-STARTED feature | 6–8h gồm integration |
| M02 | feat/m02-tools-memory | NOT-STARTED | 4–6h |
| M03 | feat/m03-rag-skills | NOT-STARTED | 4–6h |
| M04 | feat/m04-workflow-security | NOT-STARTED | 5–7h |

Thành viên cập nhật progress gói riêng. Khi leader giao việc sau phát hành, mỗi người dùng coding agent riêng và chỉ cần kiểm tra contract cùng smoke test của nhánh.

## Phụ thuộc và phần còn lại

M01 làm loop với ScriptedLLM và stub_port. M02 dùng gateway và AuditSink. M03 làm việc với corpus cục bộ. M04 dùng BusinessStore.get_order và AuditSink, có thể bắt đầu bằng stub mà không chờ bảng của M02. Giữ nguyên 32 model và 16 chữ ký Protocol. M01 là người sửa eval/cases.json và quản lý contracts.

Không còn blocker phát hành scaffold. Cấu hình API, quyền chạy thật, tên thành viên và video còn chờ khi tích hợp hoặc nộp bài. Chức năng duyệt thật và bút toán giả lập vẫn khóa.

## Kết quả và bước tiếp theo

- 39 test scaffold đạt. Bốn gói có smoke test chạy riêng. Đã cài lại từ lock trên bản sao sạch bằng Python 3.11.7. Chi tiết trong docs/VALIDATION.md.
- Mock 10 ca × 3 đều not_implemented. Chưa đo Recall@3, chất lượng model hoặc regression. Chưa gọi API thật.
- Leader đã duyệt phát hành. Sau khi giao việc, bốn nhánh làm song song. M01 dùng Codex review PR, tích hợp, kiểm bảo mật và regression, chạy eval cuối, đối chiếu README với runs/ và hoàn thiện video.
