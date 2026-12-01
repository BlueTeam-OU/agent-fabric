#!/usr/bin/env bash
# NOT part of the suite: gate 3's live read-back (plan §4) of the ops control_link.RELAY_ONLY_OPS names, against python-dev-02 and
# python-dev-03 only, run as the OPERATOR (the signing key is the operator's). The relay is not stopped or touched: control_carrier is
# set to "interweave" for each command by FABRIC_CONTROL_CARRIER, the config file untouched, so every op takes the carrier-alone path.
#
#   tests/live_gate3.sh reads     the carrier read on both (the normal path, then forced through hostexec), interweave-mode set to
#                                 the mode each already holds (carrier-only: a no-op)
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
forced="python3 -I $ROOT/tests/live_gate3_hostexec_read.py"

step() {   # step <label> <cmd...>: the command, its time, whole answer and exit
  echo "=== $1"; shift
  echo "--- command: $*"; echo "--- time: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  "$@" 2>&1; echo "--- exit: $?"; echo
}

{
  echo "# gate 3 read-back, part $part, $(date -u +%Y-%m-%dT%H:%M:%SZ), as $(id -un) on $(hostname -s), main $(git -C "$ROOT" rev-parse --short HEAD)"
  echo "# FABRIC_CONTROL_CARRIER=$FABRIC_CONTROL_CARRIER (per command; the config file untouched)"
  if [[ $part == reads ]]; then
    for l in python-dev-02 python-dev-03; do
      step "carrier read, normal path, $l" "$ctl" "$l" interweave --json
      step "carrier read, forced through hostexec, $l" $forced "$l"
    done
    for l in python-dev-02 python-dev-03; do
      step "interweave-mode: its own mode, read first, $l" "$ctl" "$l" interweave --json
      step "interweave-mode --mode carrier-only (no-op), $l" "$ctl" "$l" interweave-mode --mode carrier-only --json
    done
  else
    l=python-dev-03
    step "interweave-install, units up, $l" "$ctl" "$l" interweave-install --json
    step "forced read after install, $l" $forced "$l"
    step "interweave-stop, $l" "$ctl" "$l" interweave-stop --json
    step "forced read after stop, $l" $forced "$l"
    step "interweave-start, $l" "$ctl" "$l" interweave-start --json
    step "forced read after start, $l" $forced "$l"
  fi
} 2>&1 | tee "$out"
echo "filed: $out" >&2
