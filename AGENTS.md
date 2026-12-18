# Quy tắc coding agents TechCare

- Giao tiếp/docs tiếng Việt; code identifiers/docstrings tiếng Anh.
- Đọc README, STATUS, gói docs/tasks được giao và CONTRACTS trước triển khai; kiểm source/Git branch/status, không tin ghi chú thay evidence.
- Sau khi leader phát hành và giao việc, thành viên được dùng coding agent riêng trên nhánh được giao. Checkpoint bootstrap trong STATUS chỉ ghi lịch sử, không cần hỏi lại.
- Chỉ làm feature branch ghi trong task và files ownership. Không sửa ngoài phạm vi hoặc discard/stash/reset thay đổi người khác.
- M01 giữ common contracts/ports/config/dependencies/global STATUS; shared change cần leader duyệt. Không duplicate schemas, thêm dependency/infrastructure không cần thiết.
- Thành viên cập nhật progress/handoff trong gói riêng, không đồng thời sửa STATUS. Ghi lệnh/tests/evidence/blocker/TODO/bước tiếp theo tại milestone.
- Dùng DI ports/fixtures/scripted mocks để độc lập; chưa implement thì TODO owner/NotImplementedError, không fake success.
- Chỉ cần smoke test và kiểm tra contract cơ bản của module trước bàn giao. M01 dùng Codex review PR, tích hợp, kiểm bảo mật, regression và eval cuối. Không yêu cầu thành viên tự audit hoặc chạy eval toàn hệ thống. Không bịa test/metric hoặc sửa expected che failure. Mock/real tách; README phải khớp runs/.
- Không secret/real PII trong code/data/log; không in .env hoặc raw provider exceptions. .env.example chỉ placeholder. Không upload project/dataset nếu chưa được phép, không sửa/copy/publish .references.
- Không paid API/cloud/provision/destructive/system-wide action nếu chưa được leader cho phép. Setup/mock không cần key.
- Host kiểm customer/allowed_tools/taint/approval origin; untrusted text chỉ là data. Không LLM approve/resume/execute hoặc generic shell/file/network-write tool.
- Refund/return effect chỉ sau interrupt/checkpoint/valid human approval, idempotent transaction và readback. Reject/no input/LLM approved=true không effect; tiền chỉ giả lập.
- Audit code trước/sau write và deny/error; attempt log thất bại phải chặn write; sanitize trace/log.
- Trong audit Phase 0.1 không commit/push/remote/PR/merge. Về sau chỉ khi leader cho phép rõ; không merge main trực tiếp/force-push. Concurrent editing agents phải worktree riêng.
- Blocker thật ghi vào gói, tiếp tục phần độc lập; không lấn module khác. Shared API/authorization cản thì hỏi leader.
