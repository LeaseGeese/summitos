#!/bin/bash
# Release the beta that has been tried to everyone: exactly the same files, signed again for the main channel
# (a signature names its channel, so a beta signature is never accepted by computers on the main channel).
#
#   tools/promote.sh            run in a clean checkout whose HEAD is the published beta
set -euo pipefail
cd "$(dirname "$0")/.."
BASE="${SUMMIT_BASE_BRANCH:-summit-2}"; BETA="$BASE-beta"
[ -z "$(git status --porcelain)" ] || { echo "promote: there are unpublished changes here; publish or put them aside first" >&2; exit 1; }
TOKEN_FILE="${SUMMIT_TOKEN_FILE:-$HOME/.summit-gh-token}"
git_auth() {
  if [ -f "$TOKEN_FILE" ]; then
    git -c http.https://github.com/.extraheader="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$(cat "$TOKEN_FILE")" | base64 -w0)" "$@"
  else git "$@"; fi
}
git_auth fetch -q origin "$BETA"
[ "$(git rev-parse HEAD)" = "$(git rev-parse FETCH_HEAD)" ] || {
  echo "promote: this checkout is not what the beta channel has; check out $BETA first" >&2; exit 1; }
grep -qx "branch $BETA" SIGNED || { echo "promote: the newest commit is not a beta release" >&2; exit 1; }
V=$(python3 -c 'import json;print(json.load(open("update.json"))["version"])')
SUMMIT_BRANCH="$BASE" python3 tools/sign.py "${SUMMIT_SIGN_KEY:-$HOME/.summit-sign-key.pem}"
git add SIGNED SIGNED.sig
TRAILER="${SUMMIT_COMMIT_TRAILER_FILE:-$HOME/.summit-commit-trailer}"
if [ -f "$TRAILER" ]; then git commit -q -m "Summit OS $V: released to everyone" -m "$(cat "$TRAILER")"
else git commit -q -m "Summit OS $V: released to everyone"; fi
git_auth push -q origin "HEAD:refs/heads/$BASE"
echo "Released Summit OS $V to everyone"
