# xos

an operating system that lives on a usb stick and can prove it hasn't been
altered. plug it in, boot it, and the machine's own disks are never touched --
xos ships no driver that can see them. pull the stick and nothing remains.

every block of the root is covered by a hash tree. the root hash rides the
kernel cmdline, the cmdline rides inside a signed boot image, and the firmware
won't run that image unless it's signed by a key you hold. change one byte and
the kernel refuses the read.

carry it to a machine you don't own or don't trust and work from a base you
can prove clean, instead of trusting whatever is on its disk.

## see it first

    ./build.sh try

no stick, nothing of yours at stake. it builds this source in a throwaway
clone, signs it with a key nobody holds, and boots the real chain in qemu --
secure boot on, the signed image, the verity root. at the prompt run
`tutorial`, then `cmdchamp`. `./build.sh deps` names any build tool missing.

then try to break it: `./selftest.sh` attacks its own image -- a flipped root
byte, an unsigned or tampered kernel, a revoked image -- and every attack has
to be refused.

## build a stick

first time? `docs/first-stick.md` is the whole path in order, every command
spelled out and every term explained where it first appears.

    ./build.sh flash          # build as you, sudo only for the write
    ./build.sh install        # same, but you handle root yourself
    ./build.sh all            # build only
    ./build.sh boot           # boot the real chain in qemu
    ./selftest.sh             # every tamper must be refused

`flash` lists removable disks only, makes you type the disk's model back
before it writes, and reads every byte back. name the disk --
`./build.sh flash /dev/sdX` -- when more than one is attached. `./build.sh`
with no argument lists every command.

## the stick

    p1 ESP     signed boot image + your public keys
    p2         verity root -- read-only, the fort
    p3 rest    LUKS2 + hmac-sha256, encrypted state (opt-in)

an update rewrites p1 and p2 and never touches p3. the banner prints four
words derived from the root hash -- write them on the stick: a swapped stick
speaks different words, a tampered one doesn't boot at all.

## on the stick

- `tutorial` -- three pages: where you are and what to run next
- `cmdchamp` -- the shell, taught by running what you type in a sandbox:
  [cmdchamp](https://github.com/mellen9999/cmdchamp) with xos's own cards in (`learn` works too)
- `cmdchamp c` -- c, from `main` to a shell of your own
- `help` -- the commands; `help <alarm>` says what an alarm means and what to do
- `cmdchamp tools` -- the carried field toolkit, once it is laid down on p3

## where to look next

| to | read |
|---|---|
| build your first stick, step by step | `docs/first-stick.md` |
| build on a distro that is not arch | `docs/building.md` |
| enroll keys, revoke an old image | `docs/secure-boot.md` |
| decide whether to trust it | `docs/verifying.md`, `docs/attestation.md` |
| know what it defends and what it does not | `docs/threat-model.md`, `docs/hardening.md` |
| understand an alarm or a refused build | `docs/refusals.md` |
| update the pins and rebuild | `docs/updating.md` |
| reach it over wireguard and ssh | `docs/remote-access.md` |
| drive a real vt320 or wyse | `docs/serial-terminal.md` |
| cmdchamp, its commands and the c track | `docs/cmdchamp.md` |
| the field toolkit and what to carry | `docs/arsenal.md`, `docs/carrier.md` |
| where every part comes from | `SOURCES.md` |

the docs ship on the stick too, under `/usr/share/doc/xos`.

## limits

- not a general distro: no package manager, no compiler in the signed image
- needs uefi firmware that lets you enroll your own secure boot keys
- no wifi: wired, usb-ethernet or a phone tether
- ipv4 only, on purpose: the stick dials out and opens no port on the
  network it is plugged into
- replacing a machine's platform key removes its vendor keys -- another os
  that relied on them stops booting. only on hardware you own
- a signature says who built it, never that they are honest; a reproducible
  build says the bytes match the source, never that the source is safe

## license

gplv3 for the scripts, configs and recipes here -- see `LICENSE`. a built image
is an aggregate: linux, busybox and the rest stay under their own terms, named
in `SOURCES.md`.
