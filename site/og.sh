#!/bin/sh
# Makes the picture that shared links show, site/og.png, with headless Chrome. Run it on a Mac when the words change.
set -eu
cd "$(dirname "$0")/.."; chrome=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
[ -x "$chrome" ] || { echo "og.sh: Google Chrome isn't at $chrome; set CHROME" >&2; exit 1; }
mkdir -p target; leaf=$(sed -n 's/.* d="\([^"]*\)".*/\1/p' site/public/favicon.svg)
cat > target/og.html <<H
<!doctype html><meta charset="utf-8"><style>
body{margin:0;width:1200px;height:630px;box-sizing:border-box;padding:84px 90px;background:#0e120f;color:#e9efea;font-family:system-ui,sans-serif;display:flex;flex-direction:column;justify-content:space-between}
div{display:flex;align-items:center;gap:22px;font-family:Baskerville,serif;font-size:46px}svg{width:62px;fill:#6cc892}h1{margin:0;font-family:Baskerville,serif;font-weight:400;font-size:112px;line-height:1.05;letter-spacing:-.02em}p{margin:0;font-size:31px;color:#a5b1a8}
</style><div><svg viewBox="0 0 32 32"><path d="$leaf"/></svg>Garden</div><h1>Build serious software</h1><p>Plans, gates and evidence for software that agents write</p>
H
rm -f site/og.png
# It can end with an error after the picture is written, so the picture says whether it worked.
"$chrome" --headless=new --user-data-dir="$PWD/target/og-chrome" --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --window-size=1200,630 --screenshot=site/og.png "file://$PWD/target/og.html" >/dev/null 2>&1 || true
[ -s site/og.png ] || { echo "og.sh: Chrome made no picture" >&2; exit 1; }; echo site/og.png
