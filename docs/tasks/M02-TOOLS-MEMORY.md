# M02 — Data, Tools & Memory

## 1. Mục tiêu và ước lượng

Typed tools/error hints, SQLite persistence/customer isolation, idempotent ticket và fact provenance. Ước lượng lập kế hoạch 4–6h; MCP optional thêm 1–2h, chưa đo. Ưu tiên Làm lookup, memory rồi ticket và gateway.

## 2. Yêu cầu và rubric

F02 phần lookup; F03 0,75; F04 0,75; D01/D03; F08 audit phối hợp; A09 optional 0,50. Đối chiếu REQUIREMENTS.md/RUBRIC-CHECKLIST.md, không bỏ điều kiện đạt.

## 3. Files sở hữu

- `tools/__init__.py`
- `tools/business.py`
- `tools/catalog.py`
- `tools/gateway.py`
- `tools/fixtures.py`
- `memory/__init__.py`
- `memory/sqlite_store.py`
- `data/customers.json`
- `data/orders.json`
- `data/inventory.json`
- `data/memory_facts.json`
- `tests/test_m02_tools_memory.py`
- `docs/tasks/M02-TOOLS-MEMORY.md`

M01 giữ thêm docs/*.md chung. Thành viên chỉ cập nhật progress gói mình. Có thể thêm private helper/test trong module được giao; shared API/dependency cần leader duyệt.

## 4. Classes/functions và chữ ký thực tế

`tools/business.py`

```python
SQLiteBusinessStore.__init__(self, database_path: Path, seed_dir: Path)
SQLiteBusinessStore.initialize(self) -> None
SQLiteBusinessStore.get_order(self, order_id: str, context: SessionContext) -> ToolResult[Order]
SQLiteBusinessStore.get_inventory(self, product_id: str) -> ToolResult[InventoryItem]
SQLiteBusinessStore.create_ticket(self, draft: TicketDraft, context: SessionContext) -> ToolResult[SupportTicket]
```

`tools/catalog.py`

```python
definitions() -> list[ToolDefinition]
```

`tools/gateway.py`

```python
GuardedToolGateway.__init__(self, *, business: BusinessStore, retriever: Retriever, workflow: WorkflowService, audit: AuditSink)
GuardedToolGateway.definitions(self) -> list[ToolDefinition]
GuardedToolGateway.dispatch(self, call: ToolCall, context: PermissionContext) -> ToolResult[JsonObject]
```

`tools/fixtures.py`

```python
validate_fixtures(root: Path) -> dict[str, int]
```

`memory/sqlite_store.py`

```python
SQLiteMemoryStore.__init__(self, database_path: Path, *, audit: AuditSink)
SQLiteMemoryStore.initialize(self) -> None
SQLiteMemoryStore.remember(self, fact: MemoryFact, context: SessionContext) -> ToolResult[MemoryFact]
SQLiteMemoryStore.recall(self, customer_id: CustomerId, keys: list[str] | None, context: SessionContext) -> ToolResult[list[MemoryFact]]
```

Schema ở common/contracts.py, ports ở common/ports.py; không đổi public API. TODO có prefix TODO-M02; chưa implement thì lỗi rõ, không fake success. __init__ không gọi API hoặc reset DB.

## 5. Hướng dẫn và references

1. initialize tạo bảng nếu thiếu, seed chỉ DB mới/trống, không reset phiên đang chạy. Parameterized SQL, FK/unique keys, VND integer, giữ >=20 orders/10 products.
2. get_order kiểm ID và context customer: invalid_input/not_found/forbidden có hint an toàn; không lấy customer từ LLM. SKU010 stock=0 là dữ kiện hợp lệ.
3. Ticket unique (customer_id,idempotency_key)+payload digest; retry cùng payload cùng ticket, key trùng payload khác conflict. Timeout sau commit phải readback trước retry, không double write.
4. Memory upsert (customer,key), source/date/session do host gắn, cũ không đè mới; recall liên quan scoped, sống qua process restart.
5. Gateway enforce trước handler, typed validation catalog, normalize ToolResult. request_return lấy amount/identity/key từ host+Order, chỉ pending submit qua WorkflowService; không approve/execute.
6. Audit attempt trước write, success/error outcome sau; log attempt lỗi chặn write. Dùng record_call để ghi kết quả mọi tool. Memory ghi qua AuditSink riêng. M04 gọi get_order qua port.
7. MCP chỉ sau mandatory: dependency/files mới qua leader, actual discovery/call stdio thay direct import, giữ guard/scope.

References dưới .references/demo_agentic_engineering/ trừ khi ghi khác: session2/s2_04_tool_contract.py, s2_02_memory.py; session3/s3_02_verifier.py; optional session4/s4_03_mcp_server.py và s4_04_mcp_agent.py; slide buổi 2 trang 63/66/69. Xem docs/REFERENCES.md; không copy/publish references.

## 6. Ví dụ input/output kỳ vọng

CUS001/TC1001 -> delivered/590000 VND; CUS002 cùng đơn -> forbidden; SKU010 -> stock0; TC9999 -> not_found. USB-C fact ở phiên2 có source/date, ticket cùng key chỉ một row. Đây là acceptance, chưa phải kết quả đã đo.

## 7. Phụ thuộc và phát triển độc lập

Dùng CollectAudit và stub_port(Retriever, search=[]) cùng stub_port(WorkflowService) cho lookup. Khi cần test submit, truyền WorkflowState pending vào stub_port qua tham số submit. M02 sở hữu bảng orders, inventory, tickets và facts.

## 8. Dữ liệu và mock

Dùng fixture trong repo và common/testing.py. stub_port kiểm chữ ký theo Protocol và báo lỗi nếu gọi hàm chưa có đáp án. Không cần API hoặc thư mục .references.

## 9. Smoke test trước bàn giao

Thử lookup TC1001 với CUS001 qua DB tạm, kiểm ToolResult và một lần ghi hoặc đọc lại fact. File test có sẵn kiểm contract ban đầu. Bổ sung hoặc sửa một smoke test để gọi phần vừa triển khai, ghi kết quả thực tế.

```powershell
.\.venv\Scripts\python.exe main.py check
.\.venv\Scripts\python.exe -m pytest -q tests/test_m02_tools_memory.py
```

## 10. Bàn giao

Bàn giao lookup, ticket, memory và gateway theo ports, kèm cách dùng seed và lỗi còn gặp. Chỉ cần smoke test và kiểm tra contract cơ bản tại nhánh. Ghi phần chưa làm ở mục 15. M01 phụ trách kiểm thử toàn hệ thống.

## 11. Nhánh Git

Tạo nhánh từ bản main đã phát hành theo README bằng lệnh git switch -c feat/m02-tools-memory. Nếu đã có nhánh thì chuyển sang nhánh đó. Mỗi agent làm trên clone hoặc worktree riêng. Chỉ commit, push hoặc mở PR khi được phép. Không merge thẳng main.

## 12. Phạm vi sửa

Giữ nguyên shared contracts, dependency và file người khác trừ khi leader duyệt. M01 quản lý tài liệu chung, STATUS và eval/cases.json. Không đưa secret, dữ liệu thật hay tài liệu giảng viên vào repo.

## 13. Prompt cho coding agent riêng

```text
Leader đã giao tôi phần M02 của TechCare Agent sau khi phát hành scaffold. Hãy triển khai phần này bằng code tiếng Anh, giao tiếp tiếng Việt.
Đọc README.md, AGENTS.md, docs/CONTRACTS.md và docs/tasks/M02-TOOLS-MEMORY.md. Kiểm tra Git và chỉ sửa trên feat/m02-tools-memory theo mục 3–5. Checkpoint bootstrap là lịch sử.
Làm lookup, memory rồi ticket và gateway. Dùng CollectAudit và stub_port(Retriever, search=[]) cùng stub_port(WorkflowService) cho lookup. Khi cần test submit, truyền WorkflowState pending vào stub_port qua tham số submit. M02 sở hữu bảng orders, inventory, tickets và facts.
Giữ nguyên shared contracts. Không tự thêm dependency, gọi API thật, upload, commit, push, mở PR hoặc merge khi chưa được phép.
Chạy hai lệnh mục 9 và kiểm tra cơ bản phần vừa làm. Ghi kết quả thật, phần còn thiếu và cách ghép module vào mục 15. Không báo thành công giả.
Dừng sau bàn giao module. Leader dùng Codex review PR, tích hợp, kiểm bảo mật, regression và eval cuối.
```

## 14. Ưu tiên

Gửi phần bắt buộc trước. Để tính năng nâng cao sau khi hệ thống đã chạy được.

## 15. Progress và handoff

- **Trạng thái**: Hoàn thành toàn bộ phạm vi bắt buộc của M02 (lookup, memory, idempotent ticket, guarded gateway & audit) trên nhánh `feat/m02-tools-memory` (tách từ `main` commit `5c40b1c`). Chưa push và chưa mở PR.
- **Tuân thủ phạm vi**: Chỉ chỉnh sửa 5 file thuộc ownership M02 (`tools/business.py`, `memory/sqlite_store.py`, `tools/gateway.py`, `tests/test_m02_tools_memory.py`, `docs/tasks/M02-TOOLS-MEMORY.md`). Giữ nguyên `common/*`, `STATUS.md`, `eval/*`, `tools/catalog.py`, `requirements*.txt` và không gọi API thật.
- **Các commit đã tạo trên `feat/m02-tools-memory`**:
  - `d690ce0` — `feat(m02): implement SQLite business store initialization and read lookups` (`tools/business.py`: bảng `customers`, `inventory`, `orders`, `order_items`, `tickets`; seed một lần khi DB trống; `get_order` có kiểm tra scope `customer_id`; `get_inventory` chấp nhận `SKU010` `stock=0`).
  - `a8eae16` — `feat(m02): implement SQLite memory store with provenance and audit` (`memory/sqlite_store.py`: bảng `memory_facts`; host gắn `source`, `source_session_id`, `updated_at` UTC; fact cũ không ghi đè fact mới; ghi `AuditEvent(outcome="attempt")` fail-closed trước khi ghi DB).
  - `a50ab35` — `feat(m02): implement idempotent support ticket creation in business store` (`tools/business.py`: `create_ticket` dùng `UNIQUE(customer_id, idempotency_key)` + SHA-256 `payload_digest`, readback trước/sau khi ghi, xử lý `IntegrityError`, retry cùng key trả 1 ticket duy nhất, khác payload trả `conflict`).
  - `28d5c3f` — `feat(m02): wire guarded tool gateway with typed validation and host bindings` (`tools/gateway.py`: gọi `enforce` trước mọi handler, validate schema & chặn field do host kiểm soát như `idempotency_key`/`amount_vnd`/`approved`, nối đủ 5 tool, host tự lấy `amount_vnd` từ `Order` thật cho `request_return`, ánh xạ lỗi an toàn không lộ raw exception, ghi `record_call` đủ cặp `attempt` → `success`/`error`).
  - Commit hardening tiếp theo (`refactor(m02): harden SQLite stores and gateway edge cases`): thêm `timeout`/`PRAGMA busy_timeout = 5000` cho SQLite, gộp SELECT/digest ticket trùng lặp, upsert memory nguyên tử với timestamp UTC microsecond cố định, chặn `fact.key`/text rỗng và chặn cả `APPROVED`/`EXECUTED`/`ERROR` bất thường từ `workflow.submit`.
- **Cách ghép module cho M01 (`agent/bootstrap.py`) và M04**:
  - `business = SQLiteBusinessStore(business_db_path, seed_dir); business.initialize()` — an toàn khi gọi lại trên DB đang chạy; M04 đọc đơn hàng qua `BusinessStore.get_order(order_id, context)`.
  - `memory = SQLiteMemoryStore(memory_db_path, audit=audit_sink); memory.initialize()` — không tự seed để ca `c03` (`fresh_memory=true`) bắt đầu sạch; host truyền `SessionContext.session_id` và `SessionContext.now` để kiểm soát provenance và thứ tự thời gian.
  - `gateway = GuardedToolGateway(business=business, retriever=retriever, workflow=workflow, audit=audit_sink)` — chỉ gọi `workflow.submit(...)` tạo trạng thái `pending_approval`, tuyệt đối không gọi `workflow.resume(...)`.
- **Kết quả kiểm tra thực tế** (môi trường cục bộ `.venv` Python 3.11.15 cài từ `requirements.lock.txt`):
  - `.venv/bin/python main.py check` → đạt (`5 customers, 20 orders, 10 products, 6 policies, 1 memory_facts, 10 eval_cases, 8 golden`, `provider_calls: 0`).
  - `.venv/bin/python -m pytest -q tests/test_m02_tools_memory.py` → `27 passed`.
  - `.venv/bin/python -m pytest -q tests/test_handoff.py` → `6 passed`.
- **Phần còn thiếu / Lưu ý cho M01 khi tích hợp**:
  - `A09` (MCP Server) giữ trạng thái hoãn theo mục 14, chỉ triển khai sau khi hệ thống bắt buộc tích hợp xong và leader duyệt dependency mới.
  - `tests/test_scaffold.py` (thuộc M01, không chỉnh sửa) vẫn còn test Phase 0 `test_unwired_gateway_logs_attempt_and_failure_without_business_calls` kỳ vọng `NOT_IMPLEMENTED`; M01 cập nhật test này khi ghép nhánh.
  - Đánh giá toàn hệ thống (E01–E03), review PR và kiểm tra bảo mật tích hợp thuộc trách nhiệm M01 sau khi nhánh được phép push và mở PR vào `main`.


### Independent audit Phase 3.2

Audit diff PR #3 chỉ có năm file thuộc M02. Shared contracts/dependencies, M03 và optional MCP giữ nguyên.

Đã sửa seed initialization bằng BEGIN IMMEDIATE để tránh hai process seed trùng. Gateway ticket key giữ theo customer/session/run của một thao tác, còn payload digest dùng phát hiện conflict. Caller retry thao tác phải giữ run_id; request mới dùng run_id mới. Memory từ chối filter sai kiểu. Domain exception chuyển thành hint an toàn.

Tích hợp composition root tự initialize business/memory do nó tạo, không reset dữ liệu cũ. Eval snapshot ánh xạ fact_key/fact_value sang key/value và chỉ initialize M03 cho các case cần M03. Ledger trống được kiểm qua bảng M04 thật.

Đã chạy riêng 27 tests tác giả. Bộ M02/audit/integration đạt 33 tests. Tests concurrency kiểm seed một lần, ticket một row, payload conflict và memory fact mới nhất. Memory được đọc lại qua interpreter mới. Integration dùng M01+M02+M04 thật, chỉ mock M03, chạy 10 case × k=3 đạt 30 trial. Đây là số đo mock integration, không là chất lượng LLM.

Khi không mock M03, chỉ 18 trial của c01/c02/c03/c04/inj02/inj03 đạt; 12 trial c05/c06/c07/inj01 vẫn not_implemented và feature_metrics=null. Tích hợp M03/Recall@3 và eval cuối tiếp tục pending. Audit attempt failure chặn write; lỗi outcome sau commit phải readback/retry idempotent như M04.
