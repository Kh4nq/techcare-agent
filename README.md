# TechCare Agent

Helpdesk Agent cho cửa hàng điện tử và phụ kiện máy tính **hư cấu**, đồ án Agentic Engineering của 4 sinh viên HCMUS. Không doanh nghiệp/khách hàng/giao dịch thật.

**Bốn module đã được ghép và kiểm bằng mock end-to-end.** Câu trả lời chính sách dùng nguyên câu từ nguồn và được code kiểm grounding. Đánh giá LLM thật còn đang thực hiện. Xem [trạng thái](STATUS.md) và [phạm vi kiểm tra](docs/VALIDATION.md).

## Bắt đầu khi leader gửi link và giao việc

Mỗi người clone riêng. Trên Windows PowerShell, thay URL bằng link GitHub leader gửi. Nếu đã clone, chạy từ thư mục gốc repo và bỏ qua hai dòng đầu.

```powershell
git clone <URL_GITHUB> techcare-agent
Set-Location techcare-agent
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe main.py check
```

Không cần .env, API key hay tài liệu giảng viên. Trên macOS/Linux dùng python3.11 và .venv/bin/python. Lock được kiểm trên Windows với Python 3.11.7.

Đọc [quy tắc](AGENTS.md), [contract](docs/CONTRACTS.md) và gói của mình. Tạo đúng một nhánh trong bảng. Ví dụ cho M02 dùng lệnh sau.

```powershell
git status --short
git branch --show-current
git switch -c feat/m02-tools-memory
```

Nhánh đã có thì dùng git switch với tên nhánh. Sao chép prompt mục 13 của gói vào coding agent riêng. Mỗi người chạy smoke test ở mục 9, thử một đường đi vừa làm rồi ghi kết quả và phần còn thiếu ở mục 15. Có thể bắt đầu khi leader giao việc sau phát hành, dù STATUS vẫn ghi checkpoint của bản khởi đầu.

## Phân công

| Member | Phạm vi | Gói / branch | Ước lượng |
|---|---|---|---|
| M01 leader | LLM/classify/loop/CLI, composition/eval/tích hợp | [M01](docs/tasks/M01-AGENT-CORE.md), feat/m01-agent-core | 6–8h gồm integration |
| M02 | Business data, lookup/ticket, SQLite memory | [M02](docs/tasks/M02-TOOLS-MEMORY.md), feat/m02-tools-memory | 4–6h |
| M03 | Policy RAG/citations/skill/golden/Recall@3 | [M03](docs/tasks/M03-RAG-SKILLS.md), feat/m03-rag-skills | 4–6h |
| M04 | Approval workflow/security/injection/audit | [M04](docs/tasks/M04-WORKFLOW-SECURITY.md), feat/m04-workflow-security | 5–7h |

M01 dùng Codex review PR, tích hợp, kiểm tra bảo mật, regression và chạy eval cuối. M02–M04 chỉ cần kiểm tra cơ bản tại module mình. Khi được phép gửi PR, chọn main làm nhánh đích và giao M01 review. Không tự merge.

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

.venv/, .local/state/ không commit; không có bản sao đề/slides/demo.

## Eval, kết quả và giới hạn

Full suite sau merge M03 và fixes real-found đạt **230 passed, 2 skipped**. Hai tests symlink cần quyền Windows, kiểm containment bằng path resolution vẫn có regression tests chạy được.

Mock eval 10 case × k=3 đạt **30/30**, pass^3 = **10/10**. Cả ba injection case đạt **3/3**. [Summary mock](runs/mock/20261219T101347Z-96040276/summary.json) và [kết quả từng trial](runs/mock/20261219T101347Z-96040276/results.jsonl) là bằng chứng integration với ScriptedLLM, không phải chất lượng model thật.

[Recall@3](runs/m03-retrieval/20261219T100404Z/retrieval.json) = **1,0 trên 8 câu**, BM25 với 12 chunks. [Real smoke](runs/real-smoke/20261219T100303Z/result.json) đạt (1 API call). [Real eval chưa hoàn tất](runs/real/20261219T100332Z-747c28e9/README.md) dừng sau 15 trials: 9 đạt, 6 lỗi; không có metric chính thức 30 trials. Đã sửa offline recall/ticket, chưa chạy lại API. Controlled before/after vẫn pending. Xem STATUS cho tiến độ mới nhất.

[Protocol eval](docs/EVALUATION.md) có case/state/fault/oracle, k>=3, seed42 và clock feature eval cố định, separate mock/real. Three injection surfaces: RAG/tool/user giả admin. Raw runs ignore; khi nộp leader sanitize, mở đúng Git exceptions cho artifact đã duyệt **trong runs/** và giữ README khớp số liệu.

Workflow có SQLite checkpoint, staff approval và bút toán giả lập được kiểm bằng tests process restart/replay. CLI identity/staff chỉ demo local, chưa production auth. Verifier chỉ cho xuất claim trích nguyên câu từ corpus gốc, không hỗ trợ paraphrase tự do. MCP/Reviewer là hai mục nâng cao được giao owner nhưng chưa thêm dependency. Endpoint/model/quota, tên/MSSV, URL repo/giờ nộp/video còn chờ leader, không cản setup/mock.

Tích hợp: M02, M03 và M04 làm song song qua ports -> M01 lookup/loop -> memory/ticket/policy/skill -> trusted workflow/audit/injection -> mock/real được phép + retrieval/before-after -> README/video. Chừa >=2h cuối, advanced sau mandatory. [Video outline](docs/DEMO.md) đủ 4 cảnh <=3 phút; [checklist](docs/RUBRIC-CHECKLIST.md) giữ mọi mục và điểm phạt.

## Kiểm tra tập trung cho M01

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m eval.runner --mode mock --k 3
```

Mock eval hoàn chỉnh trả exit 0 khi 30 lượt đạt. CLI chat dùng --script hoặc cấu hình thật. Staff cần terminal tương tác và --workflow-id, không tự duyệt qua flag. Retrieval chạy bằng python -m eval.retrieval. Khi tích hợp xong, M01 cấu hình API cục bộ theo .env.example nếu được phép chạy thật. Giữ credentials ngoài repo và log.
