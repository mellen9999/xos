#!/bin/sh
# build-terminfo.sh -- the terminfo entries the carried ncurses tools need.
#
# testdisk, photorec and dvtm link a static ncurses, and the stick has no
# terminfo database: each one stopped at "Terminfo file is missing" before
# drawing a screen. this copies the compiled entries for the terminals a stick
# meets -- its own consoles (linux, the vt serial family), the ssh clients that
# reach it, and dvtm's own (it sets TERM=dvtm-256color for what runs inside) --
# from the same alpine release the C set is built in, so the entries match the
# ncurses those binaries carry. provision ships the tree to ~/tools/terminfo
# and xexec points TERMINFO_DIRS at it.
#
# every hardware terminal a serial line may meet is here, not just the vt320:
# DEC's vt line, wyse, televideo, lear siegler, heathkit, hazeltine, ibm and
# qume, in whichever personality the terminal is set to. and the same entries
# decide how learn draws on each: whether it parses CSI at all (its cup starts
# with one), and whether it has colour or only attributes. that table is
# written into learn/lib/ui between its "terms" markers, from these entries,
# so what learn believes of a terminal is what terminfo says of it.
#
# needs: docker. output: ./arsenal/terminfo/ (or $1/terminfo/), the table in
# learn/lib/ui, arsenal/lib/ui and arsenal/canvas.py, plus the arsenal.lock
# row to paste, printed last.
set -eu
OUT="${1:-arsenal}"; mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
command -v docker >/dev/null || { echo "no docker" >&2; exit 1; }
rm -rf "$OUT/terminfo"
docker run --rm -i --network host -v "$OUT":/out alpine:3.20 sh -e <<'INNER'
apk add --no-cache ncurses ncurses-terminfo >/dev/null
: > /out/.tiers
for t in linux dumb ansi \
         vt52 vt100 vt102 vt220 vt320 vt330 vt340 vt420 vt510 vt520 vt525 \
         wy50 wy60 wy75 wy85 wy99gt wy120 wy160 wy185 wy325 wy350 wy370 wy520 \
         tvi910 tvi912 tvi920c tvi925 tvi950 tvi955 \
         adm3a adm5 h19 hz1500 ibm3151 qvt101 \
         xterm xterm-color xterm-256color screen screen-256color tmux tmux-256color \
         dvtm dvtm-256color foot alacritty st-256color; do
  f=/usr/share/terminfo/$(printf %.1s "$t")/$t
  [ -f "$f" ] || f=/etc/terminfo/$(printf %.1s "$t")/$t
  [ -f "$f" ] || { echo "terminfo: no entry for $t" >&2; exit 1; }
  mkdir -p "/out/terminfo/${t%"${t#?}"}"
  cp "$f" "/out/terminfo/${t%"${t#?}"}/$t"
  # how learn draws there: csi if the cursor address is a CSI sequence,
  # colour if it has eight colours to set, mono if it has an attribute
  d=$(infocmp -1 "$t")
  csi=0; printf '%s\n' "$d" | grep -q '^[[:space:]]*cup=\(\\E\[\|\\233\)' && csi=1
  tier=none
  if [ "$csi" = 1 ]; then
    tier=mono
    n=$(printf '%s\n' "$d" | sed -n 's/^[[:space:]]*colors#\(0x[0-9a-f]*\|[0-9]*\),.*/\1/p')
    [ -n "$n" ] && [ "$((n))" -ge 8 ] && printf '%s\n' "$d" | grep -q '^[[:space:]]*setaf=' && tier=colour
  fi
  # this ncurses under-describes one: its vt525 has no colours, and the
  # terminal has the eight (ncurses 6.5's entry gives them back)
  [ "$t" = vt525 ] && tier=colour
  # and whether ESC(0 draws DEC's line glyphs there: acsc maps q and x to
  # themselves (not on the ansi of a pc, nor a televideo 955)
  dec=0; [ "$csi" = 1 ] && printf '%s\n' "$d" | grep -q '^[[:space:]]*acsc=.*qq.*xx' && dec=1
  printf '%s %s %s %s\n' "$t" "$tier" "$csi" "$dec" >> /out/.tiers
done
apk list -I 2>/dev/null | sed -n 's/^ncurses-terminfo-\([0-9][^ ]*\) .*/\1/p' > /out/terminfo/.ncurses
chown -R "$(stat -c %u:%g /out)" /out/terminfo
INNER
v=$(cat "$OUT/terminfo/.ncurses"); rm -f "$OUT/terminfo/.ncurses"
# learn's table, in both copies of lib/ui (arsenal's is held byte-identical
# to learn's): one case arm per kind, the names in this script's order
for ui in "$(dirname "$0")/../learn/lib/ui" "$(dirname "$0")/lib/ui"; do
{
  sed -n '1,/^# BEGIN terms/p' "$ui"
  echo '_ui_known() {'
  echo '	case "$1" in'
  for k in 'colour 1' 'mono 1' 'none 0'; do
    names=$(awk -v k="$k" '$2" "$3 == k { printf "%s%s", s, $1; s = "|" }' "$OUT/.tiers")
    [ -n "$names" ] && printf '\t\t%s) _tier=%s; _csi=%s ;;\n' "$names" "${k% *}" "${k#* }"
  done
  echo '		*) return 1 ;;'
  echo '	esac'
  echo '}'
  sed -n '/^# END terms/,$p' "$ui"
} > "$ui.new" && mv "$ui.new" "$ui"
done
# and the arsenal's drawing engine's (atlas, view, chart), which adds the
# line glyphs: one entry a name, three a line, in the same order
cv="$(dirname "$0")/canvas.py"
{
  sed -n '1,/^# BEGIN terms/p' "$cv"
  echo 'KNOWN = {'
  for k in colour mono none; do
    awk -v k="$k" '$2 == k { printf "\"%s\": (\"%s\", %s, %s)\n", $1, $2, $3, $4 }' "$OUT/.tiers"
  done | awk '{ l = l (n % 3 ? " " : "    ") $0 ","; if (++n % 3 == 0) { print l; l = "" } } END { if (l != "") print l }'
  echo '}'
  sed -n '/^# END terms/,$p' "$cv"
} > "$cv.new" && mv "$cv.new" "$cv"
rm -f "$OUT/.tiers"
# one sha over the whole tree: every entry's own sha, in a fixed order
sha=$(cd "$OUT" && find terminfo -type f | LC_ALL=C sort | xargs sha256sum | sha256sum | cut -d' ' -f1)
bytes=$(cd "$OUT" && find terminfo -type f -exec cat {} + | wc -c)
echo "terminfo: $(find "$OUT/terminfo" -type f | wc -l) entries -> $OUT/terminfo"
printf 'terminfo    ncurses@%s(terminfo-db)  %s  %s\n' "$v" "$bytes" "$sha"
