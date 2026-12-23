#!/usr/bin/env bash
# Bring a shared tree level with origin/main without touching anyone's work.
#
#   scripts/sync_tree.sh [repo path]     exit 0 level or synced, 1 left alone
#
# WHY. CI and worker clones push all day and nothing updated the shared
# tree, so it fell 38, 86 and 193 commits behind, qa_check then refused
# every push from it, and platform reconciled by hand four times between
# 2026-11-05 and 12-14. Approved by Kristjan 2026-12-23. Called by the
# post-commit hooks: a launchd timer cannot read ~/Documents (D-305).
#
# NO STASH, EVER. push_retry's --autostash left conflict markers in 23
# files on 2026-11-12. Local commits are replayed onto origin/main as git
# objects, with no working tree involved, then `reset --keep` moves the
# tree: it changes only files that differ between the two commits and
# refuses, changing nothing, if one of those has uncommitted edits.
set -uo pipefail
# Inside a hook git exports these, and they would redirect every call here.
unset GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE GIT_PREFIX
cd "${1:-.}" || exit 1
no() { echo "sync: tree left as it was: $*"; exit 1; }

[ "$(git symbolic-ref --short HEAD 2>/dev/null)" = main ] || exit 0
gd="$(git rev-parse --absolute-git-dir)"
for m in rebase-merge rebase-apply MERGE_HEAD CHERRY_PICK_HEAD; do
  [ -e "$gd/$m" ] && no "a rebase, merge or cherry-pick is in progress"
done
lock="$gd/tls-sync.lock"
find "$lock" -maxdepth 0 -mmin +10 -exec rmdir {} \; 2>/dev/null
mkdir "$lock" 2>/dev/null || no "another chat is syncing"
trap 'rmdir "$lock" 2>/dev/null' EXIT

git fetch -q origin main 2>/dev/null || no "could not reach origin"
behind=$(git rev-list --count HEAD..origin/main)
[ "$behind" -gt 0 ] || exit 0
[ -z "$(git diff --name-only --diff-filter=U)" ] || no "unmerged files"
git diff --cached --quiet || no "a chat has staged work: $(git diff --cached --name-only | head -3 | tr '\n' ' ')"

start=$(git rev-parse HEAD); new=$(git rev-parse origin/main); kept=0; dup=0
for c in $(git rev-list --reverse origin/main..HEAD); do
  [ "$(git rev-list --parents -n1 "$c" | wc -w)" -eq 2 ] || no "$(git log -1 --format=%h "$c") is a merge commit"
  # Cherry-pick without a working tree: a throwaway commit holding the new
  # tip's content on top of c's parent makes that parent the merge base
  # (git 2.39 has no --merge-base). Else two commits to one file "conflict".
  tip=$(git commit-tree "$new^{tree}" -p "$c^" -m sync-base) || no "git failed"
  tree=$(git merge-tree --write-tree "$tip" "$c" 2>/dev/null) \
    || no "$(git log -1 --format='%h "%s"' "$c") conflicts with origin"
  tree=$(echo "$tree" | head -1)
  # Already on origin under another hash: drop it instead of replaying it.
  if [ "$tree" = "$(git rev-parse "$new^{tree}")" ]; then dup=$((dup+1)); continue; fi
  new=$(git log -1 --format=%B "$c" | \
    GIT_AUTHOR_NAME="$(git log -1 --format=%an "$c")" \
    GIT_AUTHOR_EMAIL="$(git log -1 --format=%ae "$c")" \
    GIT_AUTHOR_DATE="$(git log -1 --format=%aI "$c")" \
    git commit-tree "$tree" -p "$new") || no "could not replay $c"
  kept=$((kept+1))
done
[ "$(git rev-parse HEAD)" = "$start" ] || no "another chat committed meanwhile"
git update-index -q --refresh >/dev/null 2>&1
out=$(git reset --keep "$new" 2>&1) || no "origin changes a file with uncommitted edits here ($(echo "$out" | head -1))"
echo "sync: caught up $behind commit(s); replayed $kept, dropped $dup already on origin"
