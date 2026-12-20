#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "usage: compose.sh pair|stack|single OUT.jpg IMG [IMG]" >&2
  echo "  pair    two tall phone panels side by side on a 1600x2000 (4:5) card" >&2
  echo "  stack   two wide Mac or iPad panels stacked on a 1600x2000 (4:5) card" >&2
  echo "  single  one image, longest side 2400, as JPEG" >&2
  exit 64
}

[ $# -ge 3 ] || usage
mode=$1 out=$2
shift 2
bg='#0b0b0c'

case $mode in
  pair)
    [ $# -eq 2 ] || usage
    magick -size 1600x2000 "xc:$bg" \
      \( "$1" -resize 770x1940 \) -gravity west -geometry +20+0 -composite \
      \( "$2" -resize 770x1940 \) -gravity east -geometry +20+0 -composite \
      -strip -quality 90 "$out"
    ;;
  stack)
    [ $# -eq 2 ] || usage
    magick -size 1600x2000 "xc:$bg" \
      \( "$1" -resize 1560x970 \) -gravity north -geometry +0+20 -composite \
      \( "$2" -resize 1560x970 \) -gravity south -geometry +0+20 -composite \
      -strip -quality 90 "$out"
    ;;
  single)
    [ $# -eq 1 ] || usage
    magick "$1" -resize '2400x2400>' -strip -quality 90 "$out"
    ;;
  *) usage ;;
esac

size=$(stat -c %s "$out" 2>/dev/null || stat -f %z "$out")
[ "$size" -le 5000000 ] || { echo "$out is $size bytes, over X's 5 MB image limit" >&2; exit 1; }
magick identify -format '%f %wx%h ' "$out"
echo "$size bytes"
