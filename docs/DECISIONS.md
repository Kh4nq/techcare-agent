# Quyết định Phase 0

| ID | Quyết định | Lý do và đánh đổi |
|---|---|---|
| ADR01 | Python 3.11, native loop, Pydantic v2 | Đúng đề, ít lớp trừu tượng |
| ADR02 | LangGraph chỉ workflow nhạy cảm, SqliteSaver | Đề yêu cầu interrupt/checkpointer; bền qua restart |
| ADR03 | SQLite business/memory, JSON seeds | Local, có transaction/idempotency, không server |
| ADR04 | BM25 local trước, embedding_backend=none | Đề không bắt dense embedding; đo baseline rồi mới tối ưu |
| ADR05 | Compatible LLM lazy, không default key/model/endpoint | API trường chưa biết; setup/mock không cần key; không mặc định temperature |
| ADR06 | Shared contracts leader-owned | Bốn nhánh độc lập, giảm drift |
| ADR07 | Guard fail-closed, positive workflow TODO | Không cấp quyền bằng JSON của LLM; Phase 0 không làm thay toàn bộ nhóm |
| ADR08 | Eval runnable, incomplete trung thực | Không nhầm smoke tests với feature metrics; tách mock/real |
| ADR09 | Không copy/publish references | Chỉ ghi pattern và đường dẫn local |
| ADR10 | MCP/Reviewer sau mandatory | Giữ owner/điểm checklist, chưa thêm dependencies |

Điều chỉnh: seed đủ 20 đơn/10 sản phẩm và 6 docs ngay vì đề có tối thiểu; thêm common/, evidence/ và docs eval/demo/validation. H2 chunks ổn định cho golden8. Không frontend/Docker/cloud/vector server.

Không sao chép hai pattern nguy hiểm từ demo: random PASS_RATE không là số đo thật; noninteractive auto-yes không là human approval. Thay RAM checkpointer bằng SQLite. Quyền phải enforce bằng code.

Chờ leader: endpoint/model/native-tool/JSON-schema support, quota và phép gọi API, tên/MSSV, GitHub URL, giờ nộp/video destination. Không cản setup/mock. CLI identity/staff là mô hình local, không production authentication.

Đã đối chiếu API chính thức:

- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts): cùng thread khi resume; node chạy lại, không ghi effect trước interrupt.
- [Checkpointers](https://reference.langchain.com/python/langgraph/checkpoints): SqliteSaver trong package riêng phù hợp demo local.

Dependency đã cài/kiểm trên Python **3.11.7**. requirements.lock.txt chứa phiên bản thực tế, không suy từ demo; máy có Python mặc định 3.14.0 nhưng venv dự án dùng 3.11.7.
