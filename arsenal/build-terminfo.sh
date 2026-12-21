#!/bin/sh
# build-terminfo.sh -- the terminfo entries the carried ncurses tools need.
#
# testdisk, photorec and dvtm link a static ncurses, and the stick has no
# terminfo database: each one stopped at "Terminfo file is missing" before
# drawing a screen. this copies the compiled entries for the terminals a stick
# meets -- its own consoles (linux, the vt serial family), the ssh clients that
# reach it, dvtm's own (it sets TERM=dvtm-256color for what runs inside), and
# every terminal terminfo knows that reads no ANSI escape --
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
# and every other entry this terminfo has decides two lists: the names that
# read no CSI, and the few that do though their model does not. /etc/shrc,
# learn, canvas.py and the busybox and abduco patches carry them, one line
# each, so a hunk keeps its length.
#
# needs: docker. output: ./arsenal/terminfo/ (or $1/terminfo/), the table in
# learn/lib/ui, arsenal/lib/ui and arsenal/canvas.py, the two lists, plus the
# arsenal.lock row to paste, printed last.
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
# and of every name this terminfo knows, whether its cursor address is a
# CSI sequence: the lists /etc/shrc, busybox, abduco and learn decide by
toe -a | grep -v '^-->' | cut -f1 | grep -v '+' | sort -u | while read -r t; do
  c=0; infocmp -1 "$t" 2>/dev/null | grep -q '^[[:space:]]*cup=\(\\E\[\|\\233\)' && c=1
  echo "$t $c"
done > /out/.classes
# and the entry of every one that reads no CSI, so a curses tool (testdisk,
# photorec, dvtm, frotz) draws on an hp2621 or a data general with its own
# codes. without its entry testdisk falls back to a vt100's, which such a
# terminal prints as text
awk '$2 == 0 { print $1 }' /out/.classes | while read -r t; do
  d=/out/terminfo/$(printf %.1s "$t")
  [ -f "$d/$t" ] && continue
  f=/usr/share/terminfo/$(printf %.1s "$t")/$t
  [ -f "$f" ] || f=/etc/terminfo/$(printf %.1s "$t")/$t
  [ -f "$f" ] || { echo "terminfo: no entry for $t" >&2; exit 1; }
  mkdir -p "$d" && cp "$f" "$d/$t"
done
apk list -I 2>/dev/null | sed -n 's/^ncurses-terminfo-\([0-9][^ ]*\) .*/\1/p' > /out/terminfo/.ncurses
chown -R "$(stat -c %u:%g /out)" /out/terminfo
INNER
v=$(cat "$OUT/terminfo/.ncurses"); rm -f "$OUT/terminfo/.ncurses"
# the two lists every program here decides by, from every entry: a name
# reads no CSI if it is in NOCSI, or is a variant (before its dash) of one
# and not in ANSIKIN, or is a vt and two digits -- busybox's patch 0031 rows
# and dumb among them -- and reads it otherwise. the smallest lists that
# give each name what terminfo says, and any name they get wrong stops this
here=$(dirname "$0")
rows="dumb $(sed -n 's/^+G("\([a-z0-9]*\)".*/\1/p' "$here"/../patches/busybox/0031-*.patch | tr '\n' ' ')"
cls=$(awk -v rows="$rows" '
function base(t) { sub(/-.*/, "", t); return t }
function cls(t, no, kin,   b) {
  sub(/^dec-/, "", t)
  if (t == "" || (t in row) || (no && (t in NO))) return 0
  if (kin && (t in KIN)) return 1
  b = base(t)
  if (b != t && ((b in row) || (no && (b in NO)))) return 0
  if (t ~ /^vt[0-9][0-9]([^0-9]|$)/) return 0
  return 1
}
BEGIN { n = split(rows, r, " "); for (i = 1; i <= n; i++) row[r[i]] = 1 }
{ csi[$1] = $2 }
END {
  for (t in csi) if (!csi[t] && cls(t, 0, 0)) full[t] = 1
  for (t in full) if (base(t) == t || !(base(t) in full)) NO[t] = 1
  for (t in csi) if (csi[t] && !cls(t, 1, 0)) KIN[t] = 1
  for (t in csi) if (cls(t, 1, 1) != csi[t]) { print "terminfo: the lists get " t " wrong" > "/dev/stderr"; bad = 1 }
  if (bad) exit 1
  for (t in NO) print "n", t
  for (t in row) print "n", t
  for (t in KIN) print "k", t
}' "$OUT/.classes" | LC_ALL=C sort)
nocsi=$(printf '%s\n' "$cls" | sed -n 's/^n //p' | tr '\n' ' '); nocsi=${nocsi% }
kin=$(printf '%s\n' "$cls" | sed -n 's/^k //p' | tr '\n' ' '); kin=${kin% }
[ -n "$nocsi" ] && [ -n "$kin" ] || { echo "terminfo: no lists" >&2; exit 1; }
rm -f "$OUT/.classes"
# into /etc/shrc and both lib/ui (one line each, after learn's table), and
# into the busybox and abduco patches: one line each, so a hunk keeps its
# length -- the lists change only with this terminfo
f=$here/../overlay/etc/shrc
awk -v n="$nocsi" -v k="$kin" '/^# BEGIN nocsi/ { print; print "_NOCSI=\"" n "\""; print "_ANSIKIN=\"" k "\""; skip = 1; next }
  /^# END nocsi/ { skip = 0 } !skip' "$f" > "$f.new" && mv "$f.new" "$f"
for f in "$here"/../patches/busybox/0032-*.patch "$here"/../patches/abduco/0002-*.patch; do
  awk -v n="$nocsi" -v k="$kin" '
    /^\+static const char glass_nocsi\[\] = / { print "+static const char glass_nocsi[] = \" " n " \";"; next }
    /^\+static const char glass_ansikin\[\] = / { print "+static const char glass_ansikin[] = \" " k " \";"; next } 1' "$f" > "$f.new" && mv "$f.new" "$f"
done
# learn's table, in both copies of lib/ui (arsenal's is held byte-identical
# to learn's): one case arm per kind, the names in this script's order
for ui in "$here/../learn/lib/ui" "$here/lib/ui"; do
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
  printf '_UI_NOCSI="%s"\n_UI_ANSIKIN="%s"\n' "$nocsi" "$kin"
  sed -n '/^# END terms/,$p' "$ui"
} > "$ui.new" && mv "$ui.new" "$ui"
done
# and the arsenal's drawing engine's (atlas, view, chart), which adds the
# line glyphs: one entry a name, three a line, in the same order
cv="$here/canvas.py"
{
  sed -n '1,/^# BEGIN terms/p' "$cv"
  echo 'KNOWN = {'
  for k in colour mono none; do
    awk -v k="$k" '$2 == k { printf "\"%s\": (\"%s\", %s, %s)\n", $1, $2, $3, $4 }' "$OUT/.tiers"
  done | awk '{ l = l (n % 3 ? " " : "    ") $0 ","; if (++n % 3 == 0) { print l; l = "" } } END { if (l != "") print l }'
  echo '}'
  printf 'NOCSI = frozenset("%s".split())\nANSIKIN = frozenset("%s".split())\n' "$nocsi" "$kin"
  sed -n '/^# END terms/,$p' "$cv"
} > "$cv.new" && mv "$cv.new" "$cv"
rm -f "$OUT/.tiers"
# one sha over the whole tree: every entry's own sha, in a fixed order
sha=$(cd "$OUT" && find terminfo -type f | LC_ALL=C sort | xargs sha256sum | sha256sum | cut -d' ' -f1)
bytes=$(cd "$OUT" && find terminfo -type f -exec cat {} + | wc -c)
echo "terminfo: $(find "$OUT/terminfo" -type f | wc -l) entries -> $OUT/terminfo"
printf 'terminfo    ncurses@%s(terminfo-db)  %s  %s\n' "$v" "$bytes" "$sha"
