#!/usr/bin/env bash
# Reproduce the full 旁证票 scenario through the application CLI:
#   load 512 calibrations -> one reconciliation/selection scan ->
#   one cross-well retrieval -> issue the ticket (with idempotency key) ->
#   read ticket while valid -> late void of the ticketed North image ->
#   ticket read now rejects live re-validation -> ticket/history still show
#   signed facts -> query shows South still usable ->
#   original ticket retried (same key + plain replay) -> ledger + verify.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DB="$ROOT/data/service.sqlite3"
OUT="$ROOT/out"
mkdir -p "$OUT"
cd "$ROOT"

PY="${PYTHON:-python3}"
CLI=("$PY" -m app --database "$DB")

# 0. Fresh scenario store (single transaction through the domain layer).
"$PY" tools/setup_scenario.py --db "$DB" --reset | tee "$OUT/00-setup.json"

# 1. One streaming scan: half-point reconciliation + deterministic pick.
"$PY" tools/reconcile_selection.py --db "$DB" --out "$OUT/01-reconciliation.json" \
  | tee "$OUT/01-reconciliation.stdout.json"

# 2. The single cross-well retrieval of this 2 m segment (official command).
"${CLI[@]}" call compare-rock-windows --role viewer \
  --body '{"record_id":"J-REF-2M"}' | tee "$OUT/02-compare-before.json"

# 3. Issue the one-image ticket for the selected North photo.
ISSUE_BODY='{"record_id":"E-REF-2M-01","brief":"J-REF-2M","cited_run":"L-NORTH-TOP","reviewer":"编录员","max_residual":2}'
"${CLI[@]}" call file-rock-reference --role operator \
  --request-key "RK-E-REF-2M-01-ISSUE" \
  --body "$ISSUE_BODY" | tee "$OUT/03-ticket-issued.json"

# 4. Ticket print while the cited calibration is still valid.
"${CLI[@]}" call print-rock-reference --role viewer \
  --body '{"record_id":"E-REF-2M-01"}' | tee "$OUT/04-print-before-void.json"

# 5. Late-arriving calibration void record, targeting the ticketed image.
"${CLI[@]}" call void-survey --role admin \
  --body '{"record_id":"L-NORTH-TOP","expected":1}' | tee "$OUT/05-void-north.json"

# 6. By-ticket live read now rejects re-validation (expected exit 2 / 409).
set +e
"${CLI[@]}" call print-rock-reference --role viewer \
  --body '{"record_id":"E-REF-2M-01"}' \
  >"$OUT/06-print-after-void.json" 2>"$OUT/06-print-after-void.err"
RC=$?
set -e
echo "$RC" > "$OUT/06-print-after-void.rc"
echo "print-after-void exit code: $RC (2 = structured BusinessError expected)"
cat "$OUT/06-print-after-void.err"

# 7. Ticket list / history still expose the signed ticket and its revision.
"${CLI[@]}" call list-reference --role operator \
  --body '{"brief":"J-REF-2M","limit":10}' | tee "$OUT/07-list-reference.json"
"${CLI[@]}" call history-reference --role operator \
  --body '{"record_id":"E-REF-2M-01"}' | tee "$OUT/08-history-reference.json"
"${CLI[@]}" call history-survey --role operator \
  --body '{"record_id":"L-NORTH-TOP"}' | tee "$OUT/09-history-survey-north.json"

# 8. Re-check the segment: only the South photo remains a live match.
"${CLI[@]}" call compare-rock-windows --role viewer \
  --body '{"record_id":"J-REF-2M"}' | tee "$OUT/10-compare-after-void.json"

# 9. Lost receipt: retry the ORIGINAL ticket with the SAME idempotency key.
"${CLI[@]}" call file-rock-reference --role operator \
  --request-key "RK-E-REF-2M-01-ISSUE" \
  --body "$ISSUE_BODY" | tee "$OUT/11-retry-same-key.json"

# 10. Plain identical replay (record-level idempotency, no key this time).
"${CLI[@]}" call file-rock-reference --role operator \
  --body "$ISSUE_BODY" | tee "$OUT/12-retry-no-key.json"

# 11. Reconstruct the by-ticket ledger (signed facts + void + survivor).
"$PY" tools/ticket_ledger.py --db "$DB" --ticket "E-REF-2M-01" \
  --out "$OUT/13-ticket-ledger.json" | tee "$OUT/13-ticket-ledger.stdout.json"

# 12. Machine acceptance checks.
"$PY" tools/verify_state.py --db "$DB" | tee "$OUT/14-verify.txt"

echo "Workflow complete. Artifacts in $OUT, database at $DB"
