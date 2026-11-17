#!/bin/bash
# One run of the new validation set (PLAN.md Phases 3-4) at a set UTC time: snapshot, plan, record (Kiwis +
# OpenWebRX confirmers + PSK Reporter spots), jt9 decode, score with the new rules, manifest. Planning starts at
# the given time (or now); recording starts a few minutes later, after the probes.
#   BANDS=20m,40m REGION=EU nohup caffeinate -dims tools/scheduled_run2.sh r05 "2026-11-17 18:00:00" \
#       > runs/r05.log 2>&1 &
#   tools/scheduled_run2.sh r05 now
# Env passed to `val.py plan`: BANDS, N_BANDS, PER_BAND_RX, KIWI_PROBES, REGION, RELAX_REGION, OWRX.
# MINUTES must stay 30 for a real run. macOS only (BSD date).
set -euo pipefail
cd "$(dirname "$0")/.."
RUN=runs/$1
if [ "$2" = now ]; then AT=$(date -u +%s); else AT=$(date -u -j -f "%Y-%m-%d %H:%M:%S" "$2" +%s); fi
export PATH="$HOME/wsjtx-prefix/build:/usr/local/bin:$PATH" OUTDIR=$RUN PYTHONUNBUFFERED=1
command -v jt9 > /dev/null || { echo "jt9 not on PATH"; exit 1; }
[ -e "$RUN" ] && { echo "$RUN exists; refusing to overwrite"; exit 1; }
echo "$(date -u +%FT%TZ) waiting for $2 UTC (BANDS=${BANDS:-all} N_BANDS=${N_BANDS:-2} REGION=${REGION:-all}); python $(python3 -V)"
while [ "$(date -u +%s)" -lt "$AT" ]; do sleep 30; done
mkdir -p "$RUN"
python3 tools/val.py snapshot > "$RUN/snapshot.log" 2>&1
python3 tools/val.py plan > "$RUN/plan.log" 2>&1
N=$(python3 -c "import json; print(len(json.load(open('$RUN/selection.json'))['chosen']))")
if [ "$N" -lt 3 ]; then echo "$(date -u +%FT%TZ) plan chose $N Kiwis; no run"; tail -20 "$RUN/plan.log"; exit 1; fi
echo "$(date -u +%FT%TZ) planned $N Kiwis:"; grep ' chosen \| band \| confirmers on ' "$RUN/plan.log" || true
python3 tools/val.py record > "$RUN/record.log" 2>&1
python3 tools/val.py decode > "$RUN/decode.log" 2>&1
# new rules (50 km slot, xconf with the run's Kiwis and OpenWebRX confirmers) into each folder's verified_jt9.tsv
python3 tools/verify.py --recordings "$RUN/recordings" --spots "$RUN/pskr_spots.jsonl" --list > "$RUN/verify_jt9.log" 2>&1
# manifest: as runs 1-4, plus the confirmers' decode streams and the receiver snapshot
( cd "$RUN" && { find recordings confirmers -type f ! -name 'decodes_*' ! -name 'verified_*' ! -name '.DS_Store' \
                      ! -name 'markers_*' ! -name '*.flac' 2>/dev/null
                 printf '%s\n' pskr_spots.jsonl selection.json session.json receivers.json; } \
    | LC_ALL=C sort | while read -r f; do shasum -a 256 "$f"; done > MANIFEST.sha256 )
echo "$(date -u +%FT%TZ) done"; grep -E 'shared with|of checkable|^TOTAL' "$RUN/verify_jt9.log" | tail -3
