#!/usr/bin/env bash
# Publishes the site to Cloudflare. Run from the repo, after the normal commit and push to main.
#
# Cloudflare Pages deploys branch "pages". This script makes that branch's next commit from main's HEAD:
#   site/            everything on main except the car photos (they are served from the R2 store), the tools
#                    and GitHub's CNAME file, plus _headers (Cloudflare's header rules)
#   site/attendance/ the staff attendance app. It lives in its own repository (afandinacars/attendance), which
#                    GitHub used to serve at afandinacars.com/attendance/; its current files are taken from there.
#                    If that repository cannot be read, the copy already deployed is kept.
#   cf/build.mjs     run by Cloudflare before each deploy: copies photos the store does not have yet
#   cf/photos.txt    main's commit id, then one line per photo the site needs: "<file name> <bytes>"
#                    (photos still kept in git, and photos that are only in the store: see tools/store.py)
# Nothing is checked out and main is not touched. Prints "pages: pushed <commit>" or "pages: nothing new".
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
main_sha=$(git rev-parse HEAD)
git config user.name >/dev/null 2>&1 || export GIT_AUTHOR_NAME=Claude GIT_COMMITTER_NAME=Claude
git config user.email >/dev/null 2>&1 || export GIT_AUTHOR_EMAIL=noreply@anthropic.com GIT_COMMITTER_EMAIL=noreply@anthropic.com
export GIT_INDEX_FILE="$(mktemp -u)"
tmp="$(mktemp)"
trap 'rm -f "$GIT_INDEX_FILE" "$tmp"' EXIT

parent=""
if git fetch -q --depth 1 origin pages 2>/dev/null; then parent=$(git rev-parse FETCH_HEAD); fi

git read-tree --prefix=site/ "$main_sha^{tree}"
git rm -r -q --cached --ignore-unmatch site/assets/cars site/tools site/store site/.gitignore site/CNAME site/.github site/attendance >/dev/null
if git fetch -q --depth 1 https://github.com/afandinacars/attendance HEAD 2>/dev/null; then
  git read-tree --prefix=site/attendance/ "FETCH_HEAD^{tree}"
elif [ -n "$parent" ] && git rev-parse -q --verify "$parent:site/attendance" >/dev/null; then
  echo "pages: attendance repository not reachable, keeping the deployed copy" >&2
  git read-tree --prefix=site/attendance/ "$parent:site/attendance"
else
  echo "pages: the attendance app could not be read, refusing to publish without it" >&2; exit 1
fi

# the photos the site needs: the ones still kept in git, plus the ones that are only in the store (store/photos.txt)
{ echo "$main_sha"
  { git ls-tree -l "$main_sha" assets/cars/; echo "--store--"; git show "$main_sha:store/photos.txt" 2>/dev/null || true; } | python3 -I -c '
import re, sys
ok = re.compile(r"[0-9a-f]{32}(-m|-s)?\.(jpg|webp)")
seen, store = {}, False
for line in sys.stdin:
    line = line.rstrip("\n")
    if line == "--store--":
        store = True
    elif store:
        a = line.split()
        if len(a) >= 2 and ok.fullmatch(a[0]) and a[1].isdigit():
            seen.setdefault(a[0], a[1])
    elif "\t" in line:
        meta, path = line.split("\t", 1)
        name = path.rsplit("/", 1)[-1]
        if ok.fullmatch(name):
            seen[name] = meta.split()[3]
for name in sorted(seen):
    print(name, seen[name])
'; } > "$tmp"
photos=$(( $(wc -l < "$tmp") - 1 ))
[ "$photos" -gt 0 ] || { echo "pages: no photos listed, refusing to publish" >&2; exit 1; }
git update-index --add --cacheinfo "100644,$(git hash-object -w "$tmp"),cf/photos.txt"
git update-index --add --cacheinfo "100644,$(git hash-object -w tools/cf/build.mjs),cf/build.mjs"
git update-index --add --cacheinfo "100644,$(git hash-object -w tools/cf/_headers),site/_headers"
# where the pages of sold cars send their visitors (written by tools/build_static.py)
if rules=$(git rev-parse -q --verify "$main_sha:store/redirects"); then
  git update-index --add --cacheinfo "100644,$rules,site/_redirects"
fi

tree=$(git write-tree)
if [ -n "$parent" ] && [ "$(git rev-parse "$parent^{tree}")" = "$tree" ]; then echo "pages: nothing new"; exit 0; fi
commit=$(git commit-tree "$tree" ${parent:+-p "$parent"} -m "Site for Cloudflare, from main ${main_sha:0:9} ($photos photos)")
git push -q origin "$commit:refs/heads/pages"
echo "pages: pushed ${commit:0:9}"
