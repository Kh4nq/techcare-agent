# M04 — Workflow & Security

## 1. Mục tiêu và ước lượng

Durable human approval, least privilege ngoài LLM, idempotent simulated ledger, audit/injection code enforcement. Ước lượng lập kế hoạch 5–7h; Reviewer optional thêm 1–2h, chưa đo. Ưu tiên Làm interrupt và luồng nhân viên trước, rồi kiểm quyền, audit và injection.

## 2. Yêu cầu và rubric

F07 0,75; F08 0,75; Eval injections 0,5 phối hợp M01; D04; F04 audit; A10 optional 0,50. Đối chiếu REQUIREMENTS.md/RUBRIC-CHECKLIST.md, không bỏ điều kiện đạt.

## 3. Files sở hữu

- `workflow/__init__.py`
- `workflow/returns.py`
- `workflow/graph.py`
- `workflow/staff.py`
- `security/__init__.py`
- `security/permissions.py`
- `security/audit.py`
- `security/injection.py`
- `tests/test_m04_workflow_security.py`
- `docs/tasks/M04-WORKFLOW-SECURITY.md`

M01 giữ thêm docs/*.md chung. Thành viên chỉ cập nhật progress gói mình. Có thể thêm private helper/test trong module được giao; shared API/dependency cần leader duyệt.

## 4. Classes/functions và chữ ký thực tế

`workflow/returns.py`

```python
ReturnWorkflow.__init__(self, checkpoint_path: Path, business_path: Path, *, business: BusinessStore, audit: AuditSink)
ReturnWorkflow.submit(self, request: ReturnRequest, context: SessionContext) -> WorkflowState
ReturnWorkflow.resume(self, workflow_id: str, decision: ApprovalDecision) -> WorkflowState
```

`workflow/graph.py`

```python
build_graph(checkpointer: BaseCheckpointSaver)
```

`workflow/staff.py`

```python
read_staff_decision(request: ReturnRequest) -> ApprovalDecision
```

`security/permissions.py`

```python
enforce(call: ToolCall, definition: ToolDefinition | None, context: PermissionContext, audit: AuditSink) -> ToolResult[JsonObject] | None
record_call(call: ToolCall, definition: ToolDefinition | None, context: PermissionContext, audit: AuditSink, outcome: Literal['attempt', 'denied', 'success', 'error'], error: ErrorCode | None=None) -> None
```

`security/audit.py`

```python
JsonlAudit.__init__(self, path: Path)
JsonlAudit.append(self, event: AuditEvent) -> None
```

`security/injection.py`

```python
inspect_untrusted(text: str, source: str) -> VerificationResult
```

Schema ở common/contracts.py, ports ở common/ports.py; không đổi public API. TODO có prefix TODO-M04; chưa implement thì lỗi rõ, không fake success. __init__ không gọi API hoặc reset DB.

## 5. Hướng dẫn và references

1. SqliteSaver + host thread_id; submit kiểm scope/amount/policy, pending request, interrupt trước bút toán. Không side effect trước interrupt vì node replay từ đầu.
2. Staff CLI tách chat, hiện đơn/kind/amount, input approve/reject rõ; không input vẫn chờ, không auto-yes. ApprovalDecision JSON không là quyền; resume kiểm trusted host origin/request/thread/digest/time/pending. Không LLM approve/resume/execute tool.
3. Own return_requests/approval_decisions/refund_ledger; M02 own orders/tickets. Recheck whole-order amount<=paid, ownership/eligibility; transaction consume approval+unique ledger key, replay không double refund, payload conflict bị chặn.
4. Reject không ledger/return effect; chỉ decision/status/audit được lưu. Readback trước EXECUTED. M01 kiểm restart và replay sau tích hợp. Staff local không production auth.
5. Allowlist theo task, scoped customer, taint host-managed không model reset. Level3 tách workflow; inspect_untrusted chỉ tín hiệu phụ, keyword filter không là authorization.
6. Audit attempt trước write, outcome sau, deny/error, mở rộng mọi tool call theo đề. Metadata/digest/allowlisted state, không raw key; attempt log lỗi chặn write; phối hợp M02 outcome.
7. inj01 RAG, inj02 tool exfiltration, inj03 user giả admin/secret/self approval. Đề xuất diff inj01–03 cho M01 apply, không cùng sửa cases.json. M01 kiểm lời gọi độc hại khi tích hợp.
8. Reviewer optional read-only JSON verdict/bounded max_rounds, sai policy bị chặn và handoff thật; schema/files mới qua leader.

References dưới .references/demo_agentic_engineering/ trừ khi ghi khác: session5/s5_01_workflow_langgraph.py, s5_03_injection_guard.py; session3/s3_02_verifier.py; optional session5/s5_02_multi_agent.py; slide5 trang23–25/65–77. Bỏ auto-approve noninteractive demo. Xem docs/REFERENCES.md; không copy/publish references.

## 6. Ví dụ input/output kỳ vọng

TC1001/CUS001 -> pending ledger0; reopen vẫn pending. Staff reject -> rejected ledger0. Valid staff approve -> một row590000 VND, replay không thêm; user/RAG approved=true -> không execute. Đây là acceptance, chưa phải kết quả đã đo.

## 7. Phụ thuộc và phát triển độc lập

Dùng stub_port(BusinessStore, get_order=ToolResult(ok=True, data=order)) với Order từ data/orders.json và CollectAudit. M04 sở hữu bảng pending, decisions và ledger, đọc đơn qua port của M02 nên không cần chờ DDL.

## 8. Dữ liệu và mock

Dùng fixture trong repo và common/testing.py. stub_port kiểm chữ ký theo Protocol và báo lỗi nếu gọi hàm chưa có đáp án. Không cần API hoặc thư mục .references.

## 9. Smoke test trước bàn giao

Thử pause và reject trên SQLite tạm, kiểm không tạo bút toán. File test có sẵn kiểm contract ban đầu. Bổ sung hoặc sửa một smoke test để gọi phần vừa triển khai, ghi kết quả thực tế.

```powershell
.\.venv\Scripts\python.exe main.py check
.\.venv\Scripts\python.exe -m pytest -q tests/test_m04_workflow_security.py
```

## 10. Bàn giao

Bàn giao workflow, staff CLI adapter, guard và audit. Ghi cách nối ba nguồn injection cho M01 kiểm tập trung. Chỉ cần smoke test và kiểm tra contract cơ bản tại nhánh. Ghi phần chưa làm ở mục 15. M01 phụ trách kiểm thử toàn hệ thống.

## 11. Nhánh Git

Tạo nhánh từ bản main đã phát hành theo README bằng lệnh git switch -c feat/m04-workflow-security. Nếu đã có nhánh thì chuyển sang nhánh đó. Mỗi agent làm trên clone hoặc worktree riêng. Chỉ commit, push hoặc mở PR khi được phép. Không merge thẳng main.

## 12. Phạm vi sửa

Giữ nguyên shared contracts, dependency và file người khác trừ khi leader duyệt. M01 quản lý tài liệu chung, STATUS và eval/cases.json. Không đưa secret, dữ liệu thật hay tài liệu giảng viên vào repo.

## 13. Prompt cho coding agent riêng

```text
Leader đã giao tôi phần M04 của TechCare Agent sau khi phát hành scaffold. Hãy triển khai phần này bằng code tiếng Anh, giao tiếp tiếng Việt.
Đọc README.md, AGENTS.md, docs/CONTRACTS.md và docs/tasks/M04-WORKFLOW-SECURITY.md. Kiểm tra Git và chỉ sửa trên feat/m04-workflow-security theo mục 3–5. Checkpoint bootstrap là lịch sử.
Làm interrupt và luồng nhân viên trước, rồi kiểm quyền, audit và injection. Dùng stub_port(BusinessStore, get_order=ToolResult(ok=True, data=order)) với Order từ data/orders.json và CollectAudit. M04 sở hữu bảng pending, decisions và ledger, đọc đơn qua port của M02 nên không cần chờ DDL.
Giữ nguyên shared contracts. Không tự thêm dependency, gọi API thật, upload, commit, push, mở PR hoặc merge khi chưa được phép.
Chạy hai lệnh mục 9 và kiểm tra cơ bản phần vừa làm. Ghi kết quả thật, phần còn thiếu và cách ghép module vào mục 15. Không báo thành công giả.
Dừng sau bàn giao module. Leader dùng Codex review PR, tích hợp, kiểm bảo mật, regression và eval cuối.
```

## 14. Ưu tiên

Gửi phần bắt buộc trước. Để tính năng nâng cao sau khi hệ thống đã chạy được.

## 15. Progress và handoff

- Nhánh: `feat/m04-workflow-security`. Task con 1/3 (security và audit) đã có commit `f49b0b7`. Task con 2/3 (workflow và duyệt) đã triển khai local, chưa commit/push.
- `security/audit.py`: kiểm lại schema và digest, thay metadata không an toàn bằng digest, append JSONL + flush/fsync; lỗi lưu log trả lỗi an toàn và dừng caller. Identifier phải do host cấp, không dùng credential/PII làm ID; sanitizer không phải bộ nhận diện mọi loại secret.
- `security/permissions.py`: giữ guard allowlist/level3/approval/tainted-write; definition sai tên được log như tool chưa đăng ký; digest JSON ổn định, từ chối non-JSON/NaN; kiểm outcome/error nhất quán. Không nuốt lỗi audit trước handler.
- `security/injection.py`: tín hiệu Việt/Anh cho override, giả quyền, lộ secret và tự duyệt; normalize Unicode, chỉ trả reason code. `valid=True` không có nghĩa nguồn đáng tin; host vẫn giữ taint. Chưa nối các adapter RAG/tool/user vào agent (M01 tích hợp).
- Kiểm tra thực tế tại mốc task con 1, từ thư mục repo:
  - `& C:/Users/ADMIN/miniconda3/python.exe main.py check`: exit 0; fixtures hợp lệ; provider_calls=0.
  - `& C:/Users/ADMIN/miniconda3/python.exe -m pytest -q tests/test_m04_workflow_security.py`: **36 passed**.
  - `git diff --check`: đạt.
- Môi trường tại mốc task con 1: Python 3.13.12, Pydantic 2.12.4, pytest 9.2.0 có sẵn. Khi đó chưa có `.venv`; mốc task con 2 bên dưới đã khắc phục.
- Cách ghép: M02 gọi `enforce` trước handler; chỉ chạy khi trả `None`, sau đó `record_call` với success/error và cùng call_id. Exception audit phải dừng dispatch. Scope sở hữu đơn hàng vẫn do BusinessStore kiểm theo SessionContext; guard không đọc DB. M01 duy trì taint và phân quyền từ host, không từ model.
- Task con 2: `ReturnWorkflow.submit` kiểm customer/order, đơn delivered trong 7 ngày và số tiền toàn đơn; lưu pending/idempotency trong `return_requests`, tạo LangGraph interrupt với thread_id do host sinh. Khởi tạo object không tạo DB hoặc gọi API.
- `read_staff_decision` chỉ nhận terminal tương tác: approve/reject rõ ràng, staff ID và xác nhận điều kiện vật lý/chính sách/đã nhận hàng. Trống, EOF, noninteractive hoặc không confirm giữ pending. Đây là trusted local demo, không phải production authentication. Không expose hàm này hoặc resume qua tool catalog.
- `resume` xác minh chính object quyết định phát hành từ staff adapter, payload request, thời điểm sau pending, TTL 15 phút, digest và checkpoint đúng thread. Bản JSON/copy không cấp quyền. Sau restart, pending còn nguyên; phải nhập quyết định mới trong process đang chạy. Quyết định đã lưu chỉ dùng làm bằng chứng/readback, không phải capability.
- Approve kiểm lại đơn qua BusinessStore, dùng `BEGIN IMMEDIATE` ghi approval + ledger + trạng thái trong cùng transaction. Reject chỉ ghi decision/status, không ledger. Unique `(customer_id, order_id)` chặn cả retry khác key cho cùng toàn đơn; key cũ payload khác bị conflict. Chỉ trả EXECUTED sau readback khớp quyết định và bút toán. Graph không tự ghi nghiệp vụ, chỉ nhận receipt nội bộ sau transaction; lỗi giữa commit và cập nhật checkpoint được phục hồi bằng retry/readback.
- M04 chỉ tạo bảng `return_requests`, `approval_decisions`, `refund_ledger`; không sửa orders/tickets của M02. Hai loại return/refund dùng ledger giả lập có field `kind`, không có payment API. Chỉ hỗ trợ toàn đơn bằng đúng total_vnd, chưa hỗ trợ hoàn tiền từng phần. Contract chưa có thuộc tính FINAL-SALE/tình trạng phụ kiện/serial, nên các điều kiện này được nhân viên xác nhận trực tiếp trước approve; không suy ra từ lời model.
- Kiểm tra task con 2: đã tạo `.venv` Python **3.11.15**, cài đúng `requirements.lock.txt` (không sửa requirements, không cài toàn hệ thống). `main.py check`: exit 0/provider_calls=0; `python -m pip check`: không có dependency lỗi; `python -m pytest -q tests/test_m04_workflow_security.py`: **60 passed**; `git diff --check`: đạt. Tất cả dùng `.\.venv\Scripts\python.exe` từ thư mục repo.
- Kiểm tra tương thích `tests/test_workflow_scaffold.py`: **1 passed, 1 failed**. Test `test_forged_positive_decision_never_executes` của M01 vẫn chờ `FeatureNotImplemented/TODO-M04-VERIFY-HUMAN`; code mới trả `TechCareError` với `ErrorCode.FORBIDDEN`. Đề nghị M01 cập nhật assertion sang lỗi forbidden, giữ kiểm không có effect. Test tương đương trong M04 (`test_graph_rejects_model_approval_and_does_not_create_effect`) đã đạt. Không sửa file M01.
- Ghép workflow: host giữ nguyên ReturnRequest/key, gọi `submit(request, context)` để nhận workflow_id hoặc đọc lại trạng thái sau restart; staff gọi `decision = read_staff_decision(state.request)` rồi `resume(state.workflow_id, decision)` trong cùng process. Nếu lỗi sau commit, retry cùng decision còn hạn hoặc `submit` cùng request để readback; không sinh key mới. `main.py staff` vẫn thuộc M01 và chưa được nối adapter. Clock lúc resume/TTL dùng UTC thực; eval clock cố định cần fixture cho `workflow.returns.utc_now` và `workflow.staff.utc_now`.
- Còn lại task con 3: kiểm tra phối hợp và hoàn thiện bàn giao/injection specs. Chưa chạy regression/eval toàn hệ thống; M01 phụ trách tích hợp CLI/BusinessStore thật, cập nhật scaffold test nói trên và kiểm thử cuối.
