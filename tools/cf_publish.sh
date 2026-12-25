#!/usr/bin/env bash
# Publishes the site to Cloudflare. Run from the repo, after the normal commit and push to main.
#
# Cloudflare Pages deploys branch "pages". This script makes that branch's next commit from main's HEAD:
#   site/            everything on main except the car photos (they are served from the R2 store), the tools
#                    and GitHub's CNAME file, plus _headers (Cloudflare's header rules)
#   cf/build.mjs     run by Cloudflare before each deploy: copies photos the store does not have yet
#   cf/photos.txt    main's commit id, then one line per photo the site needs: "<file name> <bytes>"
# Nothing is checked out and main is not touched. Prints "pages: pushed <commit>" or "pages: nothing new".
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
main_sha=$(git rev-parse HEAD)
git config user.name >/dev/null 2>&1 || export GIT_AUTHOR_NAME=Claude GIT_COMMITTER_NAME=Claude
git config user.email >/dev/null 2>&1 || export GIT_AUTHOR_EMAIL=noreply@anthropic.com GIT_COMMITTER_EMAIL=noreply@anthropic.com
export GIT_INDEX_FILE="$(mktemp -u)"
tmp="$(mktemp)"
trap 'rm -f "$GIT_INDEX_FILE" "$tmp"' EXIT

git read-tree --prefix=site/ "$main_sha^{tree}"
git rm -r -q --cached --ignore-unmatch site/assets/cars site/tools site/CNAME site/.github >/dev/null

{ echo "$main_sha"; git ls-tree -l "$main_sha" assets/cars/ | python3 -I -c '
import re, sys
for line in sys.stdin:
    meta, path = line.rstrip("\n").split("\t", 1)
    name = path.rsplit("/", 1)[-1]
    if re.fullmatch(r"[0-9a-f]{32}(-m|-s)?\.(jpg|webp)", name):
        print(name, meta.split()[3])
'; } > "$tmp"
photos=$(( $(wc -l < "$tmp") - 1 ))
[ "$photos" -gt 0 ] || { echo "pages: no photos listed, refusing to publish" >&2; exit 1; }
git update-index --add --cacheinfo "100644,$(git hash-object -w "$tmp"),cf/photos.txt"
git update-index --add --cacheinfo "100644,$(git hash-object -w tools/cf/build.mjs),cf/build.mjs"
git update-index --add --cacheinfo "100644,$(git hash-object -w tools/cf/_headers),site/_headers"

tree=$(git write-tree)
parent=""
if git fetch -q --depth 1 origin pages 2>/dev/null; then parent=$(git rev-parse FETCH_HEAD); fi
if [ -n "$parent" ] && [ "$(git rev-parse "$parent^{tree}")" = "$tree" ]; then echo "pages: nothing new"; exit 0; fi
commit=$(git commit-tree "$tree" ${parent:+-p "$parent"} -m "Site for Cloudflare, from main ${main_sha:0:9} ($photos photos)")
git push -q origin "$commit:refs/heads/pages"
echo "pages: pushed ${commit:0:9}"
