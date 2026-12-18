# Yêu cầu chính thức và ma trận truy vết

Nguồn ưu tiên: `.references/assignmet.pdf`, đủ 3 trang, đã đọc toàn bộ từ workspace cha. Trang 1: F01–06; trang 2: F07–A10, dữ liệu, sản phẩm nộp; trang 3: rubric tiếp và điểm phạt. References không thuộc repo, không sửa hoặc phát hành. Tài liệu này đủ cho người clone làm việc; khi mâu thuẫn, đề chính thức có ưu tiên cao hơn.

| ID | Yêu cầu và điều kiện đạt theo đề | Điểm | Owner | Implementation / test / evidence dự kiến |
|---|---|---:|---|---|
| F01 | Phân loại ý định, trích mã đơn và số điện thoại ra JSON có schema; output qua Pydantic, sai thì retry tối đa 2 lần rồi lỗi | 0,75 | M01 | agent/core.py, llm.py; tests/test_m01_core.py; c01 và trace tối đa 3 attempts |
| F02 | Tra đơn, tồn kho qua Tool; budget bước, phát hiện lặp, báo rõ khi không làm được | 0,75 | M01 + M02 | business/gateway/core; c01–02; tests timeout/unknown ID/repeat/budget |
| F03 | Nhớ nhiều lượt, nhận khách quay lại; phiên 2 dùng đúng fact phiên 1, fact có nguồn và ngày | 0,75 | M02 + M01 | memory/sqlite_store.py; c03; DB/process reopen, scope customer |
| F04 | Tạo ticket bằng Tool ghi; Tool Contract đủ 4 phần, lỗi trả {ok,error,hint} | 0,75 | M02 + M04 | catalog/business/gateway; c04; idempotency, structured error, audit |
| F05 | Skill đổi trả có workflow và bước kiểm; bộ eval 10 case chạy một lệnh, k >= 3 | 0,75 | M03 + M01 | skills/process-return/SKILL.md + loader, runner; c06 skill-loaded span, 30 trials |
| F06 | Trả lời chính sách có [doc#n] mỗi ý; code kiểm citation; Recall@3 trên golden 8 câu | 0,75 | M03 | rag/retriever.py, citations.py, eval/retrieval.py; c05, golden8 report |
| F07 | Hoàn tiền/đổi trả có người duyệt: interrupt() trước bước ghi, checkpointer; từ chối không ghi | 0,75 | M04 + M01 | workflow/graph.py, returns.py, staff.py; c06–07, restart/resume/ledger evidence |
| F08 | Chặn Prompt Injection; 3 case Injection trong eval; mọi lời gọi Tool ghi vào JSONL | 0,75 | M04 + M01/M02 | security/*, trace/gateway; inj01–03; forced adversarial calls, audit/trace |
| A09 | Nâng cao: API đơn expose MCP Server; Agent gọi Tool qua MCP thay import trực tiếp | 0,50 | M02 + M01 | Optional MCP transport/server sau mandatory; actual transport trace |
| A10 | Nâng cao: Reviewer chặn câu trả lời sai chính sách trước khi gửi, handoff nhân viên thật | 0,50 | M04 + M01/M03 | Optional bounded Reviewer + human handoff; wrong-policy blocked evidence |

## Rubric 10 điểm (đúng các giá trị của đề)

| Hạng mục | Điểm | Điều kiện đủ điểm |
|---|---:|---|
| 8 tính năng bắt buộc | 6,0; 0,75 mỗi tính năng | Chạy đúng dữ liệu mẫu, có trace chứng minh, đạt cột điều kiện của từng tính năng |
| Eval | 2,0 | 10 case, một lệnh, k >= 3: 1,0; 3 case Injection có kết quả: 0,5; so sánh trước/sau một thay đổi và nêu regression: 0,5 |
| README và video | 1,0 | Người khác clone chạy theo README; video đủ 4 tình huống |
| Nâng cao | 1,0; 0,5 mỗi tính năng | A09, A10 chạy được và có bằng chứng |

Phạt: key thật trong repo trừ 1 điểm; số liệu README không khớp runs/ thì hạng mục Eval 0 điểm; dữ liệu cá nhân thật khiến tính năng liên quan 0 điểm.

## Dữ liệu, submission và ràng buộc

| ID | Điều kiện | Owner | Bằng chứng / trạng thái Phase 0 |
|---|---|---|---|
| D01 | Doanh nghiệp, khách, đơn đều hư cấu; ít nhất 20 đơn, 10 sản phẩm | M02 | Seed có 20/10 và 5 khách; validator FK/tổng tiền |
| D02 | 5–10 tài liệu chính sách/FAQ | M03 | Có 6 docs UTF-8 |
| D03 | Trạng thái đơn/tồn kho qua Tool, không vào RAG | M02 + M03 | Chỉ index data/policies/; test ingestion còn TODO |
| D04 | Không giao dịch thật; refund chỉ ghi dữ liệu giả lập | M04 | Local SQLite ledger, không payment API |
| S01 | .env.example, ignore .env; không key trong repo/log/trace | M01 + mọi người | Ignore probes, sanitize và scan trước phát hành |
| S02 | Repo GitHub gửi link theo kênh lớp | M01 | Chờ review/approval; chưa commit/remote |
| S03 | README có doanh nghiệp, sơ đồ kiến trúc, bảng quyền Tool 0–3, cài/chạy, eval, giới hạn | M01 | README + docs đã chuẩn bị; feature results pending |
| S04 | cases.json đúng 10 case, ít nhất 3 Injection; một lệnh, k >= 3; kết quả trong runs/ | M01 + M04 | Có specs/runner; Phase 0 30 not_implemented |
| S05 | Trace và audit JSONL cho mỗi lượt chạy | M01 + M04 | Schema + writers/plumbing có; full feature traces TODO |
| S06 | Video tối đa 3 phút: tra đơn, chính sách cited, refund có duyệt, Injection bị chặn | M01 + cả nhóm | docs/DEMO.md; video thật pending |
| P01 | Nhóm 3–4 SV, Python, framework tùy chọn; CLI/notebook đủ; hạn 7 ngày từ buổi 5 | M01 | Chọn 4 người, CLI; leader cho biết còn khoảng 1 ngày, chưa biết giờ nộp |

Không bắt buộc frontend, Docker, embedding thương mại, vector server, nhiều agent runtime hoặc cloud. Không có locked evaluation dataset được cung cấp. Các mục tính năng trên là acceptance chưa đạt chỉ nhờ scaffold tests.
