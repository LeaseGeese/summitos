#!/bin/bash
# Checksums for a Summit OS USB image, signed with the same Ed25519 key as Summit updates, so anyone can
# check a download with the public key in this repository (see docs/INSTALL.md).
#
#   tools/sign-iso.sh SummitOS-2.1.1-amd64.iso [more.iso ...]
# writes SHA256SUMS and SHA256SUMS.sig next to the first image, then checks them.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
KEY="${SUMMIT_SIGN_KEY:-$HOME/.summit-sign-key.pem}"
PUB="$REPO/overlay/etc/summit/update-keys/summit-2026.pem"
[ $# -ge 1 ] || { echo "usage: tools/sign-iso.sh IMAGE.iso [IMAGE.iso ...]" >&2; exit 64; }
DIR="$(cd "$(dirname "$1")" && pwd)"
for f in "$@"; do [ "$(cd "$(dirname "$f")" && pwd)" = "$DIR" ] || { echo "sign-iso: keep the images in one folder" >&2; exit 1; }; done
cd "$DIR"
sha256sum "${@##*/}" > SHA256SUMS
openssl pkeyutl -sign -inkey "$KEY" -rawin -in SHA256SUMS -out SHA256SUMS.sig
openssl pkeyutl -verify -pubin -inkey "$PUB" -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig >/dev/null
sha256sum -c SHA256SUMS
echo "Signed: $DIR/SHA256SUMS and SHA256SUMS.sig"
