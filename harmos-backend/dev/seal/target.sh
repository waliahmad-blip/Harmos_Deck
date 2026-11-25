#!/usr/bin/env bash
# target.sh: print the EFFECTIVE database target and refuse ambiguity.
# .env is a default; the running process's environment is the truth.
set -euo pipefail
source "$(dirname "$0")/_common.sh"

pid=$(ss -lptn 'sport = :8002' 2>/dev/null | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2 || true)
proc_use=""; proc_db=""
if [[ -n "${pid:-}" ]]; then
  envd=$(tr '\0' '\n' < "/proc/$pid/environ")
  proc_use=$(printf '%s\n' "$envd" | sed -n 's/^USE_SQLITE=//p' | tail -1)
  proc_db=$(printf '%s\n' "$envd" | sed -n 's/^DATABASE_URL=//p' | tail -1)
fi
file_use=$(sed -n 's/^USE_SQLITE=//p' .env 2>/dev/null | tail -1)

echo "env file : USE_SQLITE=${file_use:-<unset>}"
if [[ -n "${pid:-}" ]]; then
  echo "process  : USE_SQLITE=${proc_use:-<unset>} DB=${proc_db%%\?*}"
else
  echo "process  : not listening on :8002"
fi

if [[ -n "${proc_use:-}" && -n "${file_use:-}" && "$proc_use" != "$file_use" ]]; then
  echo "TARGET MISMATCH: .env says USE_SQLITE=$file_use, the running process says $proc_use" >&2
  [[ "${1:-}" == "--strict" ]] && exit 1
fi
if [[ "${proc_use:-$file_use}" == "false" ]]; then
  echo "effective: postgres"
else
  echo "effective: sqlite"
fi
