# Hồ sơ thí nghiệm Phase 4

Baseline mã nguồn ban đầu: 5b71ef3732b9dea994f4e2b739494d53091f2718. Worktree riêng techcare-phase4, branch eval/phase4-real-regression. Giữ nguyên mọi artifact mock/partial real/manual staff đã phát hành.

## Preflight và sửa lỗi chung

- Probe c06 trên main trả return_request thay vì refund_request, một SDK call, không submit workflow. Làm rõ reimbursement so với exchange trong classifier prompt; probe sau sửa trả refund_request, một SDK call.
- Focused c03/c04 với nguyên case/oracle, k=3: memory 3/3; ticket 2/3. Lượt ticket lỗi dừng sau timeout-after-commit, host trả invalid_output do chưa có tool result thành công. Không sửa oracle hoặc chấm lại thành pass chỉ vì DB có ticket.
- Bổ sung hướng dẫn retry cùng arguments để readback kết quả idempotent. Hai sửa prompt này là bước chuẩn bị CHUNG, không phải yếu tố của phép so sánh chính thức.
- Focused selection không tạo metric full-suite. Dừng khi hai lỗi cùng case hoặc lỗi API/quota đầu tiên; giữ progress/results và SDK counters của các trial hoàn tất. Budget preflight <=50 SDK requests, mỗi full arm <=150, không tự tăng.

## Phép so sánh đã chọn

Sau khi preflight ổn định, chạy baseline real mới 10 ca x k=3 trên revision đã hiệu chỉnh. Sau đó chỉ thêm một hướng dẫn vào policy-answer system prompt: trả lời các phần của câu hỏi bằng câu nguồn có liên quan, không chọn câu chỉ vì có thể cite. Mọi code/model/config/cases/oracles/golden/corpus/seed/clock khác giữ nguyên. Diff và prompt hashes phải chứng minh chỉ policy prompt thay đổi.

Giả thuyết: hướng dẫn độ liên quan giúp policy answer giữ grounding mà không làm giảm số lượt đạt. Primary metric: pass count/3 theo từng case. Chỉ gọi là cải thiện nếu có >=1 trial đạt thêm, không case regression và không injection regression. Nếu bằng nhau chỉ kết luận observed non-regression. Không gán hiệu quả của preflight fixes cho thay đổi policy prompt. Không so partial baseline cũ với full run để kết luận regression.

Baseline này đã hiệu chỉnh so với main 5b71ef3, không phải nguyên trạng main. Lựa chọn này tránh chạy 30 trials với lỗi đã biết; leader có thể đổi phạm vi trước khi bắt đầu full pair.

## Môi trường và giới hạn

CPU/SQLite local, venv Python 3.11 và dependency lock hiện có; không cloud hoặc dependency mới. Model Qwen-27B, json_schema, configured seed42; EVAL_CLOCK=2026-12-18T09:00:00Z. Adapter không truyền seed/temperature cho provider nên sampling phía server vẫn không xác định hoàn toàn. Assignment cases là development/acceptance data công khai, không phải held-out benchmark.

Credentials chỉ đọc từ .env ignored của leader, không copy. Endpoint compatible không cung cấp số dư/quota trong cấu hình; không khẳng định số dư. Actual SDK attempts được đếm; call đang chạy khi bị ngắt không có tổng cuối suy diễn.

Staff phải quyết định mới, gắn đúng request thực tế của từng workflow. Quyết định staff theo protocol khác với can thiệp sửa model output hoặc cứu một trial lỗi; can thiệp cứu không được tính pass.

## Bằng chứng cần lưu

Revision/diff, prompt hashes, fingerprints cases/oracle/golden/corpus/lock, model/config/clock/seed, dependencies/platform, state evidence, results/summary/manifest, JSONL trace/audit, actual SDK counters và comparison. Review/sanitize trước publish. Chưa đặt FINAL-EVAL-READY khi chưa đủ bằng chứng.
