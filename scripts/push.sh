#!/bin/sh
# Push this repository as deliciousmonster, whatever gh account is active. The token goes into the
# environment of the push alone and is never printed.
set -eu
ACCOUNT=deliciousmonster
REPO_DIR=$(cd "$(dirname "$0")/.." && pwd)

GH_TOKEN=$(gh auth token --user "$ACCOUNT") || { echo "push.sh: gh has no login for $ACCOUNT" >&2; exit 2; }
export GH_TOKEN

who=$(gh api user --jq .login)
[ "$who" = "$ACCOUNT" ] || { echo "push.sh: token acts as $who, not $ACCOUNT" >&2; exit 2; }

url=$(git -C "$REPO_DIR" remote get-url origin)
[ "$url" = "https://github.com/$ACCOUNT/developercrew.git" ] || { echo "push.sh: unexpected origin $url" >&2; exit 2; }
[ "$(gh repo view "$ACCOUNT/developercrew" --json visibility --jq .visibility)" = PRIVATE ] || { echo "push.sh: repository is not private" >&2; exit 2; }

git -C "$REPO_DIR" push origin "$@"
