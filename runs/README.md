# Bằng chứng chạy

Run mới được ignore tới khi leader review/sanitize và allowlist đúng thư mục. Không force-add toàn bộ logs, .env hoặc runtime databases.

- Phase4 mock: mock/20261219T110328Z-4190d833/,30/30 integration, không là model quality.
- Retrieval: m03-retrieval/20261219T110334Z/, Recall@3=1,0 golden8.
- Official real: real/20261219T110317Z-f25f75f3/, **incomplete**23 trials,21 đạt/2 lỗi tại inj01,61 SDK calls. Không có final feature metrics.
- Focused intent: phase4-comparison/intent-before-after/,n=1 trước/sau prompt fix, không là full regression.
- Focused workflow/memory/ticket: real/20261219T105447Z-54ffaf2b/,real/20261219T105743Z-c96f2b72/,real/20261219T105923Z-43721e53/.
- Các mock/partial real/manual staff Phase3 giữ nguyên; không trộn modes hoặc cộng manual rescue vào official pass.

Mỗi official run có results/summary/manifest, progress, trace/audit và evidence. progress.provider_calls_completed_trials chỉ gồm trial đã hoàn tất; manifest.provider_calls là tổng cuối khi runner kết thúc sạch. Không suy diễn tổng khi process bị ngắt. Xem docs/EVALUATION.md và README gốc cho commands/giới hạn.

Phase4.1: real/20261219T144427Z-3f95c4a1/ là một focused trial1/1,2 SDK calls; mock/20261219T144310Z-9167e859/ là focused mock1/1,0 SDK. Chẩn đoán và artifact review ở phase41-inj01/diagnosis/diagnosis.json. Không nối kết quả focused vào official run lịch sử.

Latest Phase4.2: real/20261219T145831Z-52b132ee/ incomplete17 trials (15 đạt/2 lỗi c06),56 SDK calls; mock/20261219T145746Z-f1f557d9/30/30,0 SDK; m03-retrieval/20261219T150007Z/ Recall@3=1,0. phase42-validation/final/validation.json lưu preflight/comparison/security review và per-case counts. Không ghép các lượt này với history.
