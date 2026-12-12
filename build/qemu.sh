#!/bin/bash
# build/qemu.sh -- boot the signed image in qemu
# a module of build.sh: sourced by it, never run. it defines functions and
# nothing else; every constant it reads lives in build.sh.

# ────────────────────────────────────────────────────────────────────────────
# qemu -- the development rig; the stick is the product
# ────────────────────────────────────────────────────────────────────────────
# boot the WHOLE partitioned stick under qemu -- the exact bytes that get dd'd
# to a real disk. OVMF finds BOOTX64.EFI on the stick's own ESP (p1); root is
# resolved by PARTUUID from p2, identically to real hardware. no more fat:esp.
# both boots are the same firmware and the same stick; only the way the disk is
# attached differs, so that is the only thing either one spells out.
qboot() { # $@ -- how to attach the disk
  [ -f ovmf-vars.fd ] || { echo "FAIL: run ./build.sh uki first" >&2; return 1; }
  [ -f stick.img ] || stick || return 1
  qemu-system-x86_64 -machine q35,smm=on -m 256 \
    -global driver=cfi.pflash01,property=secure,value=on \
    -drive if=pflash,format=raw,unit=0,readonly=on,file="$OVMF_CODE" \
    -drive if=pflash,format=raw,unit=1,file=ovmf-vars.fd \
    "$@" \
    -nic user,model=virtio-net-pci \
    -nographic -no-reboot
}

boot() {
  qboot -drive file="${1:-stick.img}",if=virtio,format=raw,readonly=on
}

# same, but attach the stick as an emulated USB mass-storage device on xHCI --
# exercises the real boot path (usb enumeration, dm-mod.waitfor polling, the
# removable-media \EFI\BOOT\BOOTX64.EFI fallback) without any hardware.
bootusb() {
  qboot -device qemu-xhci,id=xhci \
    -drive if=none,id=stick,format=raw,readonly=on,file="${1:-stick.img}" \
    -device usb-storage,bus=xhci.0,drive=stick
}

# try -- a look at xos with nothing of yours at stake: no stick, no key you
# will ever hold, no firmware touched. until this existed the first thing a
# stranger could SEE cost a build, a keyset, a passphrase and a flashed stick,
# which is a lot to ask of someone still deciding whether to believe any of it.
#
# it builds a clone of committed HEAD in the cache -- never this tree -- so the
# keyset here, if there is one, is not opened, not read and not replaced: the
# clone mints its own and seals it under a random passphrase kept beside it
# (kept, so a second look reuses the build; it guards a key nobody enrols).
# every gate still runs in the clone, and what boots is the real chain: secure
# boot on, the signed image, the verity root. tryproof (ci) reads this body and
# refuses a version that could reach a key path, a disk verb or a device.
try() {
  local t="${XDG_CACHE_HOME:-$HOME/.cache}/xos-try" pass
  say "try  -- a look, not the fort: a throwaway key, emulated firmware, no stick"
  git rev-parse --git-dir >/dev/null 2>&1 \
    || { echo "FAIL: try builds a clone of this tree, so it needs the git checkout (not a tarball)" >&2; return 1; }
  [ -z "$(git status --porcelain --untracked-files=no 2>/dev/null)" ] \
    || echo "  note: uncommitted changes are not in this look -- it builds committed HEAD" >&2
  mkdir -p "$t" && chmod 700 "$t" || { echo "FAIL: cannot create $t" >&2; return 1; }
  if [ -d "$t/tree/.git" ]; then
    git -C "$t/tree" fetch -q "$PWD" HEAD && git -C "$t/tree" reset -q --hard FETCH_HEAD \
      || { echo "FAIL: could not refresh the clone -- remove $t and run try again" >&2; return 1; }
  else
    git clone -q "$PWD" "$t/tree" || { echo "FAIL: could not clone this tree into $t" >&2; return 1; }
  fi
  [ -s "$t/pass" ] || ( umask 077; head -c24 /dev/urandom | base64 > "$t/pass" ) \
    || { echo "FAIL: cannot draw a throwaway passphrase" >&2; return 1; }
  pass=$(cat "$t/pass"); [ -n "$pass" ] || { echo "FAIL: $t/pass is empty -- remove $t and run try again" >&2; return 1; }
  echo "  building in $t/tree  (the first look compiles a kernel; later ones are quick)"
  ( cd "$t/tree" && XOS_KEYPASS="$pass" ./build.sh all ) \
    || { echo "FAIL: the look did not build -- the lines above say where; ./build.sh deps names anything missing" >&2; return 1; }
  printf '\n  \033[1mbooting.\033[0m the chain is the real one: the firmware checks the image, the kernel checks every block.\n'
  printf '  it is not the fort: this key is minutes old and nobody holds it, and the firmware is emulated.\n'
  printf '  inside: \033[1mtutorial\033[0m, then \033[1mlearn\033[0m.   to leave: \033[1mpoweroff\033[0m  (or ctrl-a, then x)\n\n'
  ( cd "$t/tree" && ./build.sh boot )
}
