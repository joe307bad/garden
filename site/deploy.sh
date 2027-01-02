#!/bin/sh
# Builds the site here and publishes it at https://garden.joebad.com. Fly only serves the files: the pictures for shared
# links are drawn with this Mac's fonts, which can't be given away with the code. Results and releases go with it once
# site/fly/results/fly.toml says where people sign in: site/fly/results/README.md says what that takes and costs.
# usage: sh site/deploy.sh
set -eu
cd "$(dirname "$0")/.."
if grep -q '^POSTS_LOGIN = "https://' site/fly/results/fly.toml; then
  sh site/build.sh results; sh site/garden.sh
  exec flyctl deploy --config site/fly/results/fly.toml --remote-only --ha=false
fi
sh site/build.sh
exec flyctl deploy --config site/fly/fly.toml --remote-only --ha=false
