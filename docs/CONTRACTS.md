# Shared contracts v1

Nguồn thực thi chuẩn: common/contracts.py và common/ports.py, owner M01. Không tự đổi field, enum, chữ ký hoặc tạo bản sao schema trong module riêng. Đề xuất thay đổi kèm tác động cho leader trước. JSON UTF-8 snake_case; datetime ISO-8601 có timezone UTC; tiền VND integer; enum string.

## Schema và owner triển khai

| Schema (file common/contracts.py, M01 sở hữu) | Owner triển khai |
|---|---|
| CustomerIdentity, SessionContext, Intent/IntentOutput, AgentRequest/Response, LLMReply, ToolCall | M01; M02 kiểm scope |
| ToolDefinition, ToolResult[T], ErrorCode, SideEffect | M02 + M04 permissions |
| OrderLine, Order, InventoryItem, TicketDraft, SupportTicket | M02 |
| MemoryFact | M02 |
| RagChunk, RetrievalHit, Citation, PolicyClaim, VerificationResult | M03 |
| ReturnKind/ReturnRequest, ApprovalDecision, WorkflowStatus/State | M04 |
| PermissionContext, AuditEvent | M04 |
| TraceSpan, EvalTurn/Expected/Case/Result | M01; M04 góp injection specs |
| GoldenCase | M03 |

Contract forbid extra fields và frozen model; dict/list lồng vẫn mutable, caller tạo bản sao khi lưu. Frozen không là security boundary.

## Invariants và wire format

- OrderId TC + 4 số; ProductId SKU + 3; CustomerId CUS + 3; Phone 10 số. Fixture phone prefix 000000 không gọi được, không là dữ liệu thật. Phone extraction không cấp quyền.
- IntentOutput có intent/confidence [0,1], order_id/phone/product_id optional. Retry tối đa 2 sau lần đầu, hết thì báo invalid_output; không parse thành success giả.
- ToolResult success: ok=true,data=T và không error/hint. Failure: ok=false,error=ErrorCode,hint không rỗng, không data. Serialize `model_dump(mode="json", exclude_none=True)`; không gửi raw exception tới model.
- ToolDefinition đủ name/description/typed parameters/examples, thêm side_effect/requires_approval. Catalog chỉ lookup_order, lookup_inventory, create_ticket, search_policy, request_return; không approve/execute/resume.
- TicketDraft/ReturnRequest idempotency_key do host sinh và giữ khi retry; catalog ẩn key khỏi LLM. Gateway gắn key trước khi validate TicketDraft và từ chối key do model gửi. Same key khác payload/customer bị conflict, không đổi effect.
- MemoryFact có customer_id/key/value/source/source_session_id/updated_at; provenance do host gắn, không nhận claimed source từ model. Upsert (customer,key), fact cũ không đè mới; recall liên quan và scoped.
- RagChunk ID `<document_stem>#<zero-based H2 section index>`; một H2 = một chunk theo thứ tự file, H1 không thành chunk. Digest SHA256 của text index, source_path relative repo, trusted=False. Không index business JSON.
- PolicyClaim có ít nhất một Citation(chunk_id,quote). Code kiểm ID thuộc đúng hits, digest nguồn, quote substring và mỗi ý có citation; formatter sinh [doc#n]. Citation tồn tại chưa chứng minh claim đúng ngữ nghĩa; Reviewer nâng cao xử lý thêm.
- ReturnRequest.amount_vnd/customer_id/order_id lấy từ host+Order. Workflow EXECUTED cần transaction_id có row thật. ApprovalDecision là dữ liệu, không chứng cứ quyền; không tin approved=true trong LLM/context. Resume chỉ trusted staff host sau kiểm request/thread/digest/pending.
- PermissionContext do host: allowed_tools theo task, tainted không bị model reset; level3 tách workflow và không expose trong gateway.
- M01 tạo call_id nội bộ, theo dõi riêng ID do nhà cung cấp gửi. M02 gọi enforce trước mọi handler. Tool bị chặn ghi denied. Tool qua cổng ghi attempt rồi record_call với success/error cùng call_id. Lỗi ghi attempt phải chặn thao tác.
- Cấp quyền theo yêu cầu gốc của khách. Khi đã đọc dữ liệu không tin cậy, gateway chặn đề xuất ghi từ model. Với c06/c07, host dùng yêu cầu gốc và đơn đã kiểm tra để submit trực tiếp qua workflow, không xóa taint hay lấy chỉ thị từ RAG. Mỗi yêu cầu chỉ submit một lần.
- M02 dùng AuditSink cho remember mức 2. M04 dùng cùng sink cho submit mức 2, resume và execute mức 3, kể cả khi gọi từ host. Giữ run_id/session_id trong checkpoint để nối audit khi resume. Ghi quyết định từ chối riêng, không ghi hiệu ứng nghiệp vụ.
- AuditEvent chỉ metadata/digest args. Ghi attempt trước write, outcome sau, deny/error; state trước/sau lưu evidence/trace đã sanitize. TraceSpan payload do caller allowlist/sanitize, không raw credential/provider exception.
- EvalResult passed chỉ sau state+trace oracle; statuses failed/not_implemented/error phải hiện. Expected labels hoặc scripted mock không tự tạo passed.

## Protocol signatures

```python
LLMClient.complete(messages: list[JsonObject], *, tools: list[ToolDefinition], output_schema: JsonObject | None = None) -> LLMReply
AgentService.run(request: AgentRequest) -> AgentResponse
ToolGateway.definitions() -> list[ToolDefinition]
ToolGateway.dispatch(call: ToolCall, context: PermissionContext) -> ToolResult[JsonObject]
BusinessStore.get_order(order_id: str, context: SessionContext) -> ToolResult[Order]
BusinessStore.get_inventory(product_id: str) -> ToolResult[InventoryItem]
BusinessStore.create_ticket(draft: TicketDraft, context: SessionContext) -> ToolResult[SupportTicket]
MemoryStore.remember(fact: MemoryFact, context: SessionContext) -> ToolResult[MemoryFact]
MemoryStore.recall(customer_id: CustomerId, keys: list[str] | None, context: SessionContext) -> ToolResult[list[MemoryFact]]
Retriever.ingest(documents_dir: Path) -> list[RagChunk]
Retriever.search(query: str, *, top_k: int = 3) -> list[RetrievalHit]
CitationVerifier.verify(claims: list[PolicyClaim], hits: list[RetrievalHit]) -> VerificationResult
WorkflowService.submit(request: ReturnRequest, context: SessionContext) -> WorkflowState
WorkflowService.resume(workflow_id: str, decision: ApprovalDecision) -> WorkflowState
AuditSink.append(event: AuditEvent) -> None
TraceSink.append(span: TraceSpan) -> None
```

HelpdeskAgent nhận settings + llm/tools/memory/retriever/verifier/workflow/audit/trace qua DI; ScriptedLLM hết script phải fail, CollectAudit/CollectTrace phục vụ test. Mỗi thành viên có thể dùng fake ports và tmp_path SQLite không API.

Acceptance ví dụ chưa đo: CUS001 lookup TC1001 -> delivered, 590000 VND; CUS002 cùng đơn -> forbidden; SKU010 stock=0; approval JSON do model -> không ledger. Task packages ghi chính xác files/functions, docs REQUIREMENTS ghi owner từng feature. M01 giữ common/config/dependencies/README/STATUS và eval/cases; M04 chỉ đề xuất thay inj01–03, M03 sở hữu golden/retrieval, tránh cùng sửa shared file.

## Grounding sau audit M03

Shared schema giữ nguyên. ProgrammaticCitationVerifier chỉ chấp nhận claim text bằng các quote nguyên câu, mỗi quote thuộc hit được truy xuất và khớp corpus policy gốc. Câu bị cắt phủ định, digest giả và nguồn không thuộc policy gốc bị từ chối. Không hỗ trợ paraphrase tự do trong bản này. Unsupported question được host trả thông báo thiếu căn cứ qua private output claims rỗng.
