#!/bin/sh
# build-python.sh -- stage a carried static musl python + its python tools
# (sqlmap, impacket).
#
# building cpython static from scratch is impractical (dozens of static C-ext
# deps), so we carry python-build-standalone: cpython built reproducibly FROM
# SOURCE by Astral's CI, pinned to a release and verified by sha256 -- the same
# spirit as xos's host-provided musl (SOURCES.md). x86_64 baseline (not v2/v3),
# so it runs on any host CPU. musl, so it needs no glibc on the target.
#
# it has dynamic .so stdlib extensions, which noexec p3 will not dlopen -- so
# on the stick it runs through xexec's TREE mode, which stages the whole python
# onto an ephemeral exec surface:
#
#   sh ~/tools/xexec -t ~/tools/python bin/python3 ~/tools/sqlmap/sqlmap.py -u ...
#   sh ~/tools/xexec -t ~/tools/python bin/python3 ~/tools/impacket/secretsdump.py ...
#
# impacket rides along too: pure python whose only native deps ship musllinux
# wheels, so it installs into python/'s site-packages with ZERO compilation
# (its .so must ride the same exec-tmpfs as the interpreter -- p3 is noexec).
# ~/tools/impacket/ carries only its 70 runnable example scripts.
#
# needs: wget, tar, git, sha256sum. output: ./arsenal/{python,sqlmap,impacket}.
#
# EVERY artifact is PINNED and verified fail-closed: the python tarball by
# sha256, sqlmap to an exact revision, the impacket sdist by sha256, and every
# impacket dependency wheel by sha256 via impacket.requirements (installed
# --require-hashes --no-deps). edit the pins below / that file to move versions;
# keep arsenal/arsenal.lock in step.
set -eu
OUT="${1:-arsenal}"; mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
SELF=$(cd "$(dirname "$0")" && pwd)      # holds impacket.requirements
REL=20260901; PYVER=3.12.14
PY_SHA=1f37044c8cdbd74d5ee112a753c65ef209fedd169c98f3e4e748a93e27eb27a4
SQLMAP_REV=d486742
BASE="https://github.com/astral-sh/python-build-standalone/releases/download/$REL"
# _stripped: the same build without its debug info. the plain install_only carried
# 170M of it, and xexec copies the whole tree into RAM on every run.
ASSET="cpython-$PYVER+$REL-x86_64-unknown-linux-musl-install_only_stripped.tar.gz"

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; cd "$tmp"
echo "fetching $ASSET ..."
wget -q "$BASE/$ASSET" -O py.tgz
got=$(sha256sum < py.tgz | cut -d' ' -f1)
[ "$got" = "$PY_SHA" ] || { echo "sha256 MISMATCH -- refusing" >&2; echo "  got  $got" >&2; echo "  want $PY_SHA" >&2; exit 1; }
echo "sha256 verified against pin"
tar xzf py.tgz                      # -> python/
rm -rf "$OUT/python"; mv python "$OUT/python"
cd "$OUT"
# carry the musl loader. python-build-standalone's install_only build is
# DYNAMIC against musl's /lib/ld-musl-x86_64.so.1 and does NOT bundle it -- so
# on the fort (which has no /lib and forbids a loader) python cannot execve at
# ALL; it only ever ran on a dev host that happened to have musl installed, and
# that masked the gap. ship the same host-provided musl every xos binary links
# (SOURCES: host musl); python already carries RPATH=$ORIGIN/../lib for its own
# libs, so this loader is the ONLY missing piece. xexec/jail mount it at /lib at
# run time (the fort ships only an empty /lib mountpoint, no loader file -- so
# the image's "no ld-musl" invariant holds).
_ld=$(readlink -f /lib/ld-musl-x86_64.so.1 2>/dev/null)
[ -f "$_ld" ] || { echo "FAIL: host musl loader /lib/ld-musl-x86_64.so.1 missing -- install musl; the carried python links against it" >&2; exit 1; }
install -m 0755 "$_ld" "$OUT/python/lib/ld-musl-x86_64.so.1"
# pinned checkout: clone then land on the exact rev, so the tool is reproducible
# (a bare --depth 1 would drift to whatever HEAD happens to be).
if [ ! -d sqlmap ]; then
  git clone --filter=blob:none https://github.com/sqlmapproject/sqlmap sqlmap >/dev/null 2>&1
fi
# land on the exact pin EVERY run, not only the first clone: an existing checkout
# left at some other commit (stale, hand-edited, tampered) would otherwise ship
# unverified -- the same re-check build-docs/build-arsenal-c already do. assert it.
# -f and clean: a hand edit in the tree is thrown away, not carried past the pin
git -C sqlmap checkout -q -f "$SQLMAP_REV" 2>/dev/null && git -C sqlmap clean -qfdx \
  || { echo "FAIL: sqlmap cannot check out pin $SQLMAP_REV" >&2; exit 1; }
_sh=$(git -C sqlmap rev-parse HEAD 2>/dev/null)
case "$_sh" in "$SQLMAP_REV"*) : ;; *) echo "FAIL: sqlmap HEAD $_sh != pin $SQLMAP_REV" >&2; exit 1 ;; esac
# the carried patches (arsenal/patches/sqlmap), checked first: one that no
# longer fits the pin refuses the build rather than ship sqlmap unpatched
for p in "$SELF/patches/sqlmap"/*.patch; do
  [ -f "$p" ] || continue
  { git -C sqlmap apply --check "$p" && git -C sqlmap apply "$p"; } \
    || { echo "FAIL: carried patch $(basename "$p") does not apply to sqlmap $SQLMAP_REV" >&2; exit 1; }
  echo "sqlmap: applied $(basename "$p")"
done
# ---- impacket: the carried python offensive suite -------------------------
# every wheel version+sha256-pinned in impacket.requirements; --require-hashes
# --no-deps makes pip refuse anything not named there (the complete 21-dist
# tree), so no unpinned byte is ever imported. installed INTO python/ so the
# musl .so ride xexec's exec-tmpfs with the interpreter.
REQ="$SELF/impacket.requirements"
IMP_VER=0.13.1
IMP_SDIST_SHA=ed91c802b6beff6546afd2262942bc1a188b4671fb91ec751d46a1d66d28c2cf
if [ -f "$REQ" ]; then
  echo "installing impacket deps into the carried python (require-hashes) ..."
  "$OUT/python/bin/python3" -m pip install --no-cache-dir --disable-pip-version-check \
    --require-hashes --no-deps -r "$REQ" >/dev/null
  # the runnable tools (secretsdump, GetUserSPNs, ntlmrelayx, psexec, ...) live
  # in the sdist's examples/, not the wheel; carry them as a pure tree run BY
  # the carried python. pin the sdist by sha256, fail-closed like the tarball.
  echo "fetching impacket $IMP_VER sdist for its example tools ..."
  wget -q "https://files.pythonhosted.org/packages/source/i/impacket/impacket-$IMP_VER.tar.gz" -O imp.tgz
  got=$(sha256sum < imp.tgz | cut -d' ' -f1)
  [ "$got" = "$IMP_SDIST_SHA" ] || { echo "impacket sdist sha256 MISMATCH -- refusing" >&2
                                     echo "  got  $got" >&2; echo "  want $IMP_SDIST_SHA" >&2; exit 1; }
  tar xzf imp.tgz
  rm -rf "$OUT/impacket"; mkdir "$OUT/impacket"
  cp "impacket-$IMP_VER"/examples/*.py "$OUT/impacket/"
  rm -rf "impacket-$IMP_VER" imp.tgz
  echo "impacket: $IMP_VER staged ($(ls "$OUT/impacket"/*.py | wc -l | tr -d ' ') tools)"
else
  echo "note: no impacket.requirements beside $0 -- skipping impacket" >&2
fi

# cut what no stick can use, now that pip is done with the tree: the tk gui and
# idle (there is no display), libpython (only a program that embeds python links
# it; python3.12 itself needs nothing but libc), and the headers, pkgconfig,
# python-config and ensurepip, which only build or bootstrap. pip stays.
# share/terminfo is ncurses' own copy of the database, but this musl build ships
# no _curses or readline module to read it (sqlmap falls back when readline is
# missing), so it is ~2000 files no carried tool can reach -- and xexec copies
# every one into tmpfs on each run.
( cd "$OUT/python" && rm -rf include lib/pkgconfig lib/libpython3* \
    lib/itcl* lib/libtcl* lib/tcl9* lib/thread* lib/tk9* \
    lib/python3.12/tkinter lib/python3.12/idlelib lib/python3.12/turtledemo \
    lib/python3.12/turtle.py lib/python3.12/ensurepip lib/python3.12/lib-dynload/_tkinter.* \
    share/terminfo bin/idle3* bin/python3*-config )

# guard the loader carry: the interpreter the python needs must be exactly the
# one xexec/jail provide at /lib, and it must be carried. a regression here ships
# a python that is dead on hardware, so fail the build loud, not the stick.
_interp=$(readelf -l "$OUT/python/bin/python3.12" 2>/dev/null | awk '/interpreter/{gsub(/[][]/,"");print $NF}')
[ "$_interp" = "/lib/ld-musl-x86_64.so.1" ] \
  || { echo "FAIL: carried python interp is '$_interp', not /lib/ld-musl-x86_64.so.1 -- xexec's /lib provisioning would not match" >&2; exit 1; }
[ -f "$OUT/python/lib/ld-musl-x86_64.so.1" ] \
  || { echo "FAIL: musl loader not carried in python/lib -- python cannot execve on the loader-less fort" >&2; exit 1; }

# the lock row's sha is this tarball's pin, a source digest no staged file
# hashes to. so leave the pin in the tree: lock_check holds the staging to it,
# and a python staged from an older pin or an older script is drift, not presence.
printf '%s\n' "$PY_SHA" > "$OUT/python/.pin"

echo "staged: python $("$OUT/python/bin/python3" --version 2>&1)  +  sqlmap @$(git -C sqlmap rev-parse --short HEAD)"
echo "size: python $(du -sh python|cut -f1), sqlmap $(du -sh sqlmap|cut -f1)$([ -d "$OUT/impacket" ] && echo ", impacket $(du -sh "$OUT/impacket"|cut -f1)")"
