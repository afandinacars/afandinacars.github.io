#!/usr/bin/env bash
# Saves a freshly built site and gets it live. Run from the repo after the build (the sync task's last step
# before refreshing the admin copy's photo list). It does, in order:
#   1. new photos: sent straight to the photo store when it can be reached ("direct"), and only listed in
#      store/photos.txt; otherwise committed here as before ("git") and copied by Cloudflare during its build.
#      A file the store would not take also goes through git, so every run ends with all photos reachable.
#   2. the pages (and the list) are committed and pushed to main; nothing else in the repo is touched.
#   3. tools/cf_publish.sh hands the result to Cloudflare.
# Safe to run again after a failure or a timeout: it continues where it stopped.
# Never force-pushes. Any failure stops the script with a non-zero exit before anything goes live.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
S="python3 -I tools/store.py"
git config user.name >/dev/null 2>&1 || git config user.name Claude
git config user.email >/dev/null 2>&1 || git config user.email noreply@anthropic.com

paths=()
stage() {
  paths=()
  for p in index.html assets/cars assets/notes.json car cars saudi egypt en sold feed parts equipment advisor login register account reset offers sitemap.xml robots.txt sw.js store; do
    if [ -e "$p" ]; then paths+=("$p"); fi
  done
  git add -A -- "${paths[@]}"
}
save() {  # commit what is staged, if anything, and push it
  if git diff --cached --quiet; then return 1; fi
  git commit -q -m "$1"
  push_main
}
push_main() {  # main can move under a run (a scheduled job pushing its pass): bring it in and push again
  local i
  for i in 1 2 3; do
    if git -c push.negotiate=true push -q origin HEAD:main; then return 0; fi
    git -c rebase.autoStash=true pull -q --rebase origin main || return 1
  done
  return 1
}
through_git() {  # stdin: photo file names to commit here after all
  sed 's#^#assets/cars/#' | xargs -r -d '\n' git add -f --
}

new="$($S new .)"
count=0; mode=none
if [ -n "$new" ]; then
  count=$(printf '%s\n' "$new" | wc -l)
  if $S reach; then mode=direct; else mode=git; fi
fi
$S collect . "$mode"
if [ "$mode" = git ]; then printf '%s\n' "$new" | through_git; fi
stage
if save "Sync showroom from admin copy"; then echo "sync: pushed $(git rev-parse --short=9 HEAD)"; else echo "sync: nothing changed"; fi

failed_count=0
if [ "$mode" = direct ]; then
  if ! failed="$($S upload . "$(git rev-parse HEAD)")"; then
    failed_count=$(printf '%s\n' "$failed" | grep -c . || true)
    printf '%s\n' "$failed" | $S drop .
    printf '%s\n' "$failed" | grep . | through_git
    stage
    save "Photos the store did not take directly" && echo "sync: pushed $(git rev-parse --short=9 HEAD)"
  fi
fi
echo "photos: $count new, sent $mode$( [ "$failed_count" -gt 0 ] && echo ", $failed_count of them through git instead" || true)"
bash tools/cf_publish.sh
# 4. customers who asked to be told about a price drop get their e-mail (needs the mail key on the Worker; harmless without it)
python3 -I tools/price_mail.py . || true
