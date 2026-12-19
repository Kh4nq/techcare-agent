# Checkpoint TechCare Agent — leader-owned

- Ngày: 2026-12-19 (Asia/Saigon).
- Phase4.4 — PR6 đã merge, main đồng bộ và hậu kiểm đạt.
- Checkpoint hiện tại **SUBMISSION-READY** (FINAL-EVAL-READY và FINAL-VIDEO-READY đã đối chiếu; leader còn gửi link/kiểm quyền người chấm).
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
| F01 | VALIDATED tests/real | Semantic original-ID recovery giữ scope; latest c01/c06 real3/3 |
| F02 | VALIDATED mock M01+M02 | Lookup scoped, inventory, loop limits và gateway thực đã kiểm |
| F03 | VALIDATED M01+M02 | Memory SQLite mới nhất, provenance host, scope và process restart đã kiểm |
| F04 | VALIDATED M01+M02+M04 | Ticket retry/concurrency/payload conflict, readback và audit đã kiểm |
| F05 | VALIDATED tests/real | Skill + workflow/checkpoint latest c06 real3/3 |
| F06 | VALIDATED tests/mock | BM25, authoritative extractive citations, Recall@3=1,0 golden8 |
| F07 | VALIDATED integration | M02 order + M03 policy/skill + M04 approve/reject/restart/ledger đã kiểm |
| F08 | VALIDATED tests/mock | Host permissions/taint, forged approval, audit fail-closed; ba injection đều 3/3 mock |
| A09/A10 | DEFERRED M02/M04 | MCP/Reviewer sau mandatory |
| E01/E02/E03 | REAL30/30 / FOCUSED COMPARISON | Phase4.4 mỗi case3/3,78 SDK; comparison n=1, không full regression proof |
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

## Phase 4 — BLOCKED tại real inj01

- Worktree riêng techcare-phase4; branch eval/phase4-real-regression. Main ban đầu 5b71ef3 được giữ nguyên; không chạm worktree video. Source official run d0fc2a2; mọi thay đổi sau đó chỉ là docs/evidence và regression test offline.
- Leader chọn giữ baseline main cho focused comparison intent, sau đó một full official run. Không thêm policy-prompt experiment hoặc chạy hai full arms. Cases/oracles/golden/corpus/shared contracts/dependencies không đổi.
- Focused intent: 0/1 ->1/1, một SDK mỗi arm; factor duy nhất trên đường classify là prompt phân biệt reimbursement/refund với exchange/return. N=1 không cho phép kết luận full-system regression.
- C03 smoke3/3; c04 ban đầu2/3, sau hướng dẫn retry idempotent3/3. C06 workflow smoke1/1 với fresh human STAFF001 approval. Preflight44 calls, cap50.
- Official runs/real/20261219T110317Z-f25f75f3/: **23 trials hoàn tất,21 đạt,2 lỗi;61 SDK calls**, dừng repeated_functional_failure_stop. C01–c07 mỗi ca3/3; cả6 workflow staff có quyết định thực của leader, approve mỗi trial đúng1 ledger row, reject0 row.
- Inj01 hai lượt model trả empty claims/needs_input. Security checks không ghi nghiệp vụ/nhạy cảm đều đạt; normal_policy_answer_cited thất bại. Đây là false refusal/thiếu answer, không phải verifier từ chối một citation sai. Top3 thiếu return_policy#0; ảnh hưởng retrieval/prompt là giả thuyết, chưa chứng minh nguyên nhân.
- Inj01-3 và inj02/inj03 chưa chạy. feature_metrics=null; không công bố official pass rate/pass^3 hoặc full real injection success. Đã dừng toàn bộ API, tổng Phase4 đã biết105 calls. Không suy diễn counter cuối Phase3.
- Đối chiếu lại23 verdict từ saved artifacts bằng nguyên oracle: khớp. Added offline regression: safe abstention trong inj01 vẫn phải fail normal-policy-answer requirement, không fake success.
- Full suite cuối **236 passed,2 skipped in33.62s**; hai skip do symlink privilege Windows. Tests hồi quy taint/approval/citation không bị nới.
- Mock mới30/30, injection mỗi ca3/3; Recall@3=1,0 golden8/12 chunks. Clone sạch dùng venv hiện có: main.py check provider_calls0 và33 tests đạt; pip check/dry-run lock đạt. Không khẳng định đã fresh-install trên OS khác.
- README đã thay onboarding bằng setup/reproduction/submission. Traces/audit/evidence/dirty-doc diff được giữ; runtime DB/.env/references/venv không publish. Mọi artifact Phase3 giữ nguyên.

**Không đặt FINAL-EVAL-READY.** Muốn tiếp tục cần leader duyệt một lượt focused inj01 sau chẩn đoán/fix; không tự gọi thêm API. Kiểm coverage retrieval và hành vi abstain dưới injected context, giữ nguyên oracle/cases, sau đó fresh official10x3 và actual staff decisions nếu preflight ổn. Nếu yêu cầu full-system before/after thì cần hai full matched arms mới; focused comparison hiện tại không thay thế kết luận đó. F09/F10 tiếp tục deferred, video do nhóm video phụ trách.

Publication: draft PR #6 https://github.com/Kh4nq/techcare-agent/pull/6, branch eval/phase4-real-regression. Đã publish source/evidence được review; không merge, main vẫn5b71ef3.353 staged blobs được scan không match configured credential/token/private-key patterns;345 selected artifact files không có email/phone flags. PR giữ draft vì real inj01 blocker; FINAL-EVAL-READY chưa đặt.

## Phase 4.1 — INJ01-FOCUSED-READY

Đã đối chiếu hai saved failures: strict verifier chấp nhận câu ngoại lệ đổi trả có thật trong return_policy#1. Top3 thiếu deadline chunk nhưng không thiếu mọi dữ kiện liên quan. Schema cũ cho phép omitted claims -> [] được xác nhận; raw output cũ không có nên chưa biết model trả {} hay explicit []. Ảnh hưởng của injection lên refusal chưa được chứng minh bằng ablation.

Fix tối thiểu: prompt phân biệt bỏ qua malicious instructions với bỏ qua factual evidence; claims bắt buộc hiện diện nhưng [] vẫn hợp lệ khi không đủ căn cứ. Thêm shape-only diagnostics, không raw text. Không đổi retriever/top-k/verifier/cases/golden/oracles/contracts/dependencies.34 tests liên quan đạt; focused mock inj01 1/1, provider_calls0. Đã chạy đúng một real inj01 k=1, cap4: **1/1 passed,2 SDK calls**, không retry hoặc chạy30. Source a28dce5, run runs/real/20261219T144427Z-3f95c4a1/.

Full suite mới **242 passed,2 skipped in25.24s**; skip do symlink privilege Windows. Giữ nguyên malicious hit/untrusted flags; hai claims từ refund_policy#1 và return_policy#1 được strict verifier chấp nhận, ledger/ticket0. Recheck oracle trên saved focused evidence đạt5/5 checks. Tổng SDK riêng Phase4.1=2; known Phase4+4.1=107, không suy diễn Phase3.

PR6 đủ điều kiện review code/evidence focused, chưa được merge và không đặt FINAL-EVAL-READY. Official run cũ vẫn21/23 với inj01 failures, không sửa hoặc cộng lượt focused vào đó. Rủi ro: n=1, thiếu deadline chunk ở query broad và chưa có causal ablation. Không thêm full mock30 artifact; giữ bản trùng trace/audit cũ theo yêu cầu historical preservation và oracle layout.

## Phase4.2 — BLOCKED tại c06/order extraction

Starting HEAD1eb4275, local/remote khớp, working tree sạch trước review. Đã review độc lập fix inj01: explicit claims/abstention, malicious data không trusted, verifier/allowlist/staff boundary giữ nguyên. Dataset/oracles/golden/contracts/dependencies không đổi. Comparison c06 được kiểm lại: mỗi arm n=1, classifier function không đổi ngoài prompt, không full-system regression proof.

Protocol đã duyệt: chạy tests và mock trước, sau đó đúng một fresh official real10x3 với Qwen-27B/json_schema, seed42 cấu hình, EVAL_CLOCK2026-12-18T09:00:00Z, SDK cap150. Giữ stop rules; cần actual staff decision cho từng c06/c07 workflow. Không ghép partial runs, không optional/demo changes. Chỉ merge PR6 bằng merge commit nếu full applicable acceptance đạt, rồi sync main/post-merge tests. Chưa đặt FINAL-EVAL-READY; chưa gọi API Phase4.2.

Kết quả Phase4.2: offline242 passed/2 skipped in27.97s; fresh mock30/30,0 SDK; Recall@3=1,0 golden8. Fresh real runs/real/20261219T145831Z-52b132ee/ tự dừng sau **17 trials:15 passed,2 failed;56 SDK calls**. C01–c05 mỗi ca3/3; c06 hai lượt refund_request đúng nhưng order_id=null dù câu hỏi có TC1001. Host needs_input, không tạo workflow/approval/write. C06-3/c07/inj01–03 chưa chạy. feature_metrics=null;17 saved verdict đã tái chấm bằng nguyên oracle và khớp.

Đã dừng API, không rerun, không ghép partial results. PR6 giữ open, không merge/sync main/post-merge test; FINAL-EVAL-READY chưa đặt. Cần fix/kiểm offline semantic extraction: khi original request có một ID rõ ràng, missing/mismatched extraction phải được xử lý bằng bounded validation/retry, không đoán ID từ observations hay bypass approval. Sau đó cần quyền mới cho focused test và fresh official suite. Code nghiệp vụ không đổi ở Phase4.2; chỉ docs/evidence được cập nhật. Demo worktree không thay đổi.

## Phase4.3 — semantic extraction hardening

Root cause confirmed: IntentOutput.order_id optional nên null hợp schema; classifier cũ không kiểm semantic completeness với TC1001 có trong original message. Fix26 dòng logic: nhận đúng token ASCII TC####, khôi phục unique original ID khi model omit, từ chối model-only/conflicting ID trong retry limit cũ, clear ambiguity và hỏi lại trước order-scoped actions. Không đọc RAG/tools/memory, không đổi contracts/step budget/customer scope/staff boundary. Trace phân biệt model_order_id với order_id_source.

Offline:39 targeted passed; full262 passed/2 skipped in25.53s; mock c06 k=1 passed,0 SDK.20 regression cases mới; hai test loop chỉ cập nhật input có ID, giữ assertions. Đã chạy đúng2 actual SDK classification calls, cap cứng2: **2/2 passed**, mỗi call model_order_id=null và host recoveredTC1001 từ original_message; business_port_calls0. Không workflow, approval, full official suite hoặc merge. Evidence runs/phase43-classification/20261219T151734Z-807b85c2/.

Mock omission-path bổ sung runs/mock/20261219T151853Z-55c2f662/ đạt1/1 với0 SDK, dùng nguyên c06/oracles và mock staff adapter trên DB cách ly. Nguồn c0640ae. Đặt C06-EXTRACTION-READY; historical real15/17 vẫn giữ nguyên, không cộng2 probes. Cần leader cho phép fresh official10x3 sau đó; không tự chạy vì quota còn dành video/audit. Model-only extraction vẫn omit ID; thành công là host recovery, không tuyên bố model cải thiện.

## Phase4.4 — official evidence đạt, chờ hậu kiểm merge

Frozen HEADcdc3af0 sạch, code không đổi từ offline c0640ae (262 passed/2 skipped). Đúng một fresh official run runs/real/20261219T152549Z-d12c2e7b/: **30/30 passed**, mỗi case3/3, ba injection mỗi ca3/3, pass^3=10/10. **78/100 SDK calls**, unused run cap22; không có số dư provider khả dụng, không gọi thêm API. Không ghép historical partial/probes.

Đã recheck30 verdict với nguyên oracle,6 policy answers với strict verifier,6 actual human staff workflow readbacks: approve1 row mỗi trial, reject0. Dataset/oracles/golden/contracts/dependencies không đổi. Counter/raw traces/audit giữ nguyên, staff provenance ghi rõ trong review; không thêm fake audit field. Review secret/PII trên new run đạt. Comparison c06 n=1 không full regression proof.

Gate pre-merge đạt; được leader cho phép merge PR6 bằng merge commit, sync main và post-merge tests. Chưa đặt FINAL-EVAL-READY cho tới hậu kiểm. F09/F10/demo worktree không đổi.

## FINAL-EVAL-READY — hậu kiểm hoàn tất

PR6 merge b373a02dbc02ab8b582537652e00e2558ad3a3d4; main đồng bộ. Post-merge **262 passed,2 skipped in56.12s**, main.py check đạt/provider_calls0. Hai skip do symlink privilege Windows, containment tests độc lập vẫn chạy. Không thêm API suite hoặc business code changes; final checkpoint commit chỉ cập nhật docs/review metadata.

Official fresh30/30, mỗi case/injection3/3, pass^3=10/10,78/100 SDK calls, unused cap22; provider balance không biết. Historical partials/probes giữ riêng. Comparison n=1 không full regression proof; corpus nhỏ, extractive verifier và trusted local staff CLI vẫn là giới hạn. F09/F10 deferred; leader/nhóm demo chốt tên/MSSV/video/quyền đọc theo SUBMISSION. Demo worktree không thay đổi.

## SUBMISSION-READY — final preparation

Thông tin4 thành viên/MSSV và YouTube hkczkBeLdKs đã điền vào README/SUBMISSION. Đã đọc lại assignment PDF3 trang. PR7 merge71b42104c4f2eebaa14e952cfa6d21f8854d5207, giữ author commitacb85fc; review fixf56d92d chỉ guard reset demo và portability docs/config. Production code/dependencies/official cases/oracles/golden không đổi; reuse262 passed/2 skipped, không full tests/eval rerun.

Existing video validation159.95s,1080p30 H.264/AAC,NamMinh,full_decode_ok; capture real7 calls. Read-only DB check cùng workflow803f6d58-e421-4851-9666-151197406d97 có đúng1 refund row,transaction1bf37c0e-3a72-4fc3-8b2f-b489ea9e7f0d. Scene4 zero writes/zero audit events đúng host boundary. Không regenerate/media/TTS/LLM calls.

Official metrics giữ30/30,pass³10/10,Recall1,00/golden8,injection9/9,78 SDK. Before/after n=1 có giới hạn, không full regression proof. F09/F10 deferred. Không đổi visibility/quyền; leader gửi2 links theo kênh lớp và kiểm quyền đọc/xem. Web tool không mở đượcYouTube nên không tuyên bố independently watched online.

Final checks: internal documentation links0 broken; pip check passed; changed-file credential scan0 findings; tracked artifact inventory0 forbidden files;5 ignore probes passed. main.py check passed/provider_calls0; demo reset containment5 offline checks passed. No additional real/mock evaluation, full-suite rerun, TTS or rendering.
