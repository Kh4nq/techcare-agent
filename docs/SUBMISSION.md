# Tái lập và nộp bài

1. Leader điền tên/MSSV bốn thành viên và link video <=3 phút theo kênh lớp; không tự suy diễn từ Git username.
2. Repo private cần cấp quyền đọc cho người chấm hoặc đổi visibility theo yêu cầu lớp sau khi leader duyệt. Link repo: https://github.com/Kh4nq/techcare-agent.
3. Chọn branch/revision Phase4 được ghi trong README/manifest; main sau PR5 chưa có các fixes/evidence này cho tới khi leader merge. Chạy setup/offline commands trong README từ clean clone với Python 3.11 và lock. Không cần references, runtime SQLite hay .env của leader.
4. Cases chính thức: eval/cases.json (10 ca, ba injection). Golden: eval/golden.json (8 câu). Dữ liệu giả lập trong data/. Không thay dataset/oracle khi so sánh.
5. README phải liên kết đúng summary/results/manifest, Recall@3 và comparison trong runs/. Tách mock, partial real, focused smoke và official real; không cộng manual rescue vào trial pass.
6. Đọc docs/PHASE4-EVALUATION.md để biết revision chuẩn bị, yếu tố thay đổi duy nhất, budget, seed/clock và giới hạn sampling. Hai full arms phải cùng model/config/context; comparator từ chối incomplete/mismatch.
7. Trace/audit JSONL và evidence mỗi trial được giữ cạnh run. Runtime DB, .env, venv, references và logs chưa review không được nộp.
8. Video theo docs/DEMO.md: tra đơn, policy có citation, refund có staff approval, injection bị chặn. Không quay khóa/API dashboard hoặc dữ liệu thật.
9. F09/F10 deferred; không ghi điểm nâng cao khi chưa có triển khai/evidence.

Trạng thái Phase4 và các blocker còn lại xem STATUS.md. FINAL-EVAL-READY chỉ nói evidence eval đủ, không thay việc leader hoàn tất thông tin/video và gửi bài.

Blocker hiện tại: official real Phase4.2 dừng c06 sau17/30 trials (15 đạt,2 lỗi),56 SDK calls; model bỏ order_id dù input cóTC1001. Chưa có latest real injection evidence, không workflow hoặc staff decision trong run mới. Cần sửa/kiểm semantic extraction rồi xin quyền focused/full rerun. PR6 vẫn mở, chưa merge và chưa FINAL-EVAL-READY. Focused intent n=1 vẫn không phải full-system regression comparison.
