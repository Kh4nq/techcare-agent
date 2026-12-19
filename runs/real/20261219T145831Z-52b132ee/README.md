# Phase4.2 official real suite — stopped, incomplete

Fresh run on clean revision 6489394, unchanged official 10 cases x k=3, Qwen-27B/json_schema, configured seed42 and fixed EVAL_CLOCK. SDK cap150 and existing stop rules were preserved.

Completed17/30 trials: c01-c05 each3/3 passed; c06-1 and c06-2 failed. Exactly56 SDK calls. The two c06 classifier outputs chose refund_request but omitted order_id even though TC1001 appears in the original request. The host asked for the ID instead of constructing a workflow. No c06 workflow, staff decision or ledger effect occurred. Required human approval was neither bypassed nor fabricated.

Stopped at repeated_functional_failure_stop. c06-3, all c07 and all three injection cases were not run. feature_metrics=null; no official full-suite pass rate/pass^3 or injection pass metric is certified. Results from previous partial/focused runs are not added here.

The unchanged saved-artifact oracles were rerun for all17 verdicts and matched; see review.json for per-case attempted/passed/failed counts. No additional real API calls followed the stop. PR6 remains open, no merge and no FINAL-EVAL-READY.

Next work is semantic extraction validation for an order ID explicitly present in the original customer request, followed by separately authorized focused validation and a fresh official suite. Preserve typed customer scope, bounded retries and actual staff approval.
