#!/bin/sh
# Builds the site that is published, into target/site-dist: its pages, then a picture of each for shared links.
# `results` has a link to the results in every header: the server behind it has to be there too.
# usage: sh site/build.sh [results]     (needs `blood`, python3, and Google Chrome or Chromium)
set -eu
cd "$(dirname "$0")/.."
blood pkg fetch; blood build site.main -o target/site-build
rm -rf target/site-dist; target/site-build target/site-dist "${1:-}"; python3 site/og.py target/site-dist
