#!/usr/bin/env bash
# Leak scan: no internal IP addresses, private host names or private account names in the repo.
# Same rules as the organisation's former publish scan (publish-to-public.yml), now that this
# repo is the source: runs on every PR (.github/workflows/lekscan.yml) and locally with
#   bash scripts/ci/lekscan.sh
# Exceptions are extended regexes, one per line, in .release-allow; a hit does not count when
# its line matches one of them (grep -vEf).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

patroon='(^|[^0-9.])(192\.168\.[0-9]{1,3}\.[0-9]{1,3}|10\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}|172\.(1[6-9]|2[0-9]|3[01])\.[0-9]{1,3}\.[0-9]{1,3})([^0-9]|$)|jbogaert\.be|pikaosz4|jonasz1996'

treffers=$(git ls-files -z \
  | grep -zvE '\.(png|jpe?g|webp|gif|ico|woff2?|zip)$|^\.release-allow$|^scripts/ci/lekscan\.sh$' \
  | xargs -0 grep -IinE "$patroon" -- 2>/dev/null || true)

if [ -n "$treffers" ] && [ -s .release-allow ]; then
  treffers=$(printf '%s\n' "$treffers" | grep -vEf .release-allow || true)
fi

if [ -n "$treffers" ]; then
  echo "Possible leak (internal address, private host name or private account):" >&2
  printf '%s\n' "$treffers" | head -n 50 >&2
  echo "Use example.com / 192.0.2.x, or add a deliberate exception to .release-allow." >&2
  exit 1
fi
echo "Leak scan: no hits."
