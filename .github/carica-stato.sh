#!/usr/bin/env bash
# Porta nella cartella di lavoro i file di stato del bot dal ramo `stato`.
# Il ramo main e' protetto ("solo tramite Pull Request"): il bot non puo' scriverci, quindi lo stato vive a parte.
# Se il ramo `stato` non esiste ancora (primo giro), restano i file di main.
# Sul ramo i file sono cifrati (<file>.enc, secret STATO_CHIAVE, vedi cifra-stato.sh); quelli ancora in chiaro
# (prima della cifratura) si leggono lo stesso.
# Uso: .github/carica-stato.sh [file ...]   (senza argomenti: tutti i file di stato)
set -u
source "$(dirname "$0")/cifra-stato.sh"
STATO_FILE="${*:-archivio.json clipper.json pubblica.json pronte linee_guida.json statistiche.json caroselli ispirazioni.json numeri.json}"
if ! git fetch -q --depth=1 origin stato 2>/dev/null; then
  echo "Ramo stato non ancora creato: uso lo stato che c'e' su main"
  exit 0
fi
cifrati=$(git ls-tree -r --name-only FETCH_HEAD | grep '\.enc$' || true)
if [ -n "$cifrati" ] && ! cifrato; then
  echo "::error::Il ramo stato e' cifrato ma manca il secret STATO_CHIAVE: aggiungilo in Settings > Secrets > Actions"
  exit 1
fi
for f in $STATO_FILE; do
  chiari=$(git ls-tree -r --name-only FETCH_HEAD -- "$f" | grep -v '\.enc$' || true)  # mai i .enc nella cartella
  [ -n "$chiari" ] && git checkout FETCH_HEAD -- $chiari 2>/dev/null && echo "stato: $f dal ramo stato (in chiaro)"
  n=0
  for e in $(printf '%s\n' "$cifrati" | grep -E "^$f(\.enc$|/)" || true); do
    dest="${e%.enc}"
    mkdir -p "$(dirname "$dest")"
    git show "FETCH_HEAD:$e" > "$dest.tmp" && decifra "$dest.tmp" "$dest" || { echo "::error::non riesco a decifrare $e (STATO_CHIAVE sbagliata?)"; rm -f "$dest.tmp"; exit 1; }
    rm -f "$dest.tmp"
    n=$((n + 1))
  done
  [ $n -gt 0 ] && echo "stato: $f dal ramo stato ($n file cifrati)"
done
git reset -q
