# Tham khảo và pattern đã kiểm tra

Đã liệt kê đệ quy .references/, bỏ __MACOSX/__pycache__/.DS_Store, đọc assignment đầy đủ 3 trang và các phần slide/demo liên quan. Không đọc toàn bộ HTML trùng lặp, không sửa/copy/publish tài liệu. Đường dẫn dưới đây tính từ workspace cha; clone không cần các file này để chạy scaffold.

| Chủ đề | File dưới .references/demo_agentic_engineering/ | Pattern |
|---|---|---|
| Structured output | session1/s1_01_structured_output.py | Validation + bounded retry |
| Loop/stop | session1/s1_03_agent_loop.py, s1_04_stop_conditions.py | Observations, budget, canonical repeated args |
| Memory | session2/s2_02_memory.py | Source/date, lifecycle, selective recall; TechCare thêm SQLite/customer scope |
| Tool contract | session2/s2_04_tool_contract.py | Tên/mô tả/typed args/ví dụ, error/hint |
| Skill | session3/s3_01_skill_loader.py | Metadata trước, body lazy |
| Verifier/eval | session3/s3_02_verifier.py, s3_03_eval.py | State readback, idempotency, k repeats/regression; không dùng random PASS_RATE |
| RAG | session4/s4_01_rag_mini.py, s4_02_retrieval_eval.py | Local index, citation IDs, golden Recall@3; toy dense không là embedding model thật |
| Workflow | session5/s5_01_workflow_langgraph.py | interrupt/thread/checkpoint; bỏ auto-yes khi noninteractive |
| Security | session5/s5_03_injection_guard.py | Least privilege/taint/approval/audit ngoài model |
| MCP optional | session4/s4_03_mcp_server.py, s4_04_mcp_agent.py | Discovery/call stdio thay direct import |
| Multi-agent optional | session5/s5_02_multi_agent.py | Phân vai đọc/ghi, không cần cho mandatory |
| LLM config | common/llm.py | Mock mặc định, lazy real client |

Đã xem thêm .references/demo/demo/agent-tools-skills-lab/stage-02-skills/skill_catalog.py: metadata/catalog và whitelist path. `.references/demo/demo/spec.md` là lab Streamlit riêng, không áp lên đề chính. Link-slide.txt đã xem danh mục; supplementary links không cần tải để resolve yêu cầu.

Slide liên quan: buổi 2 trang PDF 63/66/69 (contract/levels/errors); buổi 3 trang 40–58,63–75 (trace, verifier, eval, regression); buổi 4 phần RAG/Recall; buổi 5 trang 23–25,65–77 (interrupt/checkpoint/injection/audit). M01 giữ contracts, mọi người dùng tóm tắt này và task thay vì chép slides.

SHA256 assignment đã đọc: `9fd487a2974012bb453f63ad00fd686c114666a32a606987ab815e379ca85061`. Không lưu bản sao reference trong repo.
