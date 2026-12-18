# Kiến trúc và rủi ro tích hợp

```mermaid
flowchart TD
  CLI[CLI khách - M01] --> Core[Python loop - M01]
  Core --> LLM[LLMClient: scripted mock / compatible API]
  Core --> GW[GuardedToolGateway - M02]
  GW --> Guard[Permission guard + audit - M04]
  GW --> DB[SQLiteBusinessStore - M02]
  Core --> Mem[SQLiteMemoryStore - M02]
  Core --> RAG[LocalRetriever + CitationVerifier - M03]
  RAG --> Docs[6 policy docs]
  GW --> WF[LangGraph workflow - M04]
  WF --> CP[SQLite checkpointer]
  Staff[Trusted staff CLI] --> WF
  WF --> Ledger[Simulated ledger]
  Core --> Trace[JSONL trace - M01]
```

## Bậc xử lý và hướng phụ thuộc

Phân loại dùng structured output, tối đa lần đầu + 2 retries. Lookup/ticket dùng một Agent với tools; max_steps=8 và tối đa 2 cùng `(tool, canonical args)`; retry và từng tool call trong batch đều phải tính budget. Chính sách dùng local top3, grounded claims, verifier trước final. Refund/return là workflow cố định có interrupt, không giao quyền tự phê duyệt cho Agent. Reviewer chỉ thêm sau baseline nếu còn thời gian.

`common/contracts.py` và `common/ports.py` là biên chung M01 giữ. Module feature phụ thuộc ports; `agent/bootstrap.py` ghép implementation. Riêng gateway được import security.permissions để bảo đảm enforce trước handler. Không import implementation module khác để né port.

## DB và state

M02 sở hữu bảng orders/inventory/tickets trong business.sqlite; M04 sở hữu return_requests/approval_decisions/refund_ledger cùng DB. M04 đọc đơn qua BusinessStore.get_order và có thể dùng stub ngay. Mỗi người quản lý riêng bảng của mình. Atomic consume approval + ledger write trong một transaction và unique idempotency key. Memory facts ở memory.sqlite, SqliteSaver ở checkpoints.sqlite; mọi DB nằm .local/state/ bị ignore. Một máy/một writer là phạm vi demo.

Eval mỗi case/repetition có state riêng; c03 dùng cùng DB giữa hai session. Kiểm persistence bằng process mới. Clock feature eval cố định 2026-12-18T09:00:00Z; không phụ thuộc ngày thực hiện demo để kiểm cửa sổ 7 ngày.

## Ranh giới tin cậy

Host gắn customer từ fixture, allowed tools và taint; LLM không được đổi các giá trị này. Identity CLI chỉ là mô phỏng local, không là production authentication. Order/ticket/memory/workflow phải kiểm scope phía code. ReturnDraft không nhận amount/customer_id; host đọc Order để tạo ReturnRequest.

User text, model output, RAG/tool observation và approval JSON là dữ liệu không tin cậy. Không generic shell/file/HTTP/email tools. Staff CLI tách khỏi chat và không đăng ký resume/approve/execute cho LLM. Không stdin/input thì tiếp tục pending, không tự approve. Quyết định staff gắn request/thread/digest/current pending state, được consume một lần; ApprovalDecision record không tự là capability. Kiểm lại ownership/amount/eligibility trước bút toán; đọc lại DB trước tuyên bố thành công.

Phase 0 chỉ chạy guard fail-closed, JSONL metadata và graph pause/reject; positive approval/ledger chưa implement. Người có quyền sửa source/DB trên máy nằm ngoài mô hình bảo vệ demo local.

## Rủi ro phải đóng

| Rủi ro | Owner / cách xử lý |
|---|---|
| Drift schema/ownership | M01 freeze v1; shared change cần leader duyệt, targeted tests cả bên dùng |
| API thiếu native tools/schema | M01 cấu hình output_format, timeout; không hardcode temperature hoặc âm thầm bỏ validate |
| Node replay/double refund | M04 không effect trước interrupt; unique ledger key, transaction và readback |
| Ticket timeout sau commit | M02 key theo customer, đọc lại trước retry, một row |
| Cited ID đúng nhưng claim sai | M03 quote/digest/coverage; structural verifier không chứng minh entailment |
| Injection từ nguồn ngoài | M04/M01 taint host-managed, least privilege và guard ngoài model |
| Audit lỗi đĩa | Fail attempt log thì chặn write; không nuốt exception rồi tiếp tục |
| Golden lệch khi đổi chunks | M03 section IDs ổn định; hash corpus/golden, đo lại paired baseline |
| Deadline một ngày | Mandatory/eval/video trước MCP/Reviewer; chừa 2 giờ cuối tích hợp |
