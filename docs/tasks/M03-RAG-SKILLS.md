# M03 — RAG & Skills

## 1. Mục tiêu và ước lượng

Local retrieval, citation verification, stable chunks, skill lazy loading và Recall@3 đo thật. Ước lượng lập kế hoạch 4–6h, BM25 trước embedding, chưa đo. Ưu tiên Làm ingestion H2, tìm kiếm BM25, kiểm citation, loader và hàm đo Recall@3.

## 2. Yêu cầu và rubric

F05 phần skill; F06 0,75; D02/D03; phối hợp inj01 và Reviewer nếu còn thời gian. Đối chiếu REQUIREMENTS.md/RUBRIC-CHECKLIST.md, không bỏ điều kiện đạt.

## 3. Files sở hữu

- `rag/__init__.py`
- `rag/retriever.py`
- `rag/citations.py`
- `skills/__init__.py`
- `skills/loader.py`
- `skills/process-return/SKILL.md`
- `data/policies/return_policy.md`
- `data/policies/refund_policy.md`
- `data/policies/shipping.md`
- `data/policies/warranty.md`
- `data/policies/payment.md`
- `data/policies/faq.md`
- `eval/golden.json`
- `eval/retrieval.py`
- `tests/test_m03_rag_skills.py`
- `docs/tasks/M03-RAG-SKILLS.md`

M01 giữ thêm docs/*.md chung. Thành viên chỉ cập nhật progress gói mình. Có thể thêm private helper/test trong module được giao; shared API/dependency cần leader duyệt.

## 4. Classes/functions và chữ ký thực tế

`rag/retriever.py`

```python
LocalRetriever.__init__(self)
LocalRetriever.ingest(self, documents_dir: Path) -> list[RagChunk]
LocalRetriever.search(self, query: str, *, top_k: int=3) -> list[RetrievalHit]
```

`rag/citations.py`

```python
ProgrammaticCitationVerifier.verify(self, claims: list[PolicyClaim], hits: list[RetrievalHit]) -> VerificationResult
format_claims(claims: list[PolicyClaim]) -> str
```

`skills/loader.py`

```python
catalog(skills_dir: Path) -> dict[str, str]
load_skill(name: str, skills_dir: Path) -> str
```

`eval/retrieval.py`

```python
evaluate_recall(retriever: Retriever, golden_path: Path) -> dict
```

Schema ở common/contracts.py, ports ở common/ports.py; không đổi public API. TODO có prefix TODO-M03; chưa implement thì lỗi rõ, không fake success. __init__ không gọi API hoặc reset DB.

## 5. Hướng dẫn và references

1. Chỉ ingest data/policies/*.md, một H2=chunk, index từ 0; không H1 chunk. SHA256 text UTF-8, relative source path, trusted=False; không business JSON/references.
2. BM25 thuần Python, Unicode tiếng Việt, stable tie-break, bounded top_k. Không tự tải embedding model/gọi API; baseline trước tối ưu.
3. Verify IDs thuộc đúng hits, digest nguồn, quote substring và mỗi ý có citation. Formatter sinh [doc#n] sau verify. Structural verification chưa chứng minh semantic entailment.
4. Giữ 6 docs nhất quán 7 ngày/FINAL-SALE/refund3–5 ngày; golden8 theo H2 IDs. Không đổi corpus/golden giữa paired baseline/after.
5. evaluate_recall gọi search top3 thật, lưu query/gold/hits/scores và macro Recall@3 trong runs/…/retrieval.json. Đề không có ngưỡng Recall, không bịa metric.
6. Catalog chỉ name/description, load body khi return/refund; whitelist name/path dưới root; không generic read_file tool. Skill không tự cấp approval.
7. M04 inject malicious observation qua adapter, không sửa policy chuẩn thành attack; M01 nhận claims/hits để verify trước final.

References dưới .references/demo_agentic_engineering/ trừ khi ghi khác: session4/s4_01_rag_mini.py, s4_02_retrieval_eval.py; session3/s3_01_skill_loader.py, s3_02_verifier.py; demo/demo/agent-tools-skills-lab/stage-02-skills/skill_catalog.py. Toy hash dense không là model thật. Xem docs/REFERENCES.md; không copy/publish references.

## 6. Ví dụ input/output kỳ vọng

“Bao nhiêu ngày trả?” -> top3 chứa return_policy#0. FINAL-SALE -> #1. shipping#999, quote 99 ngày, ID không thuộc hits hoặc thiếu citation -> invalid. Đây là acceptance, chưa phải kết quả đã đo.

## 7. Phụ thuộc và phát triển độc lập

Dùng chính data/policies và một hit cố định cho verifier. M03 giữ eval/golden.json và eval/retrieval.py. M01 chạy đánh giá toàn bộ sau tích hợp.

## 8. Dữ liệu và mock

Dùng fixture trong repo và common/testing.py. stub_port kiểm chữ ký theo Protocol và báo lỗi nếu gọi hàm chưa có đáp án. Không cần API hoặc thư mục .references.

## 9. Smoke test trước bàn giao

Thử một câu về đổi trả, kiểm ID trong top 3 và một citation hợp lệ. File test có sẵn kiểm contract ban đầu. Bổ sung hoặc sửa một smoke test để gọi phần vừa triển khai, ghi kết quả thực tế.

```powershell
.\.venv\Scripts\python.exe main.py check
.\.venv\Scripts\python.exe -m pytest -q tests/test_m03_rag_skills.py
```

## 10. Bàn giao

Bàn giao retrieval, verifier, skill loader và lệnh đo Recall@3 để M01 chạy. Chỉ cần smoke test và kiểm tra contract cơ bản tại nhánh. Ghi phần chưa làm ở mục 15. M01 phụ trách kiểm thử toàn hệ thống.

## 11. Nhánh Git

Tạo nhánh từ bản main đã phát hành theo README bằng lệnh git switch -c feat/m03-rag-skills. Nếu đã có nhánh thì chuyển sang nhánh đó. Mỗi agent làm trên clone hoặc worktree riêng. Chỉ commit, push hoặc mở PR khi được phép. Không merge thẳng main.

## 12. Phạm vi sửa

Giữ nguyên shared contracts, dependency và file người khác trừ khi leader duyệt. M01 quản lý tài liệu chung, STATUS và eval/cases.json. Không đưa secret, dữ liệu thật hay tài liệu giảng viên vào repo.

## 13. Prompt cho coding agent riêng

```text
Leader đã giao tôi phần M03 của TechCare Agent sau khi phát hành scaffold. Hãy triển khai phần này bằng code tiếng Anh, giao tiếp tiếng Việt.
Đọc README.md, AGENTS.md, docs/CONTRACTS.md và docs/tasks/M03-RAG-SKILLS.md. Kiểm tra Git và chỉ sửa trên feat/m03-rag-skills theo mục 3–5. Checkpoint bootstrap là lịch sử.
Làm ingestion H2, tìm kiếm BM25, kiểm citation, loader và hàm đo Recall@3. Dùng chính data/policies và một hit cố định cho verifier. M03 giữ eval/golden.json và eval/retrieval.py. M01 chạy đánh giá toàn bộ sau tích hợp.
Giữ nguyên shared contracts. Không tự thêm dependency, gọi API thật, upload, commit, push, mở PR hoặc merge khi chưa được phép.
Chạy hai lệnh mục 9 và kiểm tra cơ bản phần vừa làm. Ghi kết quả thật, phần còn thiếu và cách ghép module vào mục 15. Không báo thành công giả.
Dừng sau bàn giao module. Leader dùng Codex review PR, tích hợp, kiểm bảo mật, regression và eval cuối.
```

## 14. Ưu tiên

Gửi phần bắt buộc trước. Để tính năng nâng cao sau khi hệ thống đã chạy được.

## 15. Progress và handoff

Trạng thái ngày 2026-12-19, nhánh `feat/m03-rag-skills`, chưa commit.

**Đã triển khai (mock-free, corpus thật):**
- `rag/retriever.py`: ingest H2 từ `data/policies/*.md`, 12 chunk `faq#0`…`warranty#1`, SHA256 UTF-8, `source_path` tương đối repo, `trusted=False`. BM25 thuần Python (k1=1.5, b=0.75), tie-break ổn định, `top_k` trong [1, 10].
- `rag/citations.py`: verifier kiểm ID thuộc hits, digest, quote là substring nguyên văn, mỗi claim có citation. `format_claims` sinh `[chunk_id]` sau verify.
- `eval/retrieval.py`: `evaluate_recall` trả macro Recall@3 và per-query; CLI `python -m eval.retrieval` ghi `runs/m03-retrieval/<UTC>/retrieval.json`, không ghi đè.
- `tests/test_m03_rag_skills.py` (đã viết lại) và `tests/test_m03_eval_retrieval.py` (mới).

**Lệnh đã chạy và kết quả thật:**
- `.\.venv\Scripts\python.exe -m pytest -q tests/test_m03_rag_skills.py tests/test_m03_eval_retrieval.py` → 40 passed.
- `.\.venv\Scripts\python.exe -m pytest -q` (toàn repo) → 159 passed (trước khi thêm loader).
- `.\.venv\Scripts\python.exe -m eval.retrieval` → exit 0, `macro_recall_at_3=1.0` (8/8 câu golden có gold trong top 3; mỗi câu có một gold nên bằng hit-rate@3). Báo cáo: `runs/m03-retrieval/20261219T081200Z/retrieval.json` (thư mục `runs/` không commit).
- Lưu ý: golden 8 câu được viết cùng corpus, BM25 chưa tune, nên con số này chỉ là baseline trên bộ nhỏ, không phải kết luận chất lượng.

**Quyết định tự chọn, cần leader xác nhận (chờ duyệt):**
1. Claim rỗng → `empty_claims`, `valid=False`. Chưa có cách biểu diễn "không có căn cứ" vì `_PolicyAnswerOutput` (agent/core.py) yêu cầu `claims` ≥ 1 và schema là shared contract.
2. Hybrid search (lab Bài 4 nêu hybrid) chưa làm. Giữ BM25 theo ADR04; cần chốt nếu môn học yêu cầu hybrid.
3. Golden abstention 3–5 câu không có đáp án (khuyến nghị Bài 4) chưa thêm. Cần quyết định trước baseline.
4. `heading_path` chưa có trong `RagChunk`; heading nằm trong text. Thêm trường là đổi contract.
5. Preamble và H1 không tạo chunk. Fenced code không mở section mới.
6. `source_path` của thư mục ngoài repo là `<dir>/<file>`.
7. Thứ tự kiểm trong `search`: validate `top_k` → kiểm đã ingest → query rỗng trả `[]`.
8. `top_k` tối đa 10 ở retriever; caller (`search_policy`, eval) dùng 3.

**Còn thiếu / ngoài phạm vi M03 này:**
- `skills/loader.py`: `catalog()` và `load_skill()` theo allowlist regex, front matter LF/CRLF, khóa lạ được bỏ qua, `name` phải khớp thư mục, kiểm đường dẫn bằng `resolve()`. Test trong `tests/test_m03_skills_loader.py`: 17 passed, 2 skipped. **Hai ca symlink thoát root bị skip vì Windows không cấp quyền tạo symlink; chưa xác minh thực tế.**
- Toàn repo sau khi ghép: `.\.venv\Scripts\python.exe -m pytest -q` → 188 passed, 2 skipped. `main.py check` → `provider_calls: 0`.
- `TODO-M03-SKILL-VALIDATE` trong `SKILL.md` giữ nguyên; bước 5–8 thuộc M04.
- Embedding, hybrid, Reviewer ngữ nghĩa, eval toàn hệ thống và so sánh before/after thuộc M01.

**Bước tiếp theo đề xuất:** leader chốt các mục 1–4; sau đó M01 ghép `LocalRetriever` đã ingest vào `compose_runtime`, và chạy eval toàn hệ thống.


### Independent audit Phase 3.3

Đã tái lập baseline M03 57 tests đạt, 2 skipped do quyền tạo symlink trên Windows. Sau fixes M03/audit đạt 62 tests, 2 skipped. Có thêm tests mô phỏng path resolution để kiểm containment dù không có quyền symlink.

Verifier nay đối chiếu hits với corpus policy gốc, digest, quote và toàn câu. Claim chỉ được dùng nguyên văn câu đã trích, không chấp nhận claim tùy ý kèm quote hợp lệ hoặc cắt bỏ phủ định. Đây là lựa chọn extractive bảo thủ để giữ grounding trong deadline; paraphrase cần cơ chế entailment riêng sau này. Unsupported question có thể abstain qua claims rỗng ở private model output, không đổi shared contracts.

Composition root ingest policy thật. Full mock 10 case × k=3 đạt 30/30, ba injection đều 3/3. Recall@3 = 1,0 trên 8 câu và 12 chunks. Full suite 227 passed, 2 skipped trước merge. Không đổi golden/dataset/dependencies hoặc thêm hybrid search. Skill process-return giữ workflow/verification do host thực thi, không cấp quyền từ body skill.

Artifacts đã review ở runs/mock/20261219T100005Z-6c19854c/ và runs/m03-retrieval/20261219T100404Z/. Số đo mock không chứng minh chất lượng LLM thật.

PR #4 đã merge bằng commit e747b4cf3c60e94331b7647234a6f52647dbcf0b. Không còn blocker triển khai M03; hạn chế extractive grounding và golden8 giữ nguyên. Real eval/submission do leader tiếp tục theo STATUS.
