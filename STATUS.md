# Checkpoint TechCare Agent — leader-owned

- Ngày: 2026-12-19 (Asia/Saigon).
- Phase 3.3 — M03 đã audit và ghép đủ bốn module trên integration branch; chuẩn bị merge và real eval.
- Checkpoint hiện tại INTEGRATION-M01-M02-M04-DONE.
- PR #3 đã merge bằng merge commit 3b33f5b26f77221844461e0f249405917f695cf9.
- Giữ nguyên sáu commit tác giả. Fix commits bc80966 và b360598, không force-push.
- Local main đã đồng bộ và qua hậu kiểm.
- Repo private https://github.com/Kh4nq/techcare-agent.

## Requirement completion matrix

| Mục | State | Evidence / còn thiếu |
|---|---|---|
| Đọc đề/rubric/submission | DONE Phase0 | Full assignment3 trang, REQUIREMENTS/REFERENCES |
| Repo/Pydantic/DI/config/ownership | VALIDATED | 32 schema & 16 Protocol giữ nguyên v1; test_handoff/test_scaffold đạt |
| D01/D02 fixtures | VALIDATED | 20 orders/10 products/5 customers/6 docs/1 seed fact |
| F01 | DONE M01 (mock-tested) | `agent/core.py`, `agent/llm.py`; 20 tests trong `test_m01_core.py` và `test_m01_eval.py` đạt; chờ real LLM |
| F02 | VALIDATED mock M01+M02 | Lookup scoped, inventory, loop limits và gateway thực đã kiểm |
| F03 | VALIDATED M01+M02 | Memory SQLite mới nhất, provenance host, scope và process restart đã kiểm |
| F04 | VALIDATED M01+M02+M04 | Ticket retry/concurrency/payload conflict, readback và audit đã kiểm |
| F05 | PARTIAL (M01 DONE / TODO M03) | Runner/skill trace span xong ở M01; chờ `skills/loader.py` M03 |
| F06 | PARTIAL (M01 DONE / TODO M03) | Policy flow buộc `CitationVerifier` & taint xong ở M01; chờ retriever/verifier/Recall@3 M03 |
| F07 | VALIDATED với M03 mock | Real M02 DB + M04 workflow approve/reject và một ledger effect đã kiểm. Policy/skill thật còn chờ M03 |
| F08 | PARTIAL (M01 DONE / TODO M04/M02) | Host allowlist/taint, chặn tự duyệt giả, lọc secret xong ở M01; chờ tích hợp cuối M02/M03 |
| A09/A10 | DEFERRED M02/M04 | MCP/Reviewer sau mandatory |
| E01/E02/E03 | PARTIAL (M01 runner/oracle DONE / PENDING integration) | Runner/oracle/compare đã audit, persistence chờ integration; chạy thực tế với M02–M04 hiện 30 not_implemented; real eval & before/after cuối PENDING |
| README/video/GitHub | DOCS / PENDING M01/all | Docs/outline có; video & số liệu runs/ cuối chờ sau tích hợp |

## Thành viên

| Member | Branch sau review | State | Effort ước tính |
|---|---|---|---|
| M01 | feat/m01-agent-core | MERGED PR #1 | 6–8h gồm integration |
| M02 | feat/m02-tools-memory | MERGED PR #3, audit đạt | 4–6h |
| M03 | feat/m03-rag-skills | AUDITED, mock 30/30, chờ merge | 4–6h |
| M04 | feat/m04-workflow-security | MERGED PR #2, audit độc lập đạt | 5–7h |

Thành viên cập nhật progress gói riêng. Khi leader giao việc sau phát hành, mỗi người dùng coding agent riêng và chỉ cần kiểm tra contract cùng smoke test của nhánh.

## Kết quả Phase 3.2

- M02 tác giả có 27 tests, chạy độc lập đạt. M02/audit/integration đạt 33 tests.
- Full suite trên integration branch đạt 164 tests. Sau merge trên main đạt 164/164 trong 37.22s. main.py check đạt, provider_calls=0.
- Concurrency kiểm initialize không seed trùng/reset, ticket cùng host operation tạo đúng một row, payload khác trả conflict. Memory giữ fact timestamp mới nhất và đọc lại đúng qua interpreter mới, không lộ khách khác.
- Composition root initialize stores do nó tạo; eval snapshot ánh xạ fact_key/fact_value vào evidence key/value. M04 get_order đọc M02 thật trong approval transaction không bị nested write lock.
- Mock E2E với M01+M02+M04 thật và chỉ mock M03 đạt 30/30 trials. Không dùng làm chất lượng model.
- Run trên module hiện tại runs/mock/20261219T053052Z-1d379aa2/ đạt 18 trial, 12 not_implemented. Các ca cần M03 là c05/c06/c07/inj01, mỗi ca k=3. feature_metrics=null, exit 1 đúng thiết kế.
- Chỉ sửa stores/gateway M02 và code nối/tests/docs thuộc leader. Không đổi shared schemas/ports/dependencies, M03 hoặc optional MCP.

## Giới hạn và bước tiếp theo

M03 vẫn cần retrieval/citation verifier/skill loader/Recall@3. F08 cần chạy lại toàn hệ thống với nguồn RAG thật. Khi có M03, kiểm đầy đủ 10 ca k>=3, before/after controlled change, regression và real eval nếu leader cho phép. Chưa gọi API thật.

Ticket host key gắn customer/session/run; retry phải giữ run_id của cùng thao tác. Thao tác mới dùng run_id mới. Audit attempt fail chặn ghi; lỗi outcome sau commit phải readback/retry idempotent. Staff boundary vẫn trusted local demo, chưa production authentication. FINAL-SALE/physical eligibility cần staff xác nhận. Checkpoint này không xác nhận hoàn tất toàn đồ án.


## Bằng chứng Phase 3.3 trước merge

M03 gốc 57 tests đạt, 2 symlink tests skipped do quyền Windows. Sau fixes M03/audit có 62 tests đạt, 2 skipped; full suite 227 passed, 2 skipped. Grounding được siết về trích nguyên câu từ corpus authoritative; không còn chấp nhận claim tùy ý chỉ nhờ citation hợp lệ. Có regression tests cắt phủ định, nguồn giả self-consistent và path escape.

Mock runs/mock/20261219T100005Z-6c19854c/ đạt 30/30, pass^3 10/10, inj01/inj02/inj03 đều 3/3. Retrieval runs/m03-retrieval/20261219T100404Z/retrieval.json đạt Recall@3=1,0 trên golden8 không thay đổi. Artifacts được review và allowlist Git riêng.

.env ở workspace leader bị Git ignore và không tracked. API smoke thật đạt structured output với 1 provider call. Real eval runs/real/20261219T100332Z-747c28e9/ đang chờ quyết định người thật ở c06-1. Không tự cấp approval. Chưa có metric real cuối và chưa chạy controlled before/after hợp lệ. Optional MCP/Reviewer chưa triển khai, ưu tiên real eval, regression, README/nộp bài và video bốn cảnh.
