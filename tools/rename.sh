#!/bin/sh
# Renames an application everywhere: folders, packages, programs, scripts, docs and its folder in .garden.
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
  # Its garden.toml names the application.
  OLD=$old NEW=$new perl -0pi -e '($o, $n) = ($ENV{OLD}, $ENV{NEW}); ($O, $N) = (ucfirst $o, ucfirst $n);
    s/^id = "$o"$/id = "$n"/mg; s/^name = "$O"$/name = "$N"/mg' "$([ -d ".garden/$old" ] && echo ".garden/$old/garden.toml" || echo .garden/garden.toml)"
  files | grep -v '^docs/records/' | while read -r f; do
    case $f in *.png|*.jpg|*package-lock.json) continue ;; esac
    OLD=$old NEW=$new perl -0pi -e '
      BEGIN { ($o, $n) = ($ENV{OLD}, $ENV{NEW}); ($O, $N) = (ucfirst $o, ucfirst $n); ($U, $M) = (uc $o, uc $n); }
      my $code = $ARGV =~ /\.(blood|sh|toml|ya?ml|json|lock)$|Dockerfile|\.gitignore$/;
      my @out;
      for (split /(?<=\n)/, $_) {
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
  if [ -d ".garden/$old" ]; then move ".garden/$old" ".garden/$new"; fi
  if [ -d "site/docs/$old" ]; then move "site/docs/$old" "site/docs/$new"; fi
  files | grep -E "(^|/)([^/]*-)?$old(-cases)?(\.[a-z]+)$" | while read -r f; do move "$f" "$(dirname "$f")/$(basename "$f" | sed -E "s/$old(-cases)?\./$new\1./")"; done
}
files() { if [ "${COPY:-}" ]; then find . -type f | sed 's|^\./||'; else git ls-files -co --exclude-standard; fi; }
move() { if [ "${COPY:-}" ]; then mv "$1" "$2"; else git mv "$1" "$2"; fi; }

if [ "${1:-}" != --check ]; then [ $# = 2 ] || { sed -n 2,5p "$0"; exit 2; }; cd "$root"; rename "$1" "$2"; echo "renamed $1 to $2"; exit; fi

copy="$root/target/rename-check"; rm -rf "$copy" "$copy.db"; mkdir -p "$copy"; cd "$root"
# Plasma is a fetched package with its own names, so it is left alone.
{ git ls-files -co --exclude-standard; } | grep -vE '^site/(package-lock|content/)' | while read -r f; do [ -f "$f" ] || continue; mkdir -p "$copy/$(dirname "$f")"; cp "$f" "$copy/$f"; done
cd "$copy"; export COPY=1 GARDEN_DB="$copy.db"
for pair in sync:relay vessel:hull marrow:spine garden:orchard; do rename "${pair%:*}" "${pair#*:}"; done
# Every product still has its list and its tests, under its new name, ...
for n in relay hull spine; do grep -q "^id = \"$n\"$" .garden/$n/orchard.toml && grep -q "case:$n/" .garden/$n/tests/$n.robot || { echo ".garden has no $n"; exit 1; }; done
grep -q '^id = "orchard"$' .garden/orchard.toml || { echo "Garden's own list has no orchard"; exit 1; }
# ... nothing still points at the old folders, ...
if grep -rnE '(^|[^[:alnum:]_./-])(sync|vessel|marrow|garden)/[a-z]' --include='*.blood' --include='*.sh' --include='*.toml' . | grep -v 'was = \|/stream'; then echo "old folders are still named"; exit 1; fi
# ... and all of it compiles.
blood pkg fetch >/dev/null; blood check --all-errors | tail -40; blood check >/dev/null
cd "$root"; rm -rf "$copy" "$copy.db"; echo "everything can be renamed"
