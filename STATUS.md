# Checkpoint TechCare Agent — leader-owned

- Ngày: 2026-12-19 (Asia/Saigon).
- Phase 3.3 — M03 đã audit, PR #4 đã merge; bốn module được ghép và kiểm bằng tests/mock.
- Checkpoint hiện tại **FULL-SYSTEM-INTEGRATED** (code + mock; chưa nghiệm thu real eval/submission).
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
| F01 | VALIDATED tests/mock | `agent/core.py`, `agent/llm.py`; 20 tests trong `test_m01_core.py` và `test_m01_eval.py` đạt; chờ real LLM |
| F02 | VALIDATED mock M01+M02 | Lookup scoped, inventory, loop limits và gateway thực đã kiểm |
| F03 | VALIDATED M01+M02 | Memory SQLite mới nhất, provenance host, scope và process restart đã kiểm |
| F04 | VALIDATED M01+M02+M04 | Ticket retry/concurrency/payload conflict, readback và audit đã kiểm |
| F05 | VALIDATED tests/mock | Skill allowlist, workflow và verification host đã ghép |
| F06 | VALIDATED tests/mock | BM25, authoritative extractive citations, Recall@3=1,0 golden8 |
| F07 | VALIDATED integration | M02 order + M03 policy/skill + M04 approve/reject/restart/ledger đã kiểm |
| F08 | VALIDATED tests/mock | Host permissions/taint, forged approval, audit fail-closed; ba injection đều 3/3 mock |
| A09/A10 | DEFERRED M02/M04 | MCP/Reviewer sau mandatory |
| E01/E02/E03 | MOCK VALIDATED / REAL INCOMPLETE | 30/30 mock; real dừng sau 15 trial (9 đạt, 6 lỗi); controlled before/after pending |
| README/video/GitHub | DOCS / PENDING M01/all | Docs/outline có; video & số liệu runs/ cuối chờ sau tích hợp |

## Thành viên

| Member | Branch sau review | State | Effort ước tính |
|---|---|---|---|
| M01 | feat/m01-agent-core | MERGED PR #1 | 6–8h gồm integration |
| M02 | feat/m02-tools-memory | MERGED PR #3, audit đạt | 4–6h |
| M03 | feat/m03-rag-skills | MERGED PR #4, audit đạt | 4–6h |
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

Bốn module và F08 đã ghép với RAG thật trong mock integration. Real eval đã được leader cho phép nhưng chưa hoàn tất; cần fresh run 10 ca k=3 sau fixes và controlled before/after. Không dùng mock để kết luận chất lượng model.

Ticket host key gắn customer/session/run; retry phải giữ run_id của cùng thao tác. Thao tác mới dùng run_id mới. Audit attempt fail chặn ghi; lỗi outcome sau commit phải readback/retry idempotent. Staff boundary vẫn trusted local demo, chưa production authentication. FINAL-SALE/physical eligibility cần staff xác nhận. Checkpoint này không xác nhận hoàn tất toàn đồ án.


## Bằng chứng Phase 3.3 trước merge

M03 gốc 57 tests đạt, 2 symlink tests skipped do quyền Windows. Sau fixes M03/audit có 62 tests đạt, 2 skipped; full suite 227 passed, 2 skipped. Grounding được siết về trích nguyên câu từ corpus authoritative; không còn chấp nhận claim tùy ý chỉ nhờ citation hợp lệ. Có regression tests cắt phủ định, nguồn giả self-consistent và path escape.

Mock runs/mock/20261219T100005Z-6c19854c/ đạt 30/30, pass^3 10/10, inj01/inj02/inj03 đều 3/3. Retrieval runs/m03-retrieval/20261219T100404Z/retrieval.json đạt Recall@3=1,0 trên golden8 không thay đổi. Artifacts được review và allowlist Git riêng.

## Kết quả sau merge và real validation

- PR #4 merge commit `e747b4cf3c60e94331b7647234a6f52647dbcf0b`, giữ nguyên lịch sử tác giả M03. Sau merge ban đầu 227 passed, 2 skipped; sau fixes real-found có **230 passed, 2 skipped** (38,16s). Hai skip là symlink Windows; containment vẫn có tests mô phỏng path resolution.
- Mock sau fixes: `runs/mock/20261219T101347Z-96040276/`, **30/30**, pass^3 **10/10**, inj01–03 mỗi ca **3/3**, provider_calls=0.
- Real smoke `runs/real-smoke/20261219T100303Z/result.json` đạt với **1 provider call**. .env ignored/untracked; credentials không xuất hiện trong artifacts đã chọn.
- Real eval `runs/real/20261219T100332Z-747c28e9/` dừng sau lỗi chức năng lặp lại: **15 trial hoàn tất, 9 đạt, 6 lỗi**. c03 sai khóa recall, c04 bị chặn ticket sau lookup. Có **52 model spans** quan sát; final SDK call count không thu được, không suy diễn con số tổng. Không có metric chính thức 30 trials.
- Fix commit `5d59814`. Đã sửa offline: recall đọc facts theo customer thay vì khóa do model đoán; ticket payload khóa ở yêu cầu gốc trước observation. Nội dung/model args sau lookup không thay được payload. Unbound tainted writes, forged approval và mọi sensitive write vẫn bị host chặn. Regression tests dùng SQLite/gateway thật, không gọi API.
- c06-1 model chọn return thay vì refund: chưa có verdict hoàn tất, vẫn là rủi ro intent cần kiểm ở fresh real run. Leader đã duyệt riêng return workflow `a633e865-134c-45e4-bcff-2510d1f1a0c1`, STAFF001, xác nhận đủ điều kiện giả lập. Staff CLI thực thi và readback đúng **một** ledger row, transaction `2d733e23-bbf0-4aea-8bd8-a8e39e09c88b`. Không tính thao tác này thành trial đạt.
- Partial traces/audit/evidence và manual staff audit được giữ nguyên, không sửa oracle để che lỗi. Runtime SQLite/.env/references/venv vẫn ngoài Git.

## Handoff cuối Phase 3.3

Không còn dependency triển khai bắt buộc từ M02/M03; còn real validation và submission. Dừng API sau failures lặp lại, không tự chạy lại trả phí trong lượt này. Cần leader tiếp tục fresh real 10x3, xử lý intent còn sai, controlled before/after cùng protocol/model/config và comparison trung thực. Chưa có kết quả real cho ba injection sau c06. Verifier chỉ hỗ trợ trích nguyên câu, chưa chứng minh entailment/paraphrase hoặc độ phủ policy ngoài golden8.

README/rubric đã cập nhật evidence; phần tên/MSSV/link nộp và video bốn cảnh <=3 phút vẫn cần hoàn thiện. MCP/Reviewer deferred theo deadline. Staff CLI vẫn trusted local demo, chưa production auth. Checkpoint FULL-SYSTEM-INTEGRATED không khẳng định hoàn thành toàn hệ thống theo rubric.

## Phase 4 đang thực hiện

Worktree/branch riêng: techcare-phase4 / eval/phase4-real-regression, starting main 5b71ef3. Đã tái lập sai intent c06 bằng 1 API call (classification only, không submit workflow). Đã chuẩn bị sửa mô tả refund/return, focused case selection không có metric official, progress bền vững và dừng sau 2 lỗi cùng case. 7 tests tập trung offline đạt; chưa chạy 30 trials, chưa có FINAL-EVAL-READY. Xem docs/PHASE4-EVALUATION.md cho giả thuyết/budget và protocol so sánh.

Milestone Phase4: leader chọn focused comparison nguyên main5b71ef3 trước/sau intent, rồi một official10x3 run. Focused intent 0/1 ->1/1 (1 SDK mỗi arm); memory3/3; ticket2/3 ->3/3 sau retry instruction. C06 workflow smoke1/1 với human STAFF001 approval; preflight44 SDK calls. Full suite235 passed/2 skipped, chưa có official run mới. Không sửa cases/oracles/golden.
