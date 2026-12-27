#!/bin/sh
# Renames an application everywhere: folders, packages, programs, scripts, docs and catalogue.
# usage: sh tools/rename.sh OLD NEW     then read `git diff`, run the checks and commit
#        sh tools/rename.sh --check     proves it for every application, in a copy
# To change only what people read, use the MCP's `rename`, and garden/app/name.blood for the app.
#
# Kept on purpose, so nothing that exists outside this folder breaks: past records, the app's
# bundle identifier, the database's place (~/.garden/garden.db) and PowerSync's own /sync/stream.
# Lower-case words in prose stay too: "sync" is also a verb. Needs `garden` and perl.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)

rename() {
  old=$1 new=$2
  case $new in *[!a-z0-9]*|[0-9]*|'') echo "a name for code is lower-case letters and digits: $new" >&2; exit 2 ;; esac
  [ -d "$old" ] || { echo "there is no folder $old" >&2; exit 2; }
  [ ! -e "$new" ] || { echo "$new is taken" >&2; exit 2; }
  title=$(echo "$new" | cut -c1 | tr a-z A-Z)$(echo "$new" | cut -c2-)
  # The catalogue first: it keeps the old id beside the new one, so past results still count.
  # catalog.toml may not have it; checks.toml has every application.
  for list in checks.toml catalog.toml; do
  grep -q "^id = \"$old\"" "$list" || continue
  printf '%s\n' '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"rename","version":"1"}}}' \
    '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
    "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":{\"name\":\"rename\",\"arguments\":{\"path\":\"$old\",\"name\":\"$title\",\"id\":\"$new\"}}}" \
    | GARDEN_CATALOG="$PWD/$list" garden mcp | grep -q "Renamed $old" || { echo "$list has no $old" >&2; exit 1; }
  done
  files | grep -v '^docs/records/' | while read -r f; do
    case $f in *.png|*.jpg|*package-lock.json) continue ;; esac
    OLD=$old NEW=$new perl -0pi -e '
      BEGIN { ($o, $n) = ($ENV{OLD}, $ENV{NEW}); ($O, $N) = (ucfirst $o, ucfirst $n); ($U, $M) = (uc $o, uc $n); }
      my $code = $ARGV =~ /\.(blood|sh|toml|ya?ml|json|lock)$|Dockerfile|\.gitignore$/;
      my @out;
      for (split /(?<=\n)/, $_) {
        if ($ARGV =~ /(catalog|checks)\.toml$/ && /^was = /) { push @out, $_; next }
        s/(?<![\w.])$o(?=\.(?!db\b)\w)/$n/g;                  # packages, and files such as NAME.json
        s/(?<![\w.])$o(?=\/(?!stream))/$n/g;                   # folders
        s/(?<![\w.])$o(?=[-_][a-z])/$n/g;                       # programs and symbols: NAME-load, NAME_main
        s/(?<=garden-mac-)$o\b/$n/g;                            # photographs
        s/(?<![\w])$U(?=_)/$M/g; s/(?<=_)$U(?=_)/$M/g;           # settings: NAME_KEY, GARDEN_NAME_URL
        s/(?<![\w.])$O(?![a-z0-9])/$N/g;                          # Name, NameScene
        s/(?<![\w.\/])(?<!sudo )$o(?![\w.\/(-])/$n/g if $code && !m{^\s*(//|#)}; # the word itself, but not calls or comments
        s/`$o\b/`$n/g;                                           # and where docs quote it as code
        push @out, $_;
      }
      $_ = join "", @out;' "$f"
  done
  move "$old" "$new"
  if [ -d "site/docs/$old" ]; then move "site/docs/$old" "site/docs/$new"; fi
  files | grep -E "(^|/)([^/]*-)?$old(-cases)?(\.[a-z]+)$" | while read -r f; do move "$f" "$(dirname "$f")/$(basename "$f" | sed -E "s/$old(-cases)?\./$new\1./")"; done
}
files() { if [ "${COPY:-}" ]; then find . -type f | sed 's|^\./||'; else git ls-files -co --exclude-standard; fi; }
move() { if [ "${COPY:-}" ]; then mv "$1" "$2"; else git mv "$1" "$2"; fi; }

if [ "${1:-}" != --check ]; then [ $# = 2 ] || { sed -n 2,5p "$0"; exit 2; }; cd "$root"; rename "$1" "$2"; echo "renamed $1 to $2"; exit; fi

copy="$root/target/rename-check"; rm -rf "$copy" "$copy.db"; mkdir -p "$copy"; cd "$root"
git ls-files -co --exclude-standard | grep -vE '^site/(package-lock|content/)' | while read -r f; do [ -f "$f" ] || continue; mkdir -p "$copy/$(dirname "$f")"; cp "$f" "$copy/$f"; done
cd "$copy"; export COPY=1 GARDEN_DB="$copy.db"
for pair in plasma:lattice sync:relay vessel:hull marrow:spine garden:orchard; do rename "${pair%:*}" "${pair#*:}"; done
# What was recorded under the old names still counts under the new ones, ...
export GARDEN_CATALOG="$copy/checks.toml"; garden import docs/records/*.json; garden show relay/copy/complete | head -1 | grep -q 'Relay (relay)'
garden show vessel >/dev/null
# ... nothing still points at the old folders, ...
if grep -rnE '(^|[^[:alnum:]_./-])(plasma|sync|vessel|marrow|garden)/[a-z]' --include='*.blood' --include='*.sh' --include='*.toml' . | grep -v 'was = \|/stream'; then echo "old folders are still named"; exit 1; fi
# ... and all of it compiles.
blood pkg fetch >/dev/null; blood check --all-errors | tail -40; blood check >/dev/null
cd "$root"; rm -rf "$copy" "$copy.db"; echo "everything can be renamed"
