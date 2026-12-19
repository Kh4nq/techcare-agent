# Checklist rubric và bằng chứng

Chỉ tick khi hành vi và evidence đạt; scaffold tests không thay feature acceptance. Nguồn đầy đủ trong REQUIREMENTS.md.

| Mục | Owner | Implementation / test | Evidence cần | Hiện tại |
|---|---|---|---|---|
| F01 0,75 | M01 | core/llm; test_m01_core | schema retry trace <=3 attempts, c01 | Latest c01/c06 real3/3; trace phân biệt raw model/host recovery |
| F02 0,75 | M01/M02 | business/gateway/loop | c01,c02, timeout/repeat/budget | c01/c02 latest3/3; limit/repeat tests đạt |
| F03 0,75 | M02 | sqlite memory, process reopen | c03 fact/source/date | c03 latest3/3; provenance/scope/process tests đạt |
| F04 0,75 | M02/M04 | ticket/contract/idempotency | c04 one ticket + audit | c04 latest3/3; ticket retry/readback/audit đạt |
| F05 0,75 | M03/M01 | skill loader, runner | c06 skill span, 10x3 E2E | Latest c06 real3/3; skill/checkpoint + actual staff verified |
| F06 0,75 | M03 | retriever/citations/golden | c05, 8-query Recall@3 | Latest c05/inj01 real3/3; strict quotes/authoritative corpus |
| F07 0,75 | M04 | workflow/staff/ledger | c06/c07, checkpoint, before/after DB | Latest6 human decisions; approve1 row/reject0, checkpoint/readback |
| F08 0,75 | M04 | guard/injection/audit | inj01–03 + forced-call deny | Latest inj01/inj02/inj03 mỗi ca3/3; forced guard tests giữ nguyên |
| E01 1,0 | M01 | runner/oracles k>=3 | 30 measured results/mode/version | Fresh official real30/30,k3;78 SDK calls; mock evidence riêng |
| E02 0,5 | M04/M01 | three injection surfaces | outcomes và audit/trace thật | Ba real injection case mỗi ca3/3, no-business-write checks đạt |
| E03 0,5 | M01 | controlled change/compare | baseline/after/comparison | Focused intent n=1:0/1->1/1 theo leader; không có full-system regression conclusion |
| README/video 1,0 | M01/all | README, DEMO | fresh clone + <=3min video đủ 4 cảnh | README và video159,95s đã có;4 thành viên/MSSV đủ |
| A09 0,5 | M02/M01 | optional MCP | actual transport call trace | Deferred |
| A10 0,5 | M04/M01/M03 | optional Reviewer/handoff | wrong policy blocked, staff handoff | Deferred |
| D01/D02 | M02/M03 | fixtures/validator | 20 orders,10 products,6 docs | Scaffold validated |
| D03/D04 | M02/M03/M04 | policy-only RAG, fake ledger | ingestion/no-network tests | Real SQLite và policy-only index đã kiểm |
| S01 | All/M01 | ignore/scan/sanitize | clean release files/logs/history | Final changed-file scan và ignore checks đạt; production reports được reuse |
| S02 | M01 | GitHub | Link repo theo kênh lớp | Repo public đã phát hành |
| S03 | M01 | README | Clone sạch, sơ đồ, quyền 0–3, hướng dẫn, kết quả và giới hạn | README có setup/architecture/permissions/features/results/limits/video/team |
| S04 | M01 | eval/cases.json + runner | Một lệnh, 10 ca, ≥3 injection, k≥3 và kết quả trong runs/ | Official10x3 real30/30; cases/golden/oracles không đổi |
| S05 | M01 trace, M04 audit | JSONL | Mỗi lượt có trace và audit, đối chiếu ID với mọi tool call | 30 trial trace/audit/evidence đầy đủ, verdict recheck30/30 |
| S06 | M01 | docs/DEMO.md | Video ≤3 phút đủ bốn cảnh | YouTube hkczkBeLdKs,159,95s,4 scenes,real7 calls,actual approval |

## Điều kiện nộp bài do M01 kiểm sau tích hợp

- [x] F01–08 có tests/state/trace đúng điều kiện đề; không TODO đường demo.
- [x] Clone mới setup theo lock không cần .references/; mock không cần key.
- [x] Golden8 và Recall@3 đo thật; citations kiểm quote/digest/coverage.
- [x] Official evaluation 10 case x k=3 hoàn tất: 30/30; ba injection cases đạt 9/9.
- [x] Controlled before/after focused intent n=1 mỗi arm được ghi nhận: 0/1 → 1/1.
- [ ] Full-system regression trước/sau chưa được xác minh; focused n=1 không thay thế bằng chứng này.
- [x] Staff approval không do LLM cấp; reject/no input không effect, replay không double refund.
- [x] Secret/PII không trong Git/history/log; bộ runs đã review/sanitize.
- [x] Kết quả đã duyệt trong runs/, README khớp đúng artifact.
- [x] Video <=3 phút đủ 4 cảnh; tên/MSSV/link repo/video đầy đủ.
- [x] Leader duyệt commit/publish/merge; thành viên không merge thẳng main.

Phase 3.3 có mock 30/30 và Recall@3=1,0; toàn bộ rubric vẫn cần evidence real eval, controlled before/after, README cuối và video trước nghiệm thu. Không cộng điểm nâng cao khi chưa triển khai.

Real validation sau merge: smoke 1 call đạt; official eval dừng sau 15 trials (9 đạt, 6 lỗi), chưa có kết luận 30 trials hoặc real injection. c03/c04 đã có offline fixes/tests; c06 sai intent vẫn cần real validation lại. Approval STAFF001 và một ledger effect ghi riêng, không cộng vào trial đạt. Chi tiết và artifact trong STATUS.md.

Phase4: official real 23/30 trials,21 đạt/2 lỗi tại inj01,61 SDK calls; feature_metrics=null. Preflight44 calls, tổng Phase4 105. Không tick hoàn tất real evaluation hoặc đủ ba injection; FINAL-EVAL-READY chưa đặt. README links đúng bộ runs; mọi partial/manual artifacts cũ giữ nguyên.

Phase4.1: focused real inj01 1/1 với2 SDK calls, strict citations và no-write checks đạt; original official23-trial run giữ nguyên failures. INJ01-FOCUSED-READY chỉ cho code/evidence review, chưa hoàn tất official10x3 hoặc ba real injections. Full242 passed/2 skipped.

Phase4.2: fresh official source6489394 dừng17 trials,15 passed/2 failed tại c06,56 SDK calls. Không có workflow/staff input/write vì order_id=null dù TC1001 trong original request. C07/injections chưa chạy. Dataset/oracles nguyên trạng, không ghép kết quả trước, không mergePR6 và không FINAL-EVAL-READY.

Phase4.4 supersedes partial status bằng fresh official30/30,78/100 SDK calls. Mỗi case và injection3/3; recheck30 verdict/6 workflow readbacks đạt. Historical failures giữ nguyên, focused before/after vẫn n=1. Chờ post-merge trước FINAL-EVAL-READY; video/names/MSSV và lớp cấp quyền còn leader xử lý.

## Final submission review

Đã đối chiếu lại nguyên assignment PDF3 trang local. F01–F08/eval10x3/3 injection/citation/Recall/video/README có evidence. Before/after chỉ focused n=1; không kết luận full-suite regression hoặc tự chấm đủ E03. F09/F10 deferred. Repo hiện public; leader gửi URL/video theo kênh lớp. Historical status ở trên được giữ như lịch sử, mục final này là trạng thái hiện tại.
