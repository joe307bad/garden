#!/bin/sh
# Builds the image that Fly would run and runs it on this machine alone, with results and a Keycloak of its own:
# http://127.0.0.1:PORT, where `joe` and `ann` sign in with their name as password. Run again it does what a deploy does: a new
# image, with the posts that were there. Nothing is published. Needs Docker and `blood`.
# usage: sh site/try.sh [PORT] [GARDEN]     (GARDEN is Garden for Linux on this machine's processor, if it is built already)
#        sh site/try.sh done                (takes it away, with its posts)
set -eu
name=garden-site-try; port=${1:-8080}; garden=${2:-}; login=$name-login
if [ "$port" = done ]; then docker rm -f $name $login >/dev/null 2>&1 || true; docker volume rm $name >/dev/null 2>&1 || true; docker network rm $name >/dev/null 2>&1 || true; exit; fi
[ -z "$garden" ] || garden=$(cd "$(dirname "$garden")" && pwd)/$(basename "$garden")
cd "$(dirname "$0")/.."
case $(docker info -f '{{.Architecture}}') in aarch64|arm64) cpu=aarch64; platform=linux/arm64 ;; *) cpu=x86_64; platform=linux/amd64 ;; esac
[ -n "$garden" ] || { sh garden/linux.sh $cpu; garden=target/linux/garden-$cpu; }
sh site/garden.sh "$garden"
sh site/build.sh results
docker buildx build -q --load --platform $platform -f site/fly/results/Dockerfile -t $name .
docker network inspect $name >/dev/null 2>&1 || docker network create $name >/dev/null
if ! docker inspect $login >/dev/null 2>&1; then
  mkdir -p target/site-login
  docker run --rm --platform $platform $name garden posts client --address "http://127.0.0.1:$port" > target/site-login/client.json
  python3 site/realm.py target/site-login/client.json joe ann > target/site-login/garden-realm.json
  docker run -d --name $login --network $name -p "127.0.0.1:$((port + 1)):8080" -v "$PWD/target/site-login/garden-realm.json:/opt/keycloak/data/import/garden-realm.json:ro" \
    -e KC_HOSTNAME="http://127.0.0.1:$((port + 1))" -e KC_HTTP_ENABLED=true -e KC_HOSTNAME_BACKCHANNEL_DYNAMIC=true quay.io/keycloak/keycloak:26.7.5 start-dev --import-realm >/dev/null
fi
docker rm -f $name >/dev/null 2>&1 || true
docker run -d --name $name --network $name --memory 512m -p "127.0.0.1:$port:8080" -e "POSTS_ADDRESS=http://127.0.0.1:$port" \
  -e "POSTS_LOGIN=http://127.0.0.1:$((port + 1))/realms/garden" -e "POSTS_LOGIN_INSIDE=http://$login:8080/realms/garden" -v $name:/data $name >/dev/null
echo "http://127.0.0.1:$port   and people sign in at http://127.0.0.1:$((port + 1)) after about half a minute"
