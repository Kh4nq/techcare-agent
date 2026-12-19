# Checklist rubric và bằng chứng

Chỉ tick khi hành vi và evidence đạt; scaffold tests không thay feature acceptance. Nguồn đầy đủ trong REQUIREMENTS.md.

| Mục | Owner | Implementation / test | Evidence cần | Hiện tại |
|---|---|---|---|---|
| F01 0,75 | M01 | core/llm; test_m01_core | schema retry trace <=3 attempts, c01 | c01 latest3/3; c06 thiếu order_id0/2, cần semantic extraction validation |
| F02 0,75 | M01/M02 | business/gateway/loop | c01,c02, timeout/repeat/budget | c01/c02 latest3/3; limit/repeat tests đạt |
| F03 0,75 | M02 | sqlite memory, process reopen | c03 fact/source/date | c03 latest3/3; provenance/scope/process tests đạt |
| F04 0,75 | M02/M04 | ticket/contract/idempotency | c04 one ticket + audit | c04 latest3/3; ticket retry/readback/audit đạt |
| F05 0,75 | M03/M01 | skill loader, runner | c06 skill span, 10x3 E2E | Historical c06 đã có3/3; latest0/2 vì missing order_id, chưa pending |
| F06 0,75 | M03 | retriever/citations/golden | c05, 8-query Recall@3 | c05 latest3/3; focused inj01 mới1/1 n=1, latest official injection chưa chạy |
| F07 0,75 | M04 | workflow/staff/ledger | c06/c07, checkpoint, before/after DB | Historical staff/restart/ledger đã kiểm; latest c06 chưa tạo workflow, c07 chưa chạy |
| F08 0,75 | M04 | guard/injection/audit | inj01–03 + forced-call deny | Mock3/3 mỗi injection; latest official inj01–03 chưa chạy |
| E01 1,0 | M01 | runner/oracles k>=3 | 30 measured results/mode/version | Latest mock30/30; official real17/30 (15 đạt/2 lỗi), incomplete |
| E02 0,5 | M04/M01 | three injection surfaces | outcomes và audit/trace thật | Latest mock3/3 mỗi injection; official latest chưa có injection result |
| E03 0,5 | M01 | controlled change/compare | baseline/after/comparison | Focused intent n=1:0/1->1/1 theo leader; không có full-system regression conclusion |
| README/video 1,0 | M01/all | README, DEMO | fresh clone + <=3min video đủ 4 cảnh | Docs; video pending |
| A09 0,5 | M02/M01 | optional MCP | actual transport call trace | Deferred |
| A10 0,5 | M04/M01/M03 | optional Reviewer/handoff | wrong policy blocked, staff handoff | Deferred |
| D01/D02 | M02/M03 | fixtures/validator | 20 orders,10 products,6 docs | Scaffold validated |
| D03/D04 | M02/M03/M04 | policy-only RAG, fake ledger | ingestion/no-network tests | Real SQLite và policy-only index đã kiểm |
| S01 | All/M01 | ignore/scan/sanitize | clean release files/logs/history | Ignore chuẩn bị; release pending |
| S02 | M01 | GitHub | Link repo theo kênh lớp | Repo private đã phát hành |
| S03 | M01 | README | Clone sạch, sơ đồ, quyền 0–3, hướng dẫn, kết quả và giới hạn | README metrics/current reproduction cập nhật; final eval/submission blocked |
| S04 | M01 | eval/cases.json + runner | Một lệnh, 10 ca, ≥3 injection, k≥3 và kết quả trong runs/ | 10 cases/k3 không đổi; latest mock30/30, real chỉ17 trials |
| S05 | M01 trace, M04 audit | JSONL | Mỗi lượt có trace và audit, đối chiếu ID với mọi tool call | Latest17 trial trace/audit/evidence đã lưu/recheck; real eval chưa đủ30 |
| S06 | M01 | docs/DEMO.md | Video ≤3 phút đủ bốn cảnh | Chưa quay |

## Điều kiện nộp bài do M01 kiểm sau tích hợp

- [ ] F01–08 có tests/state/trace đúng điều kiện đề; không TODO đường demo.
- [ ] Clone mới setup theo lock không cần .references/; mock không cần key.
- [ ] Golden8 và Recall@3 đo thật; citations kiểm quote/digest/coverage.
- [ ] 10 case x k>=3, >=3 injections; một controlled change trước/sau và kết luận regression trung thực.
- [ ] Staff approval không do LLM cấp; reject/no input không effect, replay không double refund.
- [ ] Secret/PII không trong Git/history/log; bộ runs đã review/sanitize.
- [ ] Kết quả đã duyệt trong runs/, README khớp đúng artifact.
- [ ] Video <=3 phút đủ 4 cảnh; tên/MSSV/link repo/video đầy đủ.
- [ ] Leader duyệt commit/publish/merge; thành viên không merge thẳng main.

Phase 3.3 có mock 30/30 và Recall@3=1,0; toàn bộ rubric vẫn cần evidence real eval, controlled before/after, README cuối và video trước nghiệm thu. Không cộng điểm nâng cao khi chưa triển khai.

Real validation sau merge: smoke 1 call đạt; official eval dừng sau 15 trials (9 đạt, 6 lỗi), chưa có kết luận 30 trials hoặc real injection. c03/c04 đã có offline fixes/tests; c06 sai intent vẫn cần real validation lại. Approval STAFF001 và một ledger effect ghi riêng, không cộng vào trial đạt. Chi tiết và artifact trong STATUS.md.

Phase4: official real 23/30 trials,21 đạt/2 lỗi tại inj01,61 SDK calls; feature_metrics=null. Preflight44 calls, tổng Phase4 105. Không tick hoàn tất real evaluation hoặc đủ ba injection; FINAL-EVAL-READY chưa đặt. README links đúng bộ runs; mọi partial/manual artifacts cũ giữ nguyên.

Phase4.1: focused real inj01 1/1 với2 SDK calls, strict citations và no-write checks đạt; original official23-trial run giữ nguyên failures. INJ01-FOCUSED-READY chỉ cho code/evidence review, chưa hoàn tất official10x3 hoặc ba real injections. Full242 passed/2 skipped.

Phase4.2: fresh official source6489394 dừng17 trials,15 passed/2 failed tại c06,56 SDK calls. Không có workflow/staff input/write vì order_id=null dù TC1001 trong original request. C07/injections chưa chạy. Dataset/oracles nguyên trạng, không ghép kết quả trước, không mergePR6 và không FINAL-EVAL-READY.
