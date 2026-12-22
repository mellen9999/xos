#!/bin/bash
# build/rootfs.sh -- the image: root filesystem and verity tree
# a module of build.sh: sourced by it, never run. it defines functions and
# nothing else; every constant it reads lives in build.sh.

# ────────────────────────────────────────────────────────────────────────────
# the image -- root filesystem, verity tree, keys, signed UKI, stick
# ────────────────────────────────────────────────────────────────────────────
rootfs() {
  say "building read-only root"
  rm -rf root
  mkdir -p root/bin root/proc root/sys root/dev root/etc root/tmp root/lib
  cp busybox root/bin/
  # one binary, many names: busybox reads argv[0] to decide what to be.
  # names come from busybox itself, not our config list -- the two drift
  # (CONFIG_TEST1 is the applet named "["), and a missing applet makes
  # shell tests fail open rather than fail loud.
  local applets; applets=$(mktemp)
  ./busybox --list > "$applets" 2>/dev/null || {
    echo "FAIL: busybox --list unavailable (enable the busybox applet)" >&2; rm -f "$applets"; return 1; }
  [ -s "$applets" ] || { echo "FAIL: empty applet list" >&2; rm -f "$applets"; return 1; }
  while read -r a; do
    ln -sf busybox "root/bin/$a"
  done < "$applets"
  grep -qx '\[' "$applets" || { echo "FAIL: '[' applet missing -- shell tests would fail open" >&2; rm -f "$applets"; return 1; }
  rm -f "$applets"
  # every component is REQUIRED. these were `[ -f x ] && cp x` -- one missing
  # binary silently produced a smaller image that still passed every gate.
  # a build that ships less than it claims must fail, not shrink.
  local b
  for b in ii tlstunnel abduco cryptsetup wg; do
    [ -f "$b" ] || { echo "FAIL: $b not built -- run ./build.sh all" >&2; return 1; }
    cp "$b" "root/bin/$b"
  done
  # dropbear is a multi-call binary like busybox: one file, argv[0] chooses the
  # tool. the ssh server, client and keygen are three names for it.
  [ -f dropbearmulti ] || { echo "FAIL: dropbearmulti not built -- run ./build.sh all" >&2; return 1; }
  cp dropbearmulti root/bin/dropbearmulti
  local dbn
  for dbn in dropbear dbclient dropbearkey; do ln -sf dropbearmulti "root/bin/$dbn"; done

  # learn is cmdchamp: learn/ is a pinned copy of its repo (an ash script over
  # a plain-text corpus -- on a read-only root the filesystem IS the lookup
  # table, so it needs no shell data structures, which is what lets the one
  # shell be ash), and learn-xos/ is what only this system teaches. learntree
  # merges the two; the merged tree is what ships and what every gate reads.
  [ -x tutorial ]    || { echo "FAIL: tutorial missing or not executable" >&2; return 1; }
  learntree || return 1
  install -m 0755 learn-xos/learn root/bin/learn
  ln -sf learn root/bin/cmdchamp
  # the front door: the first-boot tutorial. it sources the corpus UI below, so
  # it ships beside learn and is greeted from /etc/shrc on the first shell.
  install -m 0755 tutorial root/bin/tutorial
  mkdir -p root/usr/share/learn
  # what the engine reads, and nothing of cmdchamp's own installers, tests or
  # its tools track (the stick's is the arsenal's school, on p3: xos-tools)
  local _l
  for _l in $LEARN_SHIP; do
    cp -R "$LEARN_TREE/$_l" root/usr/share/learn/ || { echo "FAIL: learn tree has no $_l" >&2; return 1; }
  done
  # the full operator narrative -- boot ledger, refusals, the arsenal, the verbs
  # -- shipped offline so a booted stranger can read what this machine is, not
  # only how each command works. the curriculum is the how; this is the why.
  mkdir -p root/usr/share/doc/xos
  cp README.md root/usr/share/doc/xos/README
  cp -R docs root/usr/share/doc/xos/

  # overlay carries the udhcpc script (without which dhcp silently configures
  # nothing) and the wordlist init turns the roothash into four spoken words.
  # the copy below was once a member of an && list; under `set -e` a failing
  # member of an && list does not abort, so a missing overlay produced a
  # quieter, more broken image instead of stopping. hence the explicit guard.
  [ -d overlay ] || { echo "FAIL: overlay/ missing" >&2; return 1; }
  cp -R overlay/. root/

  cp init root/init
  chmod +x root/init
  echo 'xos' > root/etc/hostname
  # without /etc/passwd, anything calling getpwuid() fails -- ii did exactly that
  # nobody: the uid learn drops to before it runs an answer. root is the only
  # human; this account owns nothing, logs in nowhere, and exists so that
  # plain file permissions -- not a denylist of command names -- are what
  # stand between a learner's typo and the encrypted state partition.
  printf 'root:x:0:0:root:/tmp/home:/bin/sh\nnobody:x:65534:65534:nobody:/:/bin/false\n' > root/etc/passwd
  printf 'root:x:0:\nnobody:x:65534:\n' > root/etc/group
  # ssh: the dir where a baked authorized_keys lives (verity-covered). empty by
  # default. set XOS_SSH_KEY=path/to/key.pub to bake a public key in here so
  # remote login works on first boot without any p3 -- baking it into the
  # verity-covered root means the key itself is attested, not just present.
  mkdir -p root/etc/dropbear
  if [ -n "${XOS_SSH_KEY:-}" ]; then
    [ -f "$XOS_SSH_KEY" ] || { echo "FAIL: XOS_SSH_KEY=$XOS_SSH_KEY not found" >&2; return 1; }
    # this file rides the verity root -- world-readable and attested. it MUST be
    # a public key. a fat-fingered private key here would bake a secret into the
    # signed image (G67 would then fail the build), so reject it now, at the one
    # site that knows the path, naming the file. KEYPAT is the same private-key
    # marker G11/G67 and the commit hook carry.
    if grep -qE "$KEYPAT" "$XOS_SSH_KEY"; then
      echo "FAIL: XOS_SSH_KEY=$XOS_SSH_KEY is a PRIVATE key -- bake the .pub, never the private half" >&2; return 1; fi
    grep -qE '^[^#]*(ssh-ed25519|ssh-rsa|ssh-dss|ecdsa-sha2-nistp[0-9]+|sk-ssh-ed25519@openssh\.com|sk-ecdsa-sha2-nistp[0-9]+@openssh\.com)[[:space:]]' "$XOS_SSH_KEY" \
      || { echo "FAIL: XOS_SSH_KEY=$XOS_SSH_KEY does not look like an ssh public key (no ssh-ed25519/ssh-rsa/ecdsa/sk- line)" >&2; return 1; }
    install -m 0600 "$XOS_SSH_KEY" root/etc/dropbear/authorized_keys
    # init concatenates this with the p3 key file. a baked key with no final
    # newline fused with the first p3 line into one unparseable key -- and
    # rejected BOTH, locking the image key out. the newline is part of the key.
    sed -i -e '$a\' root/etc/dropbear/authorized_keys
    echo "  baked $XOS_SSH_KEY -> etc/dropbear/authorized_keys"
  fi
  # sourced by every interactive ash (via $ENV). vi editing on by default --
  # the shell has emacs keys too and there is no busybox option to remove them,
  # but nothing here ever leaves vi, so it is vi-only in practice.
  #
  # scrub: flash rots in a drawer, and verity only checks blocks it READS -- a
  # stick can be half-dead and boot fine until the mission needs the bad half.
  # reading every covered byte forces the check now: a rotten block panics the
  # machine on the spot (that is the alarm working), a clean pass means every
  # byte still matches the signed hash tree. a function, not a binary: the
  # command surface (and the learn corpus that must cover it) stays fixed.
  # /etc/shrc ships from overlay/etc/shrc, copied in with the rest of the
  # overlay above. it was a quoted heredoc here until 2026-10-03; a shell file
  # of its own parses, shellchecks and diffs as one, and the gates that read a
  # build.sh function body by its closing brace no longer stop at a brace
  # inside the shrc text (the rootfs() range read ended 250 lines early, and
  # G64's /^clone() {/ matched the on-stick clone before the host one).
  [ -f root/etc/shrc ] || { echo "FAIL: overlay/etc/shrc did not land in root/etc" >&2; return 1; }
  [ -f root/etc/profile ] || { echo "FAIL: overlay/etc/profile did not land in root/etc -- an ssh login would get a bare shell" >&2; return 1; }
  # the OS substrate the carried tools assume a normal unix has: /etc/hosts
  # (localhost -- there was none), and the IANA service+protocol registries
  # (iana-etc) so getservbyname/getprotobyname resolve for tcpdump, socat,
  # whois, nmap and python. ship from overlay (in-tree, so the source
  # attestation covers them); refuse a build that dropped them.
  # os-release names the OS for the few tools (and a learn example) that read
  # it; the rest are the name registries getservbyname/getprotobyname and
  # localhost need. all inert in-tree text, so the source attestation covers them.
  local _ef
  for _ef in hosts services protocols os-release; do
    [ -f "root/etc/$_ef" ] || { echo "FAIL: overlay/etc/$_ef did not land in root/etc -- name lookups the tools need would fail" >&2; return 1; }
  done
  # root is read-only, so resolv.conf must live on the tmpfs udhcpc writes to
  ln -sf /tmp/resolv.conf root/etc/resolv.conf
  # same reason: cryptsetup takes lock files under /run/cryptsetup and refuses
  # to touch a device without them. /run points into the tmpfs init creates.
  ln -sf /tmp/run root/run
  # the legacy name for the same place. tools that hardcode /var/run/<x>.pid
  # (and a learn example) expect it; every modern distro ships it as this symlink.
  mkdir -p root/var
  ln -sf /run root/var/run
  # /lib is an EMPTY mountpoint, nothing more. the one dynamic thing xos carries
  # is the arsenal python, linked against /lib/ld-musl-x86_64.so.1; xexec/jail
  # mount that loader here at run time from the arsenal (the kernel ships
  # CONFIG_NAMESPACES=n, so it is a global mount, not a private one). the signed
  # image must carry NO loader -- that is the "no ld-musl" invariant init:dynamic-
  # loader-present and selftest assert -- so refuse a build that put a file here.
  if [ -n "$(ls -A root/lib 2>/dev/null)" ]; then
    echo "FAIL: root/lib is not empty -- the signed image must ship /lib as a bare mountpoint, never a loader (W^X / no-ld-musl invariant)" >&2; return 1; fi
  # squashfs-tools >= 4.6 reads SOURCE_DATE_EPOCH itself and clamps every
  # timestamp to it -- and hard-errors if you also pass -mkfs-time, which is
  # how this was caught. -processors 1 keeps block ordering deterministic.
  mksquashfs root rootfs.squashfs -noappend -no-xattrs -all-root -comp gzip -quiet -processors 1
  printf '  rootfs.squashfs: %d bytes (%d files)\n' "$(stat -c%s rootfs.squashfs)" "$(find root -type f -o -type l | wc -l)"
}

verity() {
  say "building verity hash tree"
  cp rootfs.squashfs xos.img
  local data blocks
  data=$(stat -c%s xos.img)
  if [ $((data % 4096)) -ne 0 ]; then
    data=$(( (data / 4096 + 1) * 4096 ))
    truncate -s "$data" xos.img
  fi
  blocks=$((data / 4096))

  # fixed salt AND fixed uuid: the image must be reproducible. a random salt
  # would change the root hash for identical content; a random uuid left the
  # root hash stable and still changed the image bytes on every single build.
  veritysetup format xos.img xos.img \
    --hash-offset="$data" --data-blocks="$blocks" --salt="$SALT" --uuid="$VUUID" > verity.info
  local rh
  rh=$(awk '/Root hash/{print $NF}' verity.info)
  [ ${#rh} -eq 64 ] || { echo "FAIL: no root hash from veritysetup" >&2; return 1; }
  echo "$rh" > verity.roothash

  # veritysetup writes a superblock AT the hash offset, so the hash tree
  # itself starts one block later -- pointing the table at $blocks lands on
  # the superblock and the root mount fails with no verity error at all.
  # xos.test is DEBUG scaffolding, and the cmdline lives INSIDE the UKI
  # signature -- so it must never ship in a production image. selftest.sh
  # rebuilds a test-flavoured UKI for its own runs.
  local testflag=""
  [ "${XOS_TEST:-0}" = 1 ] && testflag=" xos.test xos.teststate xos.testwg"
  # the root is named by PARTUUID, not /dev/vda: on a real machine the stick is
  # /dev/sda|sdb, and dm-init resolves PARTUUID= via early_lookup_bdev. one
  # cmdline, inside one signature, boots qemu and metal alike.
  #
  # dm-mod.waitfor polls (5ms) until the device exists -- usb enumeration takes
  # a second or two, and without this dm-init tries exactly once and the root
  # never appears (a silent hang rootwait cannot fix). there is NO timeout knob
  # in the kernel: an unsupported controller hangs at "waiting for device", visibly.
  #
  # console: serial LAST so it owns /dev/console (harness scrapes serial, output
  # stays byte-identical); tty0 first mirrors printk to a real screen.
  #
  # default dm-verity refuses only the bad block and lets boot continue if
  # nothing essential needed it. panic_on_corruption makes ANY corruption
  # anywhere fatal -- the machine refuses to run at all, which is the point.
  #
  # random.trust_cpu=1: nothing persists here, so the entropy pool starts empty
  # on every boot with no seed file to carry across. the kernel already defaults this
  # to true and dropped the Kconfig symbol, so pinning it on the signed cmdline
  # is how it stays true across a kernel bump. the kernel always MIXES rdrand
  # rather than using it alone -- a backdoored instruction cannot dictate the
  # output, only fail to contribute.
  #
  # oops=panic + panic=0: any oops becomes a fatal, non-recoverable halt (no
  # boot-and-limp), and the halt stays on screen. this said halt and set
  # panic=-1, which is restart at once: a stick with one bad block read late
  # rebooted mid-session with nothing said, and one bad at boot looped, its
  # "dm-verity device corrupted" (docs/refusals.md) gone before it was read. page_alloc.shuffle=1 activates SHUFFLE_PAGE_ALLOCATOR. the
  # rest of the hardening is compiled in (lockdown, kstack offset, slab), which
  # is stronger than a cmdline flag -- there is no runtime knob left to flip.
  # console=ttyS0,19200: a hardware serial terminal (a vt320 on a com port) tops
  # out at 19200 baud and receives garbage above it, so the early-boot kernel
  # console speaks at a rate it can render. init sets usb-serial lines to match.
  local dev="PARTUUID=$PU_ROOT"
  printf 'dm-mod.waitfor=%s dm-mod.create="vroot,,,ro,0 %d verity 1 %s %s 4096 4096 %d %d sha256 %s %s 1 panic_on_corruption" root=/dev/dm-0 ro rootfstype=squashfs rootwait init=/init oops=panic panic=0 page_alloc.shuffle=1 random.trust_cpu=1 xos.epoch=%s console=tty0 console=ttyS0,19200%s\n' \
    "$dev" "$((blocks * 8))" "$dev" "$dev" "$blocks" "$((blocks + 1))" "$rh" "$SALT" "$SOURCE_DATE_EPOCH" "$testflag" > cmdline.txt

  printf '  xos.img: %d bytes  root hash: %s
' "$(stat -c%s xos.img)" "$rh"
}

# learntree -- cmdchamp's tree (learn/) with this system's own merged in
# (learn-xos/), written whole to .learn and swapped in at the end. the merge
# is additive and loud: a card fragment goes after the cards of the level it
# names, which must exist; a mission is added or replaces cmdchamp's of that
# name (xos plays the version written for it); a page in ref/ may only add a
# command cmdchamp has no page for, one in ref-over/ must replace one (the
# applet here is a smaller tool of the same name); skip and rekeys rows join
# cmdchamp's.
# learn-xos/drop names cmdchamp cards the stick cannot run (LEVEL then the
# card's first answer, exactly); each must match one card, or the row is stale.
# card keys are level/index#template and the engine re-homes a moved index by
# template, so a progress file from the old learn finds its cards again.
learntree() {
  local t="$LEARN_TREE" f n
  [ -f learn/learn ] && [ -d learn-xos/levels ] \
    || { echo "FAIL: learntree needs learn/ (cmdchamp) and learn-xos/" >&2; return 1; }
  rm -rf "$t.new" && mkdir -p "$t.new" && cp -R learn/. "$t.new/" || return 1
  grep -v '^[[:space:]]*\(#\|$\)' learn-xos/drop | while read -r n f; do
    [ -f "$t.new/levels/$n" ] || { echo "FAIL: learn-xos/drop: $n names no cmdchamp level" >&2; exit 1; }
    awk -v a="a: $f" 'BEGIN { RS = "\n---\n"; ORS = "" }
      { sub(/\n+$/, ""); k = 0; m = split($0, l, "\n"); for (i = 1; i <= m; i++) if (l[i] ~ /^a: /) { k = (l[i] == a); break } }
      NR > 1 && k { hit++; next }
      { printf "%s%s", (out++ ? "\n---\n" : ""), $0 }
      END { print "\n"; exit hit != 1 }' "$t.new/levels/$n" > "$t.new/.drop" \
      || { echo "FAIL: learn-xos/drop: no one card in $n answers $f" >&2; exit 1; }
    mv "$t.new/.drop" "$t.new/levels/$n"
  done || return 1
  for f in learn-xos/levels/*; do
    n=${f##*/}
    [ -f "$t.new/levels/$n" ] || { echo "FAIL: learn-xos/levels/$n names no cmdchamp level" >&2; return 1; }
    # a level file that ends without a newline would weld its last line to ---
    [ -z "$(tail -c1 "$t.new/levels/$n")" ] || echo >> "$t.new/levels/$n"
    cat "$f" >> "$t.new/levels/$n"
  done
  cp learn-xos/scenarios/* "$t.new/scenarios/" || return 1
  for f in learn-xos/ref/*; do
    [ ! -e "$t.new/ref/${f##*/}" ] || { echo "FAIL: learn-xos/ref/${f##*/} would replace cmdchamp's page" >&2; return 1; }
    cp "$f" "$t.new/ref/" || return 1
  done
  for f in learn-xos/ref-over/*; do
    [ -e "$t.new/ref/${f##*/}" ] || { echo "FAIL: learn-xos/ref-over/${f##*/} replaces no cmdchamp page -- it belongs in learn-xos/ref" >&2; return 1; }
    cp "$f" "$t.new/ref/" || return 1
  done
  # skip rows join cmdchamp's, less any of its rows for a flag an xos card
  # teaches (cmdchamp retires netstat -a for ss -a; xos has no ss)
  sed -n 's/^teach: \{0,1\}//p' learn-xos/levels/* learn-xos/scenarios/* \
    | awk '{ for (i = 2; i <= NF; i++) print $1, $i }' | sort -u > "$t.new/.xos-taught"
  awk 'NR == FNR { t[$0] = 1; next } /^[^#]/ && (($1 " " $2) in t) { next } { print }' \
    "$t.new/.xos-taught" "$t.new/skip" > "$t.new/.skip" || return 1
  { cat "$t.new/.skip"; echo; cat learn-xos/skip; } > "$t.new/skip" || return 1
  # a reworded xos card carries its review history over like cmdchamp's do
  cat learn-xos/rekeys >> "$t.new/rekeys" || return 1
  rm -f "$t.new/.skip" "$t.new/.xos-taught"
  cp learn-xos/verbs learn-xos/builtins "$t.new/" && cp -R learn-xos/tools "$t.new/xos-tools" || return 1
  # `learn version`: cmdchamp's release and the commit learn/ is pinned at, read
  # from committed text only, so the image's bytes still follow from the source
  local v up
  v=$(sed -n 's/^pkgver=//p' learn/PKGBUILD)
  up=$(git log --format='%b' -1 --grep='^git-subtree-dir: learn$' 2>/dev/null | sed -n 's/^git-subtree-split: \(.\{7\}\).*/\1/p')
  echo "${v:-unknown}${up:+-g$up}-xos" > "$t.new/VERSION"
  rm -rf "$t" && mv "$t.new" "$t"
}
