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

- Chưa triển khai nghiệp vụ.
- Nhánh và thay đổi chính đang chờ cập nhật.
- Lệnh smoke test, kết quả và phần còn thiếu đang chờ cập nhật.
