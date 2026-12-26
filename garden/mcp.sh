#!/bin/sh
# Starts Garden's MCP server for agents working in this folder, building it the first time.
set -eu
cd "$(dirname "$0")/.."
for g in target/garden target/bin/garden; do if [ -x "$g" ]; then exec "$g" mcp; fi; done
mkdir -p target/bin; blood build garden.cli.main -o target/bin/garden >&2; exec target/bin/garden mcp
