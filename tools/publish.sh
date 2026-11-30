#!/bin/bash
# Publish a Summit OS update: bumps the version, records the notes, signs, commits and pushes.
# It goes to the BETA channel (branch summit-2-beta): computers with Beta updates switched on, such as the
# maintainer's own iMac, get it first. Once it has been tried there, tools/promote.sh releases exactly those
# files to everyone (branch summit-2).
#
#   tools/publish.sh "What changed" ["Another change" ...]          -> 2.1.0 becomes 2.1.1
#   tools/publish.sh --minor "Big new feature"                       -> 2.1.x becomes 2.2.0
#   tools/publish.sh --reboot "Kernel change"                        -> asks users to restart
#   tools/publish.sh --everyone "Urgent fix"                         -> beta and everyone at once (use sparingly)
set -euo pipefail
cd "$(dirname "$0")/.."
MINOR=0; RESTART=session; EVERYONE=0
BASE="${SUMMIT_BASE_BRANCH:-summit-2}"; CHANNEL="$BASE-beta"
while [[ "${1:-}" == --* ]]; do case "$1" in --minor) MINOR=1;; --reboot) RESTART=reboot;; --everyone) EVERYONE=1;;
  *) echo "publish: unknown option $1" >&2; exit 64;; esac; shift; done
[ $# -ge 1 ] || { echo "usage: tools/publish.sh [--minor] [--reboot] [--everyone] \"note\" [\"note\" ...]"; exit 64; }
python3 - "$MINOR" "$RESTART" "$@" <<'PY'
import json, sys
minor, restart, notes = sys.argv[1] == "1", sys.argv[2], sys.argv[3:]
u = json.load(open("update.json"))
maj, mi, pa = (int(x) for x in u["version"].split("."))
mi, pa = (mi + 1, 0) if minor else (mi, pa + 1)
u.update(version=f"{maj}.{mi}.{pa}", build=maj * 10000 + mi * 100 + pa, notes=notes, restart=restart)
json.dump(u, open("update.json", "w"), indent=2, ensure_ascii=False); open("update.json", "a").write("\n")
print(f"Summit OS {u['version']} (build {u['build']})")
PY
bash -n hooks/post-install.sh && bash -n hooks/user.sh
for f in $(find overlay -name "*.py" -o -path "*/bin/summit-*" -o -path "*/sbin/summit-*" -o -path "*/lib/summitos/*" | grep -v "\.sh$"); do
  head -1 "$f" | grep -q python && python3 -m py_compile "$f" && rm -rf "$(dirname "$f")/__pycache__"
  head -1 "$f" | grep -qE "/(ba)?sh" && bash -n "$f"
done
V=$(python3 -c 'import json;print(json.load(open("update.json"))["version"])')
# sign the update: computers refuse anything whose files do not match this signed list (see tools/sign.py)
find . -name __pycache__ -not -path "./.git/*" -exec rm -rf {} + 2>/dev/null || true
SUMMIT_BRANCH="$CHANNEL" python3 tools/sign.py "${SUMMIT_SIGN_KEY:-$HOME/.summit-sign-key.pem}"     # signed for this channel only
git add -A
TRAILER="${SUMMIT_COMMIT_TRAILER_FILE:-$HOME/.summit-commit-trailer}"       # optional extra lines for the commit message
if [ -f "$TRAILER" ]; then git commit -q -m "Summit OS $V: $1" -m "$(cat "$TRAILER")"; else git commit -q -m "Summit OS $V: $1"; fi
# push with the token kept outside the repository (never written to git config)
TOKEN_FILE="${SUMMIT_TOKEN_FILE:-$HOME/.summit-gh-token}"
if [ -f "$TOKEN_FILE" ]; then
  B64=$(printf 'x-access-token:%s' "$(cat "$TOKEN_FILE")" | base64 -w0)
  git -c http.https://github.com/.extraheader="AUTHORIZATION: basic $B64" push -q origin "HEAD:refs/heads/$CHANNEL"
else
  git push -q origin "HEAD:refs/heads/$CHANNEL"
fi
echo "Published Summit OS $V to the beta channel"
# beta always has everything the main channel has, so even an urgent fix goes through it (and straight on)
if [ "$EVERYONE" = 1 ]; then exec tools/promote.sh; fi
echo "Once it works, release it to everyone: tools/promote.sh"
