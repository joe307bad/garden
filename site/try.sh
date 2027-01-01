#!/bin/sh
# Builds the image that Fly would run and runs it on this machine alone, posts included: http://127.0.0.1:PORT. Run again it
# does what a deploy does: a new image, with the posts that were there. Nothing is published. Needs Docker and `blood`.
# usage: sh site/try.sh [PORT] [GARDEN]     (GARDEN is Garden for Linux on this machine's processor, if it is built already)
#        sh site/try.sh done                (takes it away, with its posts)
set -eu
name=garden-site-try; port=${1:-8080}; garden=${2:-}
if [ "$port" = done ]; then docker rm -f $name >/dev/null 2>&1 || true; docker volume rm $name >/dev/null 2>&1 || true; exit; fi
[ -z "$garden" ] || garden=$(cd "$(dirname "$garden")" && pwd)/$(basename "$garden")
cd "$(dirname "$0")/.."
case $(docker info -f '{{.Architecture}}') in aarch64|arm64) cpu=aarch64; platform=linux/arm64 ;; *) cpu=x86_64; platform=linux/amd64 ;; esac
[ -n "$garden" ] || { sh garden/linux.sh $cpu; garden=target/linux/garden-$cpu; }
sh site/garden.sh "$garden"
blood pkg fetch; blood build site.main -o target/site-build; rm -rf target/site-dist; target/site-build target/site-dist
# The pages are built here already: they stand in for the image's first stage.
rm -rf target/built; mkdir -p target/built/src/target; cp -R target/site-dist target/built/src/target/
docker buildx build -q --load --platform $platform --build-context build=target/built -f site/fly/Dockerfile -t $name .
docker rm -f $name >/dev/null 2>&1 || true
docker run -d --name $name --memory 512m -p "127.0.0.1:$port:8080" -e "POSTS_ADDRESS=http://127.0.0.1:$port" -v $name:/data $name >/dev/null
echo "http://127.0.0.1:$port   to let somebody post: docker exec $name posts allow NAME"
