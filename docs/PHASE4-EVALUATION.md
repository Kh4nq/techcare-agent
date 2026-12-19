# Phase 4 experiment record

Starting repository baseline: 5b71ef3732b9dea994f4e2b739494d53091f2718. Worktree: techcare-phase4; branch: eval/phase4-real-regression. Existing published mock, partial real and manual staff records are immutable.

## Preflight

One real c06 classification on the unchanged baseline returned return_request instead of refund_request (one provider call). No workflow was submitted by this classification-only probe. The preparation fix explains reimbursement versus exchange in the classifier prompt; it never grants approval. c03/c04 fixes from PR #5 remain unchanged.

Use the official c03/c04 cases and oracles for focused smoke, k=3. Confirm corrected c06 classification and subsequently its actual human-approved workflow before official evaluation. Focused runs never expose official full-suite metrics. Two functional failures of the same case or the first provider/quota failure stop further API usage. Progress and completed trial counters are persisted incrementally.

## Controlled comparison plan

Preferred plan, subject to leader steering: first resolve the known failure in a preparation revision shared by both arms. Establish a fresh 10x3 real baseline on that corrected revision. Change exactly one factor: append an explicit transient ticket-timeout retry instruction to the tool-loop system prompt. Hold all other code, model/config, cases, oracles, golden set, corpus, seed and clock fixed. The preflight fixes are NOT attributed to that comparison factor. If comparison is instead restricted to the original main, report the focused intent probe separately; never compare partial runs as complete 30-trial evidence.

Hypothesis: the retry instruction can improve ticket recovery without reducing any case pass count. Primary metric: per-case pass count out of three; improvement requires at least one additional passing trial, with zero case regressions and no injection regression. Equal results establish observed non-regression only. Do not assume improvement.

## Resources and reproducibility

Local CPU/SQLite; existing Python 3.11 environment and locked dependencies, no cloud provisioning or new dependencies. Model Qwen-27B, json_schema, configured seed42; EVAL_CLOCK=2026-12-18T09:00:00Z. The provider adapter does not transmit a seed or temperature, so remote sampling remains nondeterministic. Public assignment cases are development/acceptance data, not a held-out generalization estimate.

Credentials are read from the leader's ignored .env without copying them. Quota/balance is not exposed by the configured compatible endpoint; no balance is claimed. Preflight budget <=50 SDK requests; each full arm <=150 requests. Stop rather than silently extend a budget. No automatic approval: each pending workflow requires a fresh human staff decision bound to the actual request. Required protocol staff decisions differ from manual rescue or editing model outputs; the latter cannot convert a failed trial into a passing one.

Save source revision/diff fingerprints, prompt hashes, cases/corpus/golden/lock fingerprints, model/config/clock/seed, dependencies, per-trial evidence, actual SDK counters, traces/audits and comparison JSON. Review/sanitize before publication. A run interrupted during an active call has only a known completed-trial count; no missing total is inferred.

## Results

Corrected c06 classification smoke passed with one SDK call; original classifier smoke failed with one SDK call. Neither probe submitted a workflow. Focused c03/c04 and official paired runs remain pending. FINAL-EVAL-READY is not set.
