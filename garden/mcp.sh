#!/bin/sh
# Starts Garden's MCP server for agents working in this folder: the installed `garden`, which the Mac
# app keeps up to date, or else this checkout's own, built the first time. GARDEN_DEV=1 always takes that.
set -eu
cd "$(dirname "$0")/.."
if [ -z "${GARDEN_DEV:-}" ] && g=$(command -v garden || ls "$HOME/.local/bin/garden" 2>/dev/null); then exec "$g" mcp; fi
for g in target/garden target/bin/garden; do if [ -x "$g" ]; then exec "$g" mcp; fi; done
mkdir -p target/bin; blood build garden.cli.main -o target/bin/garden >&2; exec target/bin/garden mcp
