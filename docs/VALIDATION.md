# Kiểm tra trước phát hành ngày 19/12/2026

Phase 0.1 đã kiểm tra 82 file Git cho phép đưa vào repo. Bản sao sạch chỉ chứa các file này và môi trường Python 3.11.7 mới cài theo requirements.lock.txt trên Windows. Repo chưa có commit nên chưa thể clone thật.

- pip check đạt. main.py check đọc được 20 đơn, 10 sản phẩm, 5 khách, 6 tài liệu, 10 ca eval và 8 câu golden mà không cần .env hoặc references.
- Mỗi gói chạy riêng được một smoke test. Bộ scaffold có 39 test đạt ở repo gốc và bản sao sạch. Kiểm tra Git ignore chạy ở repo gốc vì bản sao không có .git.
- Đối chiếu AST khớp 48 chữ ký trong bốn gói và 16 chữ ký Protocol. 32 model chung sinh schema được. Không có vòng import tĩnh giữa các module dự án. Không phát hiện mẫu khóa phổ biến trong file dự kiến phát hành.
- Mock k=3 ghi 30 not_implemented, 30 trace và 30 file audit rỗng vì chưa gọi tool. Exit 1. Comparator từ chối dữ liệu chưa hoàn tất. Retrieval còn TODO, exit 2. Không gọi LLM. Chưa có số đo chất lượng.
- Bằng chứng cục bộ nằm ở tmp/audit01-1797614382962/runs/mock/20261218T172507Z-ef338359/. Bộ cases đã thay đổi, không dùng run cũ làm baseline.

## Lịch sử kiểm tra Phase 0


Ngày kiểm: 2026-12-19 Asia/Saigon. Python default máy 3.14.0; venv dự án **3.11.7**, Git 2.51.0, gh 2.103.3. Git chỉ initialize trong techcare-agent/, branch main unborn, không commit/remote/push/PR/merge. Parent không .git.

| Kiểm tra thực tế | Kết quả |
|---|---|
| Cài dependencies vào .venv | Thành công, không yêu cầu API key |
| pip check | No broken requirements found |
| pip install --dry-run -r requirements.lock.txt | Exit0, mọi dependency đã thỏa lock |
| compileall source/tests | Exit0 |
| python -m pytest -q | **31 passed in 1.48s**; scaffold only |
| main.py check | Exit0; 5 customers,20 orders,10 products,6 policies,1 memory seed,10 eval cases,8 golden |
| Imports/structured schemas/offline/env parsing | Tests pass, SecretStr repr được kiểm |
| Ownership/task paths/mandatory owners | Tests pass, không source feature thiếu owner hoặc file gói thiếu |
| UTF-8 docs/policies/fixture | Tests pass; lỗi PowerShell ASCII khi generate đã sửa, thêm regression check |
| Git ignore probes | .env/nested env/venv/references/private-key filenames/DB/raw runs bị ignore; .env.example/seed/lock/runs README được giữ |
| Credential pattern scan trên file có thể publish | Không match các mẫu key/private-key phổ biến; không là bảo đảm scanner bao phủ mọi secret tương lai |
| Mock evaluation plumbing k=3 | Exit1 đúng thiết kế, **30 not_implemented**, feature_metrics=null, provider_calls=0 |
| Real mode thiếu config | Exit2 invalid_input, không gọi API |
| Source-only copy không references/venv | main.py check exit0; **31 tests pass in 1.20s**, dùng dependency venv gốc |
| Toàn bộ shared Pydantic schemas | **32 models** sinh JSON schema thành công |

## Bằng chứng eval plumbing cục bộ

Run cuối sau sửa UTF-8: `runs/mock/20261218T171200Z-6a11f9fd/` (timestamp UTC, tương ứng 2026-12-19 Asia/Saigon). Có manifest.json/summary.json/results.jsonl + 30 trace và 30 audit JSONL. Audit rỗng vì chưa có tool chạy, không giả là audit feature đã đạt. Các run Phase0 trước giữ nguyên, không dùng làm baseline hoặc so sánh chất lượng.

Không có real evaluation, Recall@3, pass^k, before/after measured result hoặc video. Provider adapter và positive refund path chưa implement. Tests chứng minh fail-closed deny/pause/reject scaffold; **không chứng minh 8 tính năng hoàn tất**.

## Phạm vi và giới hạn

Module/chức năng nghiệp vụ còn TODO có owner; full feature implementation là Phase1 sau leader duyệt. Source-copy kiểm không phụ thuộc references, không thay clone thật vì repo chưa commit theo hạn chế. Dùng dependency venv hiện có; không khẳng định đã cài trên máy khác/OS khác. Review sanitizer và bộ runs trước commit vẫn là việc leader phải làm khi sản phẩm hoàn thiện.

Báo cáo source-copy local: `tmp/source-copy-validation.json`, copy tại `tmp/handoff-check-355804d2/`, 81 files vào thời điểm kiểm. tmp/ bị ignore, không phát hành. Checkpoint được phép đặt: **PHASE-0-SCAFFOLD-READY-FOR-REVIEW**.


## Phase 3.1 sau merge M01 + M04

M04 độc lập đạt 69 tests, M04 cùng integration đạt 75 tests. Full suite trước merge 132 tests, sau merge trên main 132 tests đạt trong 24.49s. main.py check đạt và không gọi API. Mỗi trial approve/reject dùng SQLite checkpoint/ledger thật, M02/M03 dùng mocks. Subprocess kiểm restart và replay.

PR #1 merge 8675bf8e8dae10af503e9feff3f9f4da1e5e81c8; PR #2 merge 0b651a50eec9318ab86b6cde0fd10294241150aa. Hai fixes giữ nguyên commit tác giả. Mock eval module hiện tại vẫn incomplete, 30 not_implemented, không có metric chất lượng.


## Phase 3.2 sau merge M02

PR #3 merge commit 3b33f5b26f77221844461e0f249405917f695cf9, fixes bc80966/b360598, giữ contributor history. M02 independent 27 tests đạt, M02/audit/integration 33 tests đạt. Full suite trước merge 164 tests, sau merge 164 tests đạt trong 37.22s. main.py check đạt, không có provider call.

Kiểm thực tế concurrency seed/ticket/memory, memory trong interpreter mới, approval với M02 order DB và M04 ledger/checkpoint. Mock-only M03 giúp 30 E2E trials đạt trên real stores/workflow. Khi dùng M03 stub hiện tại, 18 trial đạt và 12 not_implemented, feature_metrics=null. Không có metric chất lượng LLM.

## Phase 3.3 sau merge M03

PR #4 merge e747b4cf3c60e94331b7647234a6f52647dbcf0b; M03 độc lập sau fixes 62 passed/2 skipped. Post-merge ban đầu 227 passed/2 skipped, sau offline fixes real-found **230 passed/2 skipped in 38.16s**. Hai skip cần symlink privilege Windows; path-containment tests mô phỏng vẫn chạy. Mock sau fixes 30/30 (10 ca x k=3, ba injection mỗi ca 3/3). Recall@3=1,0 trên golden8/12 chunks. Không đổi contracts/dependencies/datasets.

Real smoke 1 call đạt; partial real 15 trials (9 passed,6 failed), 52 model spans, final SDK counter không có. C03 memory và c04 ticket đã sửa offline, chưa có rerun real. C06 sai intent; manual human approval riêng thực thi một ledger row, không dùng thay kết quả oracle. Traces/audits/evidence ở runs/real/20261219T100332Z-747c28e9/. Trước khi stage đã scan 236 artifact files, không match configured key hoặc mẫu credential/private key; SQLite/venv/.env/references vẫn ignored.

Chưa có official real 30-trial summary, real injection results, controlled before/after, video hoặc xác nhận submission hoàn tất.

## Phase4 real validation — BLOCKED

Worktree riêng techcare-phase4, source official d0fc2a2. Full suite cuối **236 passed,2 skipped in33.62s**; symlink Windows thiếu quyền, containment tests mô phỏng vẫn đạt. Clean local clone d0fc2a2 không có .env/references: main.py check llm_configured=false/provider_calls0 và33 scaffold/contract tests passed in13.12s. Dùng lại venv Python3.11 hiện có; pip check và pip dry-run --no-index theo lock đạt, không khẳng định fresh dependency install trên máy/OS khác.

Mock runs/mock/20261219T110328Z-4190d833/ đạt30/30. Retrieval runs/m03-retrieval/20261219T110334Z/ Recall@3=1,0 golden8/12chunks. Focused intent n=1:0/1->1/1 với một classifier-prompt factor; không kết luận full-system regression.

Real official runs/real/20261219T110317Z-f25f75f3/ **dừng23/30 trials:21 passed,2 failed**, **61 SDK calls**. C01–c07 mỗi ca3/3. Inj01-1/2 parsed empty claims, không business/sensitive write nhưng thiếu normal_policy_answer_cited; inj01-3/inj02/inj03 chưa chạy. feature_metrics=null. Preflight44 SDK calls, tổng Phase4 chính xác105; không cộng missing SDK total của Phase3. Đã ngừng API.

Tái chấm23 saved artifacts với nguyên oracle: khớp23 verdict. Kiểm6 actual STAFF001 decisions: approve mỗi trial1 ledger row, reject0. Regression offline mới ngăn safe abstention inj01 thành false pass. Không sửa cases/golden/oracle/corpus/contracts/dependencies hoặc dữ liệu. Artifact cũ giữ nguyên. FINAL-EVAL-READY chưa được đặt.

## Phase4.1 focused inj01

Source a28dce5. Targeted34 passed, full242 passed/2 skipped in25.24s; canonical mock inj01 k=1 passed,0 SDK. Một real inj01 k=1 ở runs/real/20261219T144427Z-3f95c4a1/ passed,2 SDK calls. Recheck nguyên oracle5 checks và strict verifier trên saved claims đều đạt; ledger/ticket0. Không thayretrieval/cases/golden/oracles/contracts/dependencies; không deterministic fallback.

Schema omission {} đã bị loại bỏ, explicit [] vẫn abstain. Diagnostic chỉ booleans/counts, không raw model text. PR artifact review:346 run files/1.219.233 bytes,508.191 duplicate bytes chủ yếu root/evidence copies; giữ history và không tạo thêm bulk30 artifacts. Chỉ có focused proof n=1, official evaluation vẫn incomplete và không đặt FINAL-EVAL-READY.

## Phase4.2 official real — chưa đạt gate merge

Source64893947d45acabac26df7d14150415d553c8843 sạch khi đo. Offline242 passed/2 skipped in27.97s, mock30/30 provider_calls0; retrieval Recall@3=1,0 golden8. Review fix inj01 và before/after n=1 không thấy nới security/citations/oracles.

Official runs/real/20261219T145831Z-52b132ee/:17 trials hoàn tất,15 passed/2 failed,56 SDK calls. C01–c05 mỗi ca3/3; c06 thiếu order_id trong cảhai valid JSON outputs, nên host needs_input trước workflow. C06-3,c07,inj01–03 chưa chạy. feature_metrics=null, stopped_reason=repeated_functional_failure_stop; không API rerun/merge. Saved17 verdict rechecked bằng nguyên oracle, khớp. Kết quả/trace/audit/manifest/review và summary giữ riêng khỏi historical partials.

Dataset/golden/oracle hashes khớp main; comparison c06 trước/sau vẫn n=1,0/1->1/1, không full regression proof. Thiếu semantic extraction check với ID hiện diện trong original request là work còn lại; nguyên nhân remote model bỏ ID chưa xác định. Chưa có FINAL-EVAL-READY hoặc post-merge validation vì chưa merge.
