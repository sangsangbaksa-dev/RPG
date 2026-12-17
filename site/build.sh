#!/usr/bin/env sh
# 소개 페이지에 쓸 그림과 글꼴을 game/assets 에서 site/ 로 옮긴다.
# 저장소 어디서 실행해도 된다: sh site/build.sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(dirname "$here")
assets="$root/game/assets"

mkdir -p "$here/img" "$here/fonts"

copy_if() {
  if [ -f "$1" ]; then
    cp "$1" "$2"
    echo "복사: ${1#$root/}"
  else
    echo "없음, 건너뜀: ${1#$root/}"
  fi
}

copy_if "$assets/sprites/title_bg_2x.png" "$here/img/title_bg_2x.png"
copy_if "$assets/sprites/chars/player1.png" "$here/img/player1.png"
copy_if "$assets/sprites/chars/player2.png" "$here/img/player2.png"
copy_if "$assets/fonts/OFL.txt" "$here/fonts/OFL.txt"

# 글꼴: 원본은 5MB가 넘어서 페이지에 쓰는 글자만 남긴 woff2를 만든다.
# fonttools(pyftsubset)와 brotli가 없으면 원본 ttf를 그대로 복사한다(style.css가 둘 다 찾는다).
font="$assets/fonts/Galmuri11.ttf"
if [ -f "$font" ]; then
  if command -v pyftsubset >/dev/null 2>&1 && python3 -c "import brotli" >/dev/null 2>&1; then
    chars=$(mktemp)
    # 페이지 글자 + 인쇄 가능한 ASCII 전부
    python3 - "$here/index.html" "$here/style.css" > "$chars" <<'PY'
import sys
text = "".join(open(p, encoding="utf-8").read() for p in sys.argv[1:])
text += "".join(chr(c) for c in range(0x20, 0x7f))
sys.stdout.write("".join(sorted(set(text))))
PY
    pyftsubset "$font" --text-file="$chars" --flavor=woff2 \
      --layout-features='*' --output-file="$here/fonts/Galmuri11-subset.woff2"
    rm -f "$chars" "$here/fonts/Galmuri11.ttf"
    echo "글꼴: fonts/Galmuri11-subset.woff2"
  else
    cp "$font" "$here/fonts/Galmuri11.ttf"
    echo "글꼴: pyftsubset 없음, 원본 ttf 복사(약 5MB)"
  fi
fi
