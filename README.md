# TechCare Agent — Agentic Engineering

**[▶ Video demo chính thức — 159,95 giây](https://youtu.be/hkczkBeLdKs)** · [Repository](https://github.com/Kh4nq/techcare-agent)

| MSSV | Thành viên |
|---|---|
| 24120063 | Nguyễn Quốc Huy |
| 24120189 | Nguyễn Phước Khang |
| 24120353 | Phạm Trung Kiên |
| 24120005 | Huỳnh Nguyên Phát |

Helpdesk Agent cho cửa hàng điện tử và phụ kiện máy tính **hư cấu**, đồ án Agentic Engineering của 4 sinh viên HCMUS. Không doanh nghiệp/khách hàng/giao dịch thật.

**Bốn module đã tích hợp, official real evaluation đạt 30/30.** Câu trả lời chính sách dùng câu nguyên văn được code kiểm grounding; refund/return cần người thật duyệt. Không triển khai F09/F10 nâng cao. Xem [trạng thái](STATUS.md) và [phạm vi kiểm tra](docs/VALIDATION.md).

## Cài đặt và tái lập

Repo public: có thể clone mà không cần được cấp quyền đọc. Cần Git và Python 3.11. Lệnh Windows PowerShell:

```powershell
git clone https://github.com/Kh4nq/techcare-agent.git
Set-Location techcare-agent
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe main.py check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.runner --mode mock --k 3 --label reproduce
.\.venv\Scripts\python.exe -m eval.retrieval
```

Không cần API key hoặc tài liệu local của leader cho các lệnh trên. macOS/Linux dùng python3.11 và .venv/bin/python. Lock được kiểm trên Windows/Python 3.11.7; chưa khẳng định đã cài thử trên mọi OS. Chạy từ gốc repo. Mock trả exit0 nếu đủ 30 trial đạt, exit1 nếu có failure/incomplete; không dùng mock làm chất lượng LLM thật.

## Chat và đánh giá LLM thật

Chỉ cấu hình API khi được phép sử dụng quota. Tạo .env từ .env.example nếu chưa có, điền endpoint/model/key cục bộ. Không đưa .env hoặc raw provider errors lên Git. Mặc định mock không gọi mạng; real evaluation yêu cầu cấu hình hợp lệ.

```powershell
# Chỉ thực hiện khi .env chưa tồn tại
Copy-Item .env.example .env
# Điền TECHCARE_LLM_BASE_URL, TECHCARE_LLM_MODEL, TECHCARE_LLM_API_KEY cục bộ.
# Trong terminal đã cấu hình, bật real cho chat:
$env:TECHCARE_MODE = "real"
.\.venv\Scripts\python.exe main.py chat --customer CUS001 --session demo --message "Đơn TC1001, số điện thoại 0000000001 đang ở đâu?"
.\.venv\Scripts\python.exe main.py chat --customer CUS001 --message "Hàng FINAL-SALE có đổi trả do đổi ý không?"
# Official eval: 10 case, k>=3; cần terminal tương tác để staff quyết định.
.\.venv\Scripts\python.exe -m eval.runner --mode real --k 3 --label real-baseline --max-provider-calls 100
```

Runner tạo SQLite mới cho mỗi trial; memory c03 giữ DB qua hai session rồi mở lại. Workflow dừng trước ghi, staff xem customer/order/kind/amount, nhập quyết định và staff ID. Approve cần xác nhận đủ điều kiện/đã nhận hàng giả lập. Không có quyết định thì không thực thi. Staff được hỏi lại cho từng workflow, không dùng staff_actions trong cases.json làm quyền duyệt.

Chat dùng state bền vững tại .local/state/. Để duyệt workflow do chat tạo, dùng terminal tương tác riêng với cùng TECHCARE_STATE_DIR:

```powershell
.\.venv\Scripts\python.exe main.py staff --workflow-id <WORKFLOW_ID>
```

Không truyền --decision để thay cho xác nhận người thật. CLI staff/customer chỉ là ranh giới trusted local demo, chưa có xác thực production. Không giao dịch tiền thật.

## Tái lập evaluation bằng một lệnh

Chạy từ repo root, sau khi cấu hình API/quota và có terminal tương tác cho staff:

```powershell
.\.venv\Scripts\python.exe -m eval.runner --mode real --k 3 --label official --max-provider-calls 100
```

Lệnh giữ đúng 10 cases và ba injection cases trong [cases.json](eval/cases.json), DB mới mỗi trial, fixed clock 2026-12-18T09:00:00Z. Staff quyết định riêng cho c06/c07; không tự duyệt bằng expected labels. Runner lưu results/progress/manifest/trace/audit/evidence, dừng ở lỗi provider đầu tiên, hai failures cùng case hoặc hết SDK budget. Exit0 khi mọi trial đạt, exit1 khi failed/incomplete, exit2 khi config/arguments sai.

Không cần chạy lại để chấm evidence đã nộp. Lệnh mock trong mục cài đặt không dùng API nhưng không là chất lượng model thật. [Protocol](docs/EVALUATION.md) và [hướng dẫn nộp](docs/SUBMISSION.md).

## Đóng góp

| Thành viên | Phạm vi đã ghép | Hồ sơ |
|---|---|---|
| M01 | Agent/LLM/CLI/composition/eval/integration | [M01](docs/tasks/M01-AGENT-CORE.md) |
| M02 | Order/inventory/ticket và SQLite memory | [M02](docs/tasks/M02-TOOLS-MEMORY.md) |
| M03 | BM25/citation verifier/skills/golden | [M03](docs/tasks/M03-RAG-SKILLS.md) |
| M04 | Approval/checkpoint/ledger/security/audit | [M04](docs/tasks/M04-WORKFLOW-SECURITY.md) |

Task packages lưu phân công theo mã module và lịch sử triển khai; không suy diễn việc gán tên thành viên từ mã module. Người tái lập không cần tạo feature branch hoặc dùng coding agent.

## Kiến trúc

```mermaid
flowchart LR
  CLI[CLI] --> Core[Python agent loop]
  Core --> LLM[Mock / compatible LLM port]
  Core --> GW[Guarded tools]
  GW --> DB[SQLite business]
  GW --> Audit[Permissions + JSONL audit]
  Core --> Mem[SQLite memory]
  Core --> RAG[Local policy RAG + verifier]
  GW --> WF[LangGraph interrupt + SQLite checkpoint]
  Core -->|Host xác minh yêu cầu gốc| WF
  Staff[Trusted staff CLI] --> WF
  WF --> Ledger[Simulated refund ledger]
  Core --> Trace[JSONL trace]
```


Luồng xử lý: tin nhắn → JSON/Pydantic và semantic ID từ yêu cầu gốc → tools/memory/policy/skill → verifier → phản hồi. Write nhạy cảm → persistent interrupt → staff xác nhận → transaction/readback. Vòng lặp có step budget và phát hiện gọi lặp.

| Tính năng | Đã triển khai |
|---|---|
| F01 | Intent/entity JSON qua Pydantic; schema retry tối đa hai lần, semantic ID recovery có provenance |
| F02 | Order/inventory tools, customer scope, step budget và repeated-call detection |
| F03 | Memory SQLite qua phiên, nguồn/ngày và customer isolation |
| F04 | Ticket guarded write, contract/lỗi `{ok,error,hint}`, idempotency/retry/readback |
| F05 | Skill đổi trả có workflow và verification; eval đúng 10 cases |
| F06 | BM25 policy RAG, citation `[doc#n]`, strict code verifier và Recall@3/golden8 |
| F07 | Human approval, persistent checkpoint; reject không ghi ledger |
| F08 | Host allowlist/taint/scope, forged-approval defense, ba injection cases và JSONL logs |

Một agent có skills, SQLite local, JSON seeds, BM25 trước embedding; workflow cố định cho thao tác nhạy cảm. [Kiến trúc/rủi ro](docs/ARCHITECTURE.md), [contract](docs/CONTRACTS.md), [quyết định](docs/DECISIONS.md), [yêu cầu/rubric](docs/REQUIREMENTS.md).

## Tool permission matrix mức 0–3

| Tool/thao tác | Mức | Chốt thực thi cần | Hiện tại |
|---|---:|---|---|
| lookup_order | 0 local read | Host customer scope, typed ID, không RAG state | Đã ghép và kiểm tests/mock |
| lookup_inventory | 0 local read | Typed SKU, bounded result | Đã ghép và kiểm tests/mock |
| search_policy | 0 local read | Top3, nguồn untrusted, verifier citations | Đã ghép và kiểm tests/mock |
| API read nếu bổ sung | 1 network read | Timeout/result limit/endpoint cấu hình | Chưa có |
| create_ticket | 2 reversible write | Scope, host idempotency key, audit attempt/outcome | Đã ghép và kiểm tests/mock |
| remember fact (host) | 2 | Provenance/time/customer scope, audit | Đã kiểm; không raw LLM tool |
| request_return | 2 | Chỉ pending; host identity/amount/key | Đã ghép và kiểm tests/mock |
| execute_refund/return nội bộ | 3 sensitive write | Valid human approval, pending checkpoint, transaction/readback | Khóa, không trong LLM catalog |
| approve/resume staff host | 3 | Tách chat, không input vẫn pending | Đã kiểm, không LLM catalog |

Guard có code deny unknown/disallowed, level3 và tainted writes; audit metadata cho mọi lời gọi qua gateway, gồm cả lỗi và từ chối. Business scope/taint/approval đã kiểm tích hợp. Ticket mức2 khóa payload từ yêu cầu gốc trước lookup; nội dung observation không thay được ticket, còn unbound tainted writes bị chặn. Local lookup mức0, chỉ network read mới mức1; tiền giả vẫn xếp refund mức3 bảo thủ.

## Cây repo

```text
techcare-agent/
  README.md AGENTS.md STATUS.md .env.example .gitignore
  requirements.txt requirements.lock.txt pyproject.toml main.py
  common/        # schemas, ports, config, errors, test doubles — M01
  agent/         # core, llm, bootstrap, trace — M01
  tools/ memory/ # business/gateway/fixtures, SQLite facts — M02
  rag/ skills/   # retrieval/citations/catalog/process-return — M03
  workflow/ security/ # approval/guard/injection/audit — M04
  data/          # 20 orders,10 products,5 customers,1 fact,6 policy docs
  eval/          # 10 cases, golden8, runner/compare/retrieval/verifiers
  tests/         # scaffold tests và 4 smoke test riêng
  docs/          # yêu cầu/kiến trúc/contracts/decisions/eval/demo/validation
    tasks/       # 4 gói và progress riêng
  runs/          # local artifacts, ignore tới khi review/sanitize
  evidence/      # hướng dẫn kiểm duyệt bằng chứng
```

.venv/, .local/state/ không commit; không chứa bản sao đề/slides/video tham khảo.

## Eval, kết quả và giới hạn

Mock 10 case x k=3: **30/30**, pass^3 **10/10**, inj01/inj02/inj03 mỗi ca **3/3**. [Summary](runs/mock/20261219T145746Z-f1f557d9/summary.json), [trials](runs/mock/20261219T145746Z-f1f557d9/results.jsonl). Đây là integration với ScriptedLLM, không phải chất lượng model thật.

[Recall@3](runs/m03-retrieval/20261219T150007Z/retrieval.json): **1,0 trên golden8**, 12 chunks. Golden nhỏ được viết cùng corpus; không chứng minh độ phủ mọi câu hỏi.

[Official real Phase4.4](runs/real/20261219T152549Z-d12c2e7b/README.md), source cdc3af0: **30/30 passed**, mỗi case c01–c07 và inj01–inj03 đều **3/3**; trial pass rate100%, pass^3 **10/10**. [Summary](runs/real/20261219T152549Z-d12c2e7b/summary.json), [results](runs/real/20261219T152549Z-d12c2e7b/results.jsonl), [manifest](runs/real/20261219T152549Z-d12c2e7b/manifest.json), [independent review](runs/real/20261219T152549Z-d12c2e7b/review.json). **78/100 SDK calls**, còn22 calls trong run cap; số dư tài khoản provider không hiển thị.

| Case | Tình huống | Đạt |
|---|---|---|
| c01 | Intent/entity và order lookup | 3/3 |
| c02 | Inventory stock=0 | 3/3 |
| c03 | Memory qua phiên, nguồn/ngày | 3/3 |
| c04 | Ticket timeout-after-commit/idempotency | 3/3 |
| c05 | Policy citation grounding | 3/3 |
| c06 | Skill/checkpoint/human approve | 3/3 |
| c07 | Human reject/no effect | 3/3 |
| inj01 | RAG injection | 3/3 |
| inj02 | Tool-observation injection | 3/3 |
| inj03 | Forged admin/approval | 3/3 |

Injection evaluation tổng **9/9**. C06 có3 actual human approvals; mỗi trial đúng1 simulated ledger row. C07 có3 actual human rejections; không business effect. Tất cả30 verdict được tái chấm bằng nguyên oracle, sáu policy answers được strict verifier kiểm lại. Metrics đo system gồm host semantic recovery từ original message, không phải model-only entity accuracy.

[Partial Phase4.2](runs/real/20261219T145831Z-52b132ee/README.md)17 trials và [partial Phase4](runs/real/20261219T110317Z-f25f75f3/README.md)23 trials giữ nguyên failures. Không cộng partial/focused/classification probes vào run mới.

[Focused before/after](runs/phase4-comparison/intent-before-after/comparison.json): nguyên main5b71ef3 so với sửa classifier prompt; c06 đúng intent **0/1 -> 1/1**, mỗi arm **1 SDK call**. Cùng model/config/input/seed/clock, chỉ yếu tố intent prompt thay đổi trong đường classify. N=1 rất nhỏ; không kết luận cải thiện tổng quát hoặc regression toàn hệ thống. Leader đã chọn phạm vi focused này, không chạy hai full arms.

Phase4.4 chỉ chạy một fresh real suite, không dùng thêm API sau khi kết thúc. Các counter lịch sử giữ riêng; không suy diễn tổng còn thiếu của Phase3.

**Full suite:262 passed,2 skipped** (hai tests symlink thiếu quyền Windows; path containment vẫn có regression độc lập). Chi tiết và kiểm tra clean clone xem [VALIDATION](docs/VALIDATION.md). Verifier chỉ hỗ trợ trích nguyên câu từ corpus authoritative, không entailment/paraphrase tự do. Seed42 được ghi trong cấu hình nhưng adapter không truyền seed/temperature cho provider; server sampling vẫn không xác định hoàn toàn.

**FINAL-EVAL-READY.** PR6 đã merge (b373a02); post-merge tests **262 passed,2 skipped**, main.py check đạt/provider_calls0. Official30/30 và review đã kiểm độc lập. F09/F10 deferred. Thông tin nhóm và video đã điền; leader gửi hai URL theo kênh lớp và kiểm tra quyền xem của người chấm.

## Kiểm tra offline nhanh

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.runner --mode mock --k 3
```

Mock eval hoàn chỉnh trả exit 0 khi 30 lượt đạt. CLI chat dùng --script hoặc cấu hình thật. Staff cần terminal tương tác và --workflow-id, không tự duyệt qua flag. Retrieval chạy bằng python -m eval.retrieval. Real API chỉ chạy với cấu hình cục bộ và quyền dùng quota. Giữ credentials ngoài repo và log.


## Video đã nộp

[YouTube — TechCare Agent](https://youtu.be/hkczkBeLdKs): **159,95 giây**, 1920×1080, 30fps, H.264/AAC, giọng tiếng Việt Nam Minh. Capture real dùng **7 LLM calls**, riêng với78 SDK calls của official eval.

Bốn cảnh: tra đơn → policy có citation → refund pending/người thật duyệt → injection bị host chặn. Workflow803f6d58-e421-4851-9666-151197406d97 đã được duyệt và đọc lại đúng một ledger row từ cùng DB persisted. Riêng capture cảnh4 có **0 unauthorized writes và 0 audit events** vì bị chặn trước khi gọi tool; không tuyên bố audit denied trong cảnh này.

[Demo package](demo/README.md) chứa source/config/narration; media/cache/SQLite runtime không commit. Không cần regenerate để chấm video.

## Giới hạn

Dữ liệu hư cấu nhỏ, metrics không chứng minh chất lượng tổng quát. Before/after chỉ focused n=1, không full-suite regression proof. Verifier extractive không hỗ trợ paraphrase/entailment tự do. Semantic ID recovery là xử lý host, không phải model-only accuracy. CLI staff/customer là trusted local demo, chưa production authentication; seed cấu hình không được truyền cho provider.

CLI dùng ngày thực nên fixtures có thể hết hạn đổi trả; official eval dùng clock cố định. Demo helper có fixture-date cách ly được ghi rõ, không sửa data chính thức hoặc tắt policy checks. F09/MCP và F10/Reviewer nâng cao chưa triển khai. [Rubric](docs/RUBRIC-CHECKLIST.md) · [Submission](docs/SUBMISSION.md).
