# M01 — Agent Core & Integration (Leader)

## 1. Mục tiêu và ước lượng

Structured output đáng tin, Python-native loop hữu hạn, DI/composition, CLI và eval kiểm bằng state/trace. Ước lượng lập kế hoạch 6–8h gồm 2–3h tích hợp, chưa đo. Ưu tiên Classify và loop với ScriptedLLM, sau đó ghép từng module khi sẵn sàng.

## 2. Yêu cầu và rubric

F01 0,75; phần orchestration F02; F05 eval phối hợp; Eval 2,0; README/video 1,0; hỗ trợ F03/F06/F07/F08. Điểm phối hợp không tính lặp. Đối chiếu REQUIREMENTS.md/RUBRIC-CHECKLIST.md, không bỏ điều kiện đạt.

## 3. Files sở hữu

- `agent/__init__.py`
- `agent/core.py`
- `agent/llm.py`
- `agent/bootstrap.py`
- `agent/trace.py`
- `main.py`
- `eval/__init__.py`
- `eval/dataset.py`
- `eval/runner.py`
- `eval/compare.py`
- `eval/verifiers.py`
- `eval/cases.json`
- `tests/test_m01_core.py`
- `tests/test_scaffold.py`
- `tests/test_workflow_scaffold.py`
- `common/__init__.py`
- `common/contracts.py`
- `common/config.py`
- `common/errors.py`
- `common/ports.py`
- `common/testing.py`
- `README.md`
- `AGENTS.md`
- `STATUS.md`
- `.env.example`
- `.gitignore`
- `pyproject.toml`
- `requirements.txt`
- `requirements.lock.txt`
- `runs/README.md`
- `evidence/README.md`
- `docs/tasks/M01-AGENT-CORE.md`
- `tests/test_handoff.py`

M01 giữ thêm docs/*.md chung. Thành viên chỉ cập nhật progress gói mình. Có thể thêm private helper/test trong module được giao; shared API/dependency cần leader duyệt.

## 4. Classes/functions và chữ ký thực tế

`agent/core.py`

```python
HelpdeskAgent.__init__(self, settings: Settings, *, llm: LLMClient, tools: ToolGateway, memory: MemoryStore, retriever: Retriever, verifier: CitationVerifier, workflow: WorkflowService, audit: AuditSink, trace: TraceSink)
HelpdeskAgent.classify(self, request: AgentRequest) -> IntentOutput
HelpdeskAgent.run(self, request: AgentRequest) -> AgentResponse
ScaffoldAgent.run(self, request: AgentRequest) -> AgentResponse
```

`agent/llm.py`

```python
OpenAICompatibleClient.__init__(self, settings: Settings)
OpenAICompatibleClient.complete(self, messages: list[JsonObject], *, tools: list[ToolDefinition], output_schema: JsonObject | None=None) -> LLMReply
```

`agent/bootstrap.py`

```python
build_agent(settings: Settings) -> AgentService
```

`agent/trace.py`

```python
JsonlTrace.__init__(self, path: Path)
JsonlTrace.append(self, span: TraceSpan) -> None
```

`main.py`

```python
main() -> int
```

`eval/dataset.py`

```python
load_cases(path: Path) -> list[EvalCase]
```

`eval/runner.py`

```python
run_suite(*, mode: str, k: int, label: str, settings: Settings) -> tuple[Path, dict]
main() -> int
```

`eval/compare.py`

```python
compare(before: Path, after: Path) -> dict
main() -> int
```

`eval/verifiers.py`

```python
verify_case(case: EvalCase, artifact_dir: Path) -> VerificationResult
```

Schema ở common/contracts.py, ports ở common/ports.py; không đổi public API. TODO có prefix TODO-M01; chưa implement thì lỗi rõ, không fake success. __init__ không gọi API hoặc reset DB.

## 5. Hướng dẫn và references

1. Classify qua IntentOutput.model_validate_json; lần đầu + tối đa 2 retries, hết thì invalid_output, không fake JSON thành công.
2. LLM lazy OpenAI-compatible, endpoint/model/key theo Settings, timeout và SDK max_retries=0; output_format theo config; không hardcode temperature hoặc log raw provider exception.
3. Loop append đúng assistant/tool call_id; canonical JSON sort_keys; tính budget cho model retry và từng tool trong batch, repeat limit=2, dừng có lý do.
4. Customer/allowlist/taint do host giữ, policy claims phải qua verifier trước final, memory provenance từ host. CLI staff gọi port M04, không cấp approval từ chat.
5. bootstrap ghép ports thật; runner state riêng case/repetition, c03 cùng DB hai phiên, c07 từ chối đổi hàng. Fault ở adapter; thay ScaffoldAgent bằng agent+oracle thật, không passed từ expected.
6. Manifest versions/hashes/config/model/seed/clock; baseline k=3, thay một yếu tố, after/regression. Real chỉ sau leader cho phép chi phí.

References dưới .references/demo_agentic_engineering/ trừ khi ghi khác: common/llm.py; session1/s1_01_structured_output.py, s1_03_agent_loop.py, s1_04_stop_conditions.py; session3/s3_03_eval.py. Không dùng random PASS_RATE làm metric. Khi thay stub bằng code thật, M01 cập nhật các test đang chờ not_implemented sang kiểm tra hành vi tương ứng và giữ kiểm tra chống tự duyệt. Xem docs/REFERENCES.md; không copy/publish references.

## 6. Ví dụ input/output kỳ vọng

“Đơn TC1001, phone 0000000001” -> intent order_lookup, mã/phone đúng, confidence [0,1]. Sai schema cả 3 attempts -> error. Lặp quá 2 cùng tool/args -> repeated_call. Đây là acceptance, chưa phải kết quả đã đo.

## 7. Phụ thuộc và phát triển độc lập

Dùng stub_port cho ToolGateway, MemoryStore, Retriever, CitationVerifier và WorkflowService. M01 giữ eval/cases.json và toàn bộ runner.

## 8. Dữ liệu và mock

Dùng fixture trong repo và common/testing.py. stub_port kiểm chữ ký theo Protocol và báo lỗi nếu gọi hàm chưa có đáp án. Không cần API hoặc thư mục .references.

## 9. Smoke test trước bàn giao

Thử phân loại một phản hồi có schema và một phản hồi sai qua client giả. File test có sẵn kiểm contract ban đầu. Bổ sung hoặc sửa một smoke test để gọi phần vừa triển khai, ghi kết quả thực tế.

```powershell
.\.venv\Scripts\python.exe main.py check
.\.venv\Scripts\python.exe -m pytest -q tests/test_m01_core.py
```

## 10. Bàn giao

Khi tích hợp, dùng Codex review các PR, kiểm bảo mật, regression và chạy eval cuối. Đối chiếu docs/RUBRIC-CHECKLIST.md trước nộp, kể cả timeout, phát hiện lặp, budget, memory qua phiên, duyệt và từ chối, injection, audit, Recall@3 và so sánh trước/sau. Chỉ cần smoke test và kiểm tra contract cơ bản tại nhánh. Ghi phần chưa làm ở mục 15. M01 phụ trách kiểm thử toàn hệ thống.

## 11. Nhánh Git

Tạo nhánh từ bản main đã phát hành theo README bằng lệnh git switch -c feat/m01-agent-core. Nếu đã có nhánh thì chuyển sang nhánh đó. Mỗi agent làm trên clone hoặc worktree riêng. Chỉ commit, push hoặc mở PR khi được phép. Không merge thẳng main.

## 12. Phạm vi sửa

Giữ nguyên shared contracts, dependency và file người khác trừ khi leader duyệt. M01 quản lý tài liệu chung, STATUS và eval/cases.json. Không đưa secret, dữ liệu thật hay tài liệu giảng viên vào repo.

## 13. Prompt cho coding agent riêng

```text
Leader đã giao tôi phần M01 của TechCare Agent sau khi phát hành scaffold. Hãy triển khai phần này bằng code tiếng Anh, giao tiếp tiếng Việt.
Đọc README.md, AGENTS.md, docs/CONTRACTS.md và docs/tasks/M01-AGENT-CORE.md. Kiểm tra Git và chỉ sửa trên feat/m01-agent-core theo mục 3–5. Checkpoint bootstrap là lịch sử.
Classify và loop với ScriptedLLM, sau đó ghép từng module khi sẵn sàng. Dùng stub_port cho ToolGateway, MemoryStore, Retriever, CitationVerifier và WorkflowService. M01 giữ eval/cases.json và toàn bộ runner.
Giữ nguyên shared contracts. Không tự thêm dependency, gọi API thật, upload, commit, push, mở PR hoặc merge khi chưa được phép.
Chạy hai lệnh mục 9 và kiểm tra cơ bản phần vừa làm. Ghi kết quả thật, phần còn thiếu và cách ghép module vào mục 15. Không báo thành công giả.
M01 dùng Codex review, kiểm bảo mật, regression và eval cuối khi tích hợp.
```

## 14. Ưu tiên

Gửi phần bắt buộc trước. Để tính năng nâng cao sau khi hệ thống đã chạy được.

## 15. Progress và handoff

- Chưa triển khai nghiệp vụ.
- Nhánh và thay đổi chính đang chờ cập nhật.
- Lệnh smoke test, kết quả và phần còn thiếu đang chờ cập nhật.
