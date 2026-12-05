#!/usr/bin/env bash
set -euo pipefail

tag=${1:?Specify a release tag, such as v1.2.3}
[[ "$tag" =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]] || { echo "Invalid version tag"; exit 1; }
branch="release-prep/$tag"
git fetch origin "+refs/heads/main:refs/remotes/origin/main" "+refs/heads/$branch:refs/remotes/origin/$branch"
commit=$(git rev-parse "origin/$branch")
main=$(git rev-parse origin/main)
# Permit retry if refs were already pushed but publication failed.
if [[ "$main" != "$commit" && "$(git rev-parse "$commit^")" != "$main" ]]; then
  echo "::error::main changed after the draft was built. Discard the draft and prepare a new release."
  exit 1
fi
git checkout --detach "$commit"
python - "$tag" <<'PY'
import json, sys
from scripts import release
meta = release.read_metadata()
assert sys.argv[1] == "v" + meta["version"], "Prepared version mismatch"
assert json.loads(release.UPDATE_FEED.read_text(encoding="utf8")) == release.update_data(meta), "Prepared feed mismatch"
feed = release.UPDATE_FEED.with_name("update-android15.json")
assert json.loads(feed.read_text(encoding="utf8")) == release.profile_update_data(meta, "android-15-kernel49"), "Prepared A15 feed mismatch"
PY
draft=$(gh release view "$tag" --json isDraft,isPrerelease,targetCommitish,assets)
jq -e --arg commit "$commit" '.isDraft and (.isPrerelease | not) and .targetCommitish == $commit' <<< "$draft" >/dev/null
zip=$(python -c 'from scripts import release; print(release.zip_name(release.read_metadata()["version"]))')
zip15=$(python -c 'from scripts import release, profiles; print(profiles.zip_name(release.read_metadata()["version"], "android-15-kernel49"))')
jq -e --arg zip "$zip15" '[.assets[].name] | index($zip) != null' <<< "$draft" >/dev/null
jq -e --arg zip "$zip" '[.assets[].name] | index($zip) != null' <<< "$draft" >/dev/null
jq -e '[.assets[].name] | index("CHANGELOG.md") != null' <<< "$draft" >/dev/null
# Confirm the exact tag and main point to the prepared commit BEFORE exposing assets.
existing=$(git ls-remote --tags origin "refs/tags/$tag")
if [[ -n "$existing" && "${existing%%$'\t'*}" != "$commit" ]]; then
  echo "::error::Release tag already points to a different commit."
  exit 1
fi
git push --atomic origin "$commit:refs/heads/main" "$commit:refs/tags/$tag"
gh release edit "$tag" --draft=false --latest
# Temporary branch is no longer needed. No post-release commit.
git push origin --delete "$branch"
