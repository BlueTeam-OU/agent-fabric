#!/usr/bin/env bash
# NOT part of the suite: gate 3's live read-back (plan §4) of the ops control_link.RELAY_ONLY_OPS names, against python-dev-02 and
# python-dev-03 only (but see interweave-mode below), run as the OPERATOR (the signing key is the operator's). The relay is not stopped or touched: control_carrier is
# set to "interweave" for each command by FABRIC_CONTROL_CARRIER, the config file untouched, so every op takes the carrier-alone path.
#
#   tests/live_gate3.sh reads     the carrier read on both (the normal path, then forced through hostexec), interweave-mode set to
#                                 the mode each already holds (carrier-only). Not a no-op on the account: it is a signed write that
#                                 rewrites transport-mode.json's set_by and set_at even when the mode is unchanged. And a move to
#                                 carrier-only first reads the WHOLE fleet's modes (fabric-ctl, ctl._carrier_only_blockers), by the
#                                 carrier and by hostexec for an account that did not answer; one account that reports relay-record or
#                                 stays silent makes the step exit 2. The write is sent only to an account whose read just before it shows carrier-only; else the step is skipped and the run is red.
#   tests/live_gate3.sh actions   python-dev-03 ONLY: interweave-install (units up), interweave-stop, interweave-start, each followed
#                                 by a forced hostexec read. Run it only after the broadcast and after python-dev-03's session is told.
#
# Each op prints its command, time, exit and whole answer, and is filed as ${OUT_DIR:-.}/gate3-<part>-<time>.txt.
set -uo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
part="${1:-}"
case "$part" in reads | actions) ;; *) echo "usage: $0 reads|actions" >&2; exit 2 ;; esac
out="${OUT_DIR:-.}/gate3-$part-$(date -u +%Y%m%dT%H%M%SZ).txt"
export FABRIC_CONTROL_CARRIER=interweave
ctl="$ROOT/bin/fabric-ctl"
# The fleet's pinned Python and checkout, as bin/fabric-ctl runs them, so the forced read builds the request fabric-ctl would.
export AGENT_FABRIC_ROOT="${AGENT_FABRIC_ROOT:-$ROOT}"
py="${AGENT_FABRIC_PYTHON:-/usr/local/bin/fabric-python}"
[[ -x "$py" ]] || { echo "live_gate3: no pinned Python at $py" >&2; exit 127; }
forced=("$py" -I "$ROOT/tests/live_gate3_hostexec_read.py")

step() {   # step <label> <cmd...>: the command, its time, whole answer and exit
  echo "=== $1"; shift
  echo "--- command: $*"; echo "--- time: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  # Captured, not streamed: the answer ends in a newline of ours, so the exit line is never glued to its last line, and the caller can read it.
  last="$("$@" 2>&1)"; local rc=$?
  printf '%s\n' "$last"
  echo "--- exit: $rc"; echo
}

{
  echo "# gate 3 read-back, part $part, $(date -u +%Y-%m-%dT%H:%M:%SZ), as $(id -un) on $(hostname -s), main $(git -C "$ROOT" rev-parse --short HEAD)"
  echo "# FABRIC_CONTROL_CARRIER=$FABRIC_CONTROL_CARRIER (per command; the config file untouched)"
  if [[ $part == reads ]]; then
    for l in python-dev-02 python-dev-03; do
      step "carrier read, normal path, $l" "$ctl" "$l" interweave --json
      step "carrier read, forced through hostexec, $l" "${forced[@]}" "$l"
    done
    for l in python-dev-02 python-dev-03; do
      step "interweave-mode: its own mode, read first, $l" "$ctl" "$l" interweave --json
      # The write only for an account that already holds carrier-only: this is the read-back of "the mode it has", never a move.
      if grep -q '"mode": *"carrier-only"' <<<"$last"; then
        step "interweave-mode --mode carrier-only (rewrites set_by/set_at), $l" "$ctl" "$l" interweave-mode --mode carrier-only --json
      else
        echo "=== interweave-mode skipped for $l: the read above does not show mode carrier-only"; echo "--- exit: 1"; echo
      fi
    done
  else
    l=python-dev-03
    step "interweave-install, units up, $l" "$ctl" "$l" interweave-install --json
    step "forced read after install, $l" "${forced[@]}" "$l"
    step "interweave-stop, $l" "$ctl" "$l" interweave-stop --json
    step "forced read after stop, $l" "${forced[@]}" "$l"
    step "interweave-start, $l" "$ctl" "$l" interweave-start --json
    step "forced read after start, $l" "${forced[@]}" "$l"
  fi
} 2>&1 | tee "$out"
# `step` runs in the pipeline's subshell, so its failure is told by the record itself: a run is red when any step exited non-zero.
# PIPESTATUS[0] is the brace group's status (the last echo's); tee's own is [1].
ps=("${PIPESTATUS[@]}")
[[ -s "$out" ]] || { echo "live_gate3: $out was not written" >&2; exit 3; }
echo "filed: $out" >&2
grep -q '^--- exit: [1-9]' "$out" && { echo "live_gate3: at least one step exited non-zero" >&2; exit 1; }
exit "${ps[1]}"
