#!/usr/bin/env bash
# Lekscan: geen interne adressen, eigen hostnamen of privé-accountnamen in de repo.
# Zelfde regels als de publicatiescan van de organisatie (publish-to-public.yml), nu deze repo
# de bron is: draait op elke PR (.github/workflows/lekscan.yml) en lokaal met
#   bash scripts/ci/lekscan.sh
# Uitzonderingen staan als extended regex, één per regel, in .release-allow; een treffer
# telt niet als de hele regel op een van die patronen past (grep -vEf).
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
  echo "Mogelijk lek (intern adres, eigen hostnaam of privé-account):" >&2
  printf '%s\n' "$treffers" | head -n 50 >&2
  echo "Gebruik example.com / 192.0.2.x, of voeg een bewuste uitzondering toe aan .release-allow." >&2
  exit 1
fi
echo "Lekscan: geen treffers."
