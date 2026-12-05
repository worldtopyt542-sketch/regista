#!/usr/bin/env bash
# Cifratura dei file di stato sul ramo `stato` (il repository e' pubblico: id delle chat, nomi e feedback non devono
# leggersi). Ogni file e' cifrato a parte (<file>.enc, AES-256 con la chiave del secret STATO_CHIAVE), cosi' due
# workflow che salvano insieme toccano file diversi come prima. Senza STATO_CHIAVE tutto resta in chiaro (come prima).
# Uso: source .github/cifra-stato.sh
cifrato() { [ -n "${STATO_CHIAVE:-}" ]; }

cifra() {  # cifra <in chiaro> <file.enc>
  openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:STATO_CHIAVE -in "$1" -out "$2"
}

decifra() {  # decifra <file.enc> <in chiaro>
  openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:STATO_CHIAVE -in "$1" -out "$2"
}

uguale() {  # uguale <in chiaro> <file.enc>: 0 se il .enc contiene gia' lo stesso testo (niente commit inutili)
  [ -e "$2" ] && cmp -s "$1" <(decifra "$2" /dev/stdout 2>/dev/null)
}

cifra_se_cambiato() {  # cifra_se_cambiato <in chiaro> <file.enc>
  uguale "$1" "$2" || cifra "$1" "$2"
}
