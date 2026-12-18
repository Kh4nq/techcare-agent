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

- Chưa triển khai nghiệp vụ.
- Nhánh và thay đổi chính đang chờ cập nhật.
- Lệnh smoke test, kết quả và phần còn thiếu đang chờ cập nhật.
