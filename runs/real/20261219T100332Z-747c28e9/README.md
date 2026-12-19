# Partial real validation

This run was stopped after repeated functional failures, before completing the official 10 cases x k=3 protocol. Nine of the first fifteen trials passed; c03 and c04 each failed all three repetitions. c06-1 requested the wrong intent (return instead of refund) and has no completed oracle verdict. No final feature metrics or final SDK call count are available. Observed model spans are diagnostic counts, not a reconstructed final SDK counter.

The human leader later approved the pending simulated return under STAFF001 via the staff CLI. One ledger transaction was read back. This separate manual continuation is recorded in progress.json and manual_staff.audit.jsonl; it does not convert c06 into a passing evaluation trial. Runtime databases stay ignored locally.

Offline fixes for memory recall and host-bound ticket content were added after this run. These historical results have not been replaced or relabelled. A fresh real run and a controlled before/after comparison remain pending.
