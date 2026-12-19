# Checkpoint TechCare Agent — leader-owned

- Ngày: 2026-12-19 (Asia/Saigon).
- Phase 2 — M01 đã hoàn tất triển khai Agent Core, CLI và Eval/Oracle trên nhánh `feat/m01-agent-core` (đã được leader duyệt publication, chờ tích hợp qua PR).
- Checkpoint hiện tại M01-APPROVED-FOR-PUBLICATION (trên `feat/m01-agent-core`; `main` vẫn giữ PHASE-1-APPROVED-FOR-PARALLEL-DEVELOPMENT)
- Checkpoint đã duyệt PHASE-1-APPROVED-FOR-PARALLEL-DEVELOPMENT
- Repo private https://github.com/Kh4nq/techcare-agent trên nhánh main.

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
| F07 | PARTIAL (M01 DONE / TODO M04) | Host submit-once + staff CLI tách riêng xong ở M01; chờ `ReturnWorkflow`/ledger/staff M04 |
| F08 | PARTIAL (M01 DONE / TODO M04/M02) | Host allowlist/taint, chặn tự duyệt giả, lọc secret xong ở M01; chờ tích hợp full M02–M04 |
| A09/A10 | DEFERRED M02/M04 | MCP/Reviewer sau mandatory |
| E01/E02/E03 | PARTIAL (M01 runner/oracle DONE / PENDING integration) | Runner/oracle/compare đã audit, persistence chờ integration; chạy thực tế với M02–M04 hiện 30 not_implemented; real eval & before/after cuối PENDING |
| README/video/GitHub | DOCS / PENDING M01/all | Docs/outline có; video & số liệu runs/ cuối chờ sau tích hợp |

## Thành viên

| Member | Branch sau review | State | Effort ước tính |
|---|---|---|---|
| M01 | feat/m01-agent-core | M01-APPROVED-FOR-PUBLICATION (PR vào main, chưa merge) | 6–8h gồm integration |
| M02 | feat/m02-tools-memory | IN-PROGRESS (độc lập) | 4–6h |
| M03 | feat/m03-rag-skills | IN-PROGRESS (độc lập) | 4–6h |
| M04 | feat/m04-workflow-security | IN-PROGRESS (độc lập) | 5–7h |

Thành viên cập nhật progress gói riêng. Khi leader giao việc sau phát hành, mỗi người dùng coding agent riêng và chỉ cần kiểm tra contract cùng smoke test của nhánh.

## Phụ thuộc và phần còn lại

M01 đã hoàn thiện `OpenAICompatibleClient`, `HelpdeskAgent`, `build_agent`, CLI (`check`/`chat`/`staff`) và `eval/` (runner/verifiers/compare) mà không thay đổi bất kỳ contract nào trong `common/`. Tích hợp toàn hệ thống đang chờ nhánh M02, M03, M04 hoàn tất và gửi PR để M01 review.

Cấu hình LLM API trường cung cấp, quyền chạy real eval, tên thành viên và video vẫn chờ bước tích hợp/nộp bài; chưa gọi API thật hoặc để lộ secret.

## Kết quả independent audit M01

- Ban đầu chạy độc lập đạt 14 targeted và 52 full tests. Sau sửa đạt 20 targeted và 58 full tests.
- Không sửa shared contracts hoặc phần việc M02–M04.
- Đã sửa budget, taint, guard/pairing, secret handling, real staff approval và oracle thiếu bằng chứng. Chi tiết và SQLite checklist ở mục 15 gói M01.
- Mock run runs/mock/20261218T180857Z-eecdbc60/ ghi 30 not_implemented, feature_metrics=null, exit 1. Chưa gọi API thật.
- Harness in-memory có 6 trial fail vì không chứng minh memory/checkpoint reopen. Không công bố 30/30 thành công hoặc metric chất lượng từ harness đó.
- Không còn blocker riêng cho xuất bản nhánh M01 sau leader duyệt. SQLite/persistence qua process/ledger/approval/audit và eval hệ thống cuối chờ tích hợp M02–M04.
- Leader đã duyệt publication M01. Commit và PR chỉ gồm phần đã audit cùng cập nhật trạng thái này. Chờ tích hợp M02–M04, chưa merge vào main.

Publication được chia ba commit agent/CLI, eval cùng tests tương ứng, và docs. Tổng targeted vẫn 20, full suite 58. Chờ PR review và tích hợp, chưa merge.
