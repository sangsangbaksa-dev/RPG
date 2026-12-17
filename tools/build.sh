#!/bin/sh
# 게임 묶기. three와 esbuild는 NODE_MODULES 경로(기본 ./node_modules)에서 찾는다.
set -e
cd "$(dirname "$0")/.."
NM=${NODE_MODULES:-./node_modules}
NODE_PATH=$NM "$NM/.bin/esbuild" src/main.js --bundle --minify --format=esm --target=es2020 --outfile=play/game.min.js
NODE_PATH=$NM "$NM/.bin/esbuild" src/main.js --bundle --format=esm --platform=neutral --outfile=tools/sim.bundle.mjs --log-level=warning
