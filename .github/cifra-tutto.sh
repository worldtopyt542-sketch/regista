#!/usr/bin/env bash
# Una volta sola: cifra tutto lo stato sul ramo `stato` e ne cancella la storia (i vecchi commit in chiaro).
# Crea un commit nuovo senza genitori con gli stessi file, ma i file di stato diventano <file>.enc.
# Usa --force-with-lease: se nel frattempo un altro workflow ha salvato, si ferma e va rilanciato.
set -eu
source "$(dirname "$0")/cifra-stato.sh"
cifrato || { echo "::error::manca il secret STATO_CHIAVE"; exit 1; }
STATO_FILE="archivio.json clipper.json pubblica.json pronte linee_guida.json statistiche.json"
git config user.name "regista-bot"
git config user.email "regista-bot@users.noreply.github.com"
git fetch -q origin stato
vecchio=$(git rev-parse FETCH_HEAD)
dir=$(mktemp -d)
git worktree add -q --detach "$dir" "$vecchio"
cd "$dir"
n=0
for f in $(git ls-files -- $STATO_FILE); do
  case "$f" in *.enc) continue ;; esac
  cifra "$f" "$f.enc" && git rm -q "$f" && git add "$f.enc"
  n=$((n + 1))
done
echo "Cifrati $n file"
# controllo: ogni file cifrato si decifra
for e in $(git ls-files -- '*.enc'); do decifra "$e" /dev/null; done
git checkout -q --orphan stato-nuovo
git commit -q -m "Stato cifrato (storia in chiaro cancellata)"
git push --force-with-lease="stato:$vecchio" origin HEAD:refs/heads/stato
echo "Ramo stato cifrato: $(git ls-files | grep -c '\.enc$') file .enc, nessun file di stato in chiaro"
cd - >/dev/null
git worktree remove --force "$dir"
