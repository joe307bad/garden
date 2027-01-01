#!/bin/sh
# Builds the site here and publishes it at https://garden.joebad.com. Fly only serves the files: the pictures for shared
# links are drawn with this Mac's fonts, which can't be given away with the code.
# usage: sh site/deploy.sh
set -eu
cd "$(dirname "$0")/.."; sh site/build.sh
exec flyctl deploy --config site/fly/fly.toml --remote-only --ha=false
