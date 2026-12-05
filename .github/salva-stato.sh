#!/usr/bin/env bash
# Salva i file di stato del bot sul ramo `stato` (main e' protetto: solo Pull Request).
# Ogni workflow scrive solo i SUOI file; pronte/ riceve solo file nuovi (mai cancellati da qui, tranne i gruppi
# piu' vecchi di 21 giorni), cosi' due workflow che salvano insieme non si cancellano il lavoro a vicenda.
# Con il secret STATO_CHIAVE ogni file va sul ramo cifrato (<file>.enc) e la sua copia in chiaro sparisce.
# Riprova 4 volte; se non ce la fa, il workflow diventa rosso (prima era "push || true" e lo stato si perdeva).
# Uso: .github/salva-stato.sh "messaggio" file1 [file2 ...]
set -u
source "$(dirname "$0")/cifra-stato.sh"
msg="$1"; shift
git config user.name "regista-bot"
git config user.email "regista-bot@users.noreply.github.com"
cifrato || echo "::warning::secret STATO_CHIAVE mancante: lo stato va sul ramo in chiaro (repository pubblico)"
limite=$(date -u -d '21 days ago' +%y%m%d)

copia() {  # copia <file locale> <file nel worktree, senza .enc>
  if cifrato; then
    cifra_se_cambiato "$1" "$2.enc" && rm -f "$2"
  else
    cp "$1" "$2"
  fi
}

for i in 1 2 3 4; do
  dir=$(mktemp -d)
  if git fetch -q --depth=1 origin stato 2>/dev/null; then base=FETCH_HEAD; else base=HEAD; fi
  git worktree add -q --detach "$dir" "$base" || exit 1
  for f in "$@"; do
    if [ -d "$f" ]; then
      mkdir -p "$dir/$f"
      for g in "$f"/*; do
        [ -f "$g" ] || continue
        case "$g" in *.enc) continue ;; esac
        copia "$g" "$dir/$g"
      done
      for g in "$dir/$f"/*.json "$dir/$f"/*.json.enc; do
        [ -e "$g" ] || continue
        n=$(basename "$g"); [[ "${n:0:6}" =~ ^[0-9]{6}$ ]] && [[ "${n:0:6}" < "$limite" ]] && rm -f "$g"
      done
    elif [ -e "$f" ]; then
      copia "$f" "$dir/$f"
    fi
  done
  ( cd "$dir" && for f in "$@"; do git add -A -- "$f" 2>/dev/null; git add -A -- "$f.enc" 2>/dev/null; done; \
    git diff --cached --quiet && echo "Niente da salvare" || { git commit -q -m "$msg" && git push -q origin HEAD:refs/heads/stato; } )
  ok=$?
  git worktree remove --force "$dir"
  [ $ok -eq 0 ] && { echo "Stato salvato sul ramo stato"; exit 0; }
  sleep $((i * 7))
done
echo "::error::Salvataggio dello stato fallito 4 volte (ramo stato): $*"
exit 1
