# xos

an operating system that lives on a usb stick and can prove it hasn't been
altered. plug it in, boot it, and the machine's own disks are never touched --
xos ships no driver that can see them. pull the stick and nothing remains.

every block of the root is covered by a hash tree. the root hash rides the
kernel cmdline, the cmdline rides inside a signed boot image, and the firmware
won't run that image unless it's signed by a key you hold. change one byte and
the kernel refuses the read -- it never reports the tamper after the fact.

carry it and boot it on a machine you don't own or don't trust -- a client's, a
borrowed one, one that may already be compromised -- and work from a base you can
prove clean instead of trusting whatever OS is on the disk. the host is borrowed
compute: its disks never enumerate, and pulling the stick leaves nothing behind.

## see it first

    ./build.sh try

one command, no stick, nothing of yours at stake. it builds this source in a
throwaway clone, signs it with a key nobody holds, and boots the real chain in
qemu -- secure boot on, the signed image, the verity root. you land at the
prompt: `tutorial`, then `learn`. it needs the build tools and qemu
(`./build.sh deps` names anything missing). a look, not the fort -- the fort is
a stick, and a key you hold.

then try to break it. `./selftest.sh` attacks its own image, and every attack
has to be refused:

    A1  flip one byte in the root filesystem -- boot must refuse
      PASS  verity panicked the kernel on one flipped bit
    A3  unsigned UKI -- firmware must refuse it
      PASS  firmware rejected the unsigned image
    A4  tamper the signed UKI -- signature must break
      PASS  one flipped bit invalidates the signature
      PASS  firmware refused the tampered image
    A7  flip a byte in the verity HASH TREE -- boot must refuse
      PASS  hash-tree corruption panicked the kernel
    A11  a superseded but validly-signed image must be refused
      PASS  firmware refused the revoked image

every round reads like those. and what this source builds is not a matter of
taking the author's word: each push is rebuilt from nothing on a machine the
author does not run, and compared byte for byte with the pinned digest. the log
is public -- https://github.com/mellen9999/xos/actions/workflows/witness.yml --
and the command is the one you can run yourself: `./build.sh crepro`, docker only.

## where to start

this file is long because it documents the whole thing. you do not read it in
order. by what you came to do:

- **just look at it** -- `./build.sh try`, above: no stick, no key
- **build a stick, first time** -- `docs/first-stick.md`, every step spelled out
- **just build it** -- the quickstart below
- **learn the shell on it** -- boot it, run `tutorial`, then `learn` (the *learn* section)
- **decide whether to trust it** -- *checking it yourself*, then `docs/attestation.md`
- **know what it does and does not defend** -- `docs/threat-model.md`
- **carry the field toolkit** -- *the arsenal* and *carrying it*

## quickstart

never done this before? `docs/first-stick.md` is the whole path in order --
clone, build, write the stick, enroll the key, boot, reach it from elsewhere --
with every command spelled out and every term explained where it first appears.

    ./build.sh try            # a look first: throwaway build, booted in qemu, no stick
    ./build.sh flash          # newbie one-word: build as you, sudo only the flash
    ./build.sh install        # same, but you handle root yourself
    ./build.sh all            # build only
    ./selftest.sh             # adversarial self-test: every tamper must be refused
    ./build.sh boot           # boot the real chain in qemu
    ./build.sh bootusb        # same, through emulated usb

`flash` is the whole thing in one word: plug in only the target stick, run it as
**yourself** (not root), and it builds a signed image, then escalates *just* the
device write under sudo -- so the build never runs as root. it asks twice by
design: your signing passphrase (to sign the image) and your login password
(sudo, to write the disk). `install` does the same build-and-flash but leaves
root to you (run it under sudo, which builds as root too).

both list **removable** disks only, make you type the disk's model back before
they write, read every byte back with direct i/o, and offer to add the encrypted
state partition. name the disk -- `./build.sh flash /dev/sdX` -- when more than
one is attached.

    ./build.sh usb /dev/sdX       write a stick (install wraps this)
    ./build.sh addstate /dev/sdX  add the encrypted state partition
    ./build.sh clone SRC DST     copy a whole xos stick, p3 and all, to a spare
    ./build.sh revoke IMAGE       retire a superseded image
    ./build.sh vouch              check every commit is signed by the pinned key
    ./build.sh repro              rebuild a clean clone, compare to the pin
    ./build.sh crepro             the same, inside the pinned toolchain (docker)
    ./build.sh reseal             change the signing-key passphrase
    ./build.sh sign EFI          db-sign a second os's efi (see docs/carrier.md)

## the chain

    firmware (secure boot, your enrolled keys)
      verifies -> signed UKI  (kernel + cmdline in one signed PE)
                    carries -> verity root hash + the root's PARTUUID
                                 covers -> every block of a read-only squashfs

one key at the top, complete coverage at the bottom.

a signature says who signed an image, never when -- so an old release stays
bootable forever unless something says otherwise. `revoked` is that something: the
authenticode digest of every image that must never boot again. `revoke` reads the
digest sbsign actually signed out of the one field that holds it and demands its own
match, so an image can't revoke itself by planting a digest in its own unsigned space.

`./build.sh dbx` writes it two ways -- the qemu varstore for the self-test, and
`/xos-keys/dbx.auth` on the stick, the form real firmware takes. enroll it in setup
mode with the keys, **before** `PK.der` (enrolling PK turns enforcement on); firmware
then refuses the old image exactly where it refuses an unsigned one. adding a
revocation to a machine already enforcing means re-entering setup mode -- the shipped
`dbx.auth` carries no KEK signature, and user mode accepts only signed updates.
entries are permanent.

## the stick

    p1 ESP 64 MiB   signed UKI + your public keys
    p2      8 MiB   verity root -- the fort. fixed, never sized to the image
    p3     rest     LUKS2 + hmac-sha256, encrypted state

those sectors are identical in every version there will ever be -- which is what
makes an update an update: `./build.sh install /dev/sdX` over a stick you already
use rewrites p1 and p2, stops exactly where p3 begins, and restores p3's partition
entry. it refuses to write at all if it finds anything of yours inside the region
the image covers.

boot from your firmware's boot menu. the root is named by PARTUUID, never
`/dev/sda`, and the kernel waits for that partition -- the same signed image boots
whether the stick enumerates first or third.

the banner prints four words derived from the root hash: `this image is: cobra
drifter payday willow`. write them on the stick. a swapped or superseded stick
speaks different words; a tampered one doesn't speak at all. 32 bits -- enough to
tell your own images apart, not a substitute for the signature.

p3 is opt-in. decline it and nothing survives a reboot; `xos.nostate` makes a
stick that never even looks for one.

## remote access

off by default, switchable on only from the encrypted partition -- an attacker
holding the stick can't see it exists.

the model is dial-OUT. xos connects over wireguard to a machine you control --
its peer -- and the ssh server binds the wireguard address alone. xos never opens
a port on the network it's plugged into: a port scan from that LAN finds nothing.
you reach xos by sshing back down the tunnel.

no wifi driver ships -- a wifi chip needs a firmware blob, and a blob in the image
is a build failure. the host's own wired port works if it is intel (`e1000e`) or
realtek (`r8169`) -- the two onboard NICs that need no blob. anything else, use usb:
an android tether or a usb-ethernet dongle both enumerate as a wired NIC over xhci
and need no firmware. `udhcpc` runs on whatever link comes up, keeps the lease
renewed for as long as the stick is up, and says as little as a dhcp client can:
no hostname, no vendor string (busybox would otherwise announce `udhcp <version>`
in every request). what remains is the shape of the request itself -- a linux
client asking for an address -- which no dhcp client can hide.

enable it with two files at the root of p3 (mounts at `/tmp/home`); a complete
worked example, both sides, is step 8 of `docs/first-stick.md`:

    wg0.conf          your private key, the peer's public key + endpoint, Address =
    authorized_keys   the peer's public ssh key -- or bake it into the image
                      with XOS_SSH_KEY=peer.pub ./build.sh all

next unlock, init brings up `wg0`, generates the ssh host key on p3 if absent, and
starts dropbear bound to the tunnel. auth events land in `/tmp/ssh.log` (tmpfs,
gone at reboot). pubkey only -- password auth is compiled out, xos is single-user
root. an ssh login gets the console's shell -- vi mode, the prompt, history, the
verbs -- through `/etc/profile`.

wireguard roams, so a changed ip resumes rather than resets, and abduco keeps the
session alive: ssh back in, `abduco -a work`, into what was running.
`dropbearkey`, `dbclient` and `wg` ship for driving it by hand.

## serial terminal

xos drives a real hardware terminal -- a vt420 or vt320 on the desk, a wyse, a
televideo -- as a first-class console. plug it into a com port, or into a
usb-serial adapter (ftdi, cp210x, ch341, pl2303, or a cdc-acm device); both
enumerate without a firmware blob. **plug the adapter in before booting.**

each serial line gets its own supervised login shell at **19200 8N1,
xon/xoff**. before every login the line asks the terminal what it is and how
big its screen is, so a vt420 set to 132 columns and 48 lines is a vt420 at
48x132 with nothing to configure. a terminal that does not answer -- one in a
wyse or televideo mode of its own, an adm-3a -- gets `TERM=vt320` at 80x24
until you tell it otherwise with `term`. a line that says back what it is
sent -- a modem, a router's console cable -- is no terminal: it gets no login,
and `microcom` can talk to it. the kernel's early-boot console
speaks 19200 too, so a com-wired terminal is legible from the first message.
the fbcon virtual terminals stay `TERM=linux`.

set the terminal up once, in its own setup menu:

| | vt420, vt320, vt220 | wyse 520, 60, 160 | televideo 950, 955 |
|---|---|---|---|
| mode | vt400 (or vt300), **7-bit controls** | personality **vt420** (or vt220) | its ansi / vt100 mode |
| line | 19200, 8 bits, no parity, 1 stop | same | same |
| flow | xon/xoff, local echo off | same | same |

7-bit controls matter: in 8-bit mode the arrow keys send a byte the shell does
not read. a vt's own mode matters on a wyse or televideo: their native modes
draw fine for `learn` and the ncurses tools, but `vi`, the line editor and
`irc` speak ansi only.

`term` at the prompt says what the line is now and how to change it:

    term                 what this line is: TERM, size, speed
    term vt420 48x132    this is a vt420 with a 48x132 screen
    term wy60            this is a wyse 60 in its own mode
    term baud 38400      run the line at 38400 (set the terminal to it first)
    term ask             forget all that and ask the terminal again

what you say is kept per line in your home: across boots when p3 is unlocked,
for this boot when it is not. a vt420, vt520 or wyse 520 takes 38400 and
redraws twice as fast; a vt320 garbles above 19200, which is why that is the
default. on a dec keyboard with no esc key (the lk201 and lk401), `^[` is esc.
xon/xoff is the terminal's way to say wait while it catches up, and xos locks
it on for a serial line: no program run there can turn it off. so `^S`
freezes the screen and `^Q` brings it back -- if a screen stops answering,
press `^Q`. (`stty lock` lifts the lock until the next login.)
the signed cmdline can pin a name or speed for every boot: `xos.term=vt220`,
`xos.baud=9600`.

nothing on screen assumes more than the terminal has. what learn draws on each
terminal comes from that terminal's terminfo entry: colour where it has the
eight, bold, underline and reverse on a monochrome vt, and on a terminal that
reads no ansi escape -- a vt52, a wyse 60 in its own mode, an adm-3a -- plain
text, the marks in a question becoming the quotes and backticks you would have
typed. the banner and `learn` degrade to ascii on a terminal that reports no
utf-8.

## secure boot

`./build.sh all` generates a platform key (PK), key-exchange key (KEK) and
signing key (db) under `keys/`; the public halves land on the stick under
`/xos-keys/`. the private halves are encrypted with a passphrase it asks for, and
every later build asks again. `keys/` is gitignored.

1. in firmware setup, clear the existing keys / enter setup mode
2. enroll `db.der`, `KEK.der` and (if present) `dbx.auth`, then `PK.der` last --
   enrolling the PK exits setup mode and turns enforcement on

no shim and no MOK: you hold the only key, on purpose.

**danger.** replacing the platform key removes the vendor chain. any other OS on
that machine that relied on the factory keys -- Windows especially -- stops booting
until you restore them, and a few laptops have bricked on non-factory PKs. only do
this on hardware you own and can reflash.

## reproducible

the same source produces the same bytes. `image.sha256` commits the digest this
tree builds, so the signature attests to source you can read. `./build.sh repro`
checks it: a clean clone of HEAD, built and compared to the pin.

a different toolchain yields different bytes for innocent reasons, and a version
string only *describes* one -- so the toolchain is pinned by content.
`repro/Dockerfile` fixes a base image by digest and points pacman at a frozen Arch
archive day; `./build.sh crepro` builds a clean clone inside it and reproduces the
exact `image.sha256` bytes anywhere, needing only docker -- no signing key, no
matching host. off the pinned toolchain the gate records a fingerprint and skips
with a note rather than failing. the pin itself is taken in the container
(`./build.sh cpin`), and its committed bytes match an independent full-Arch host
build -- so the source reproduces across environments, not just one box.

the repo holds recipes, never artifacts: the pre-commit hook refuses any staged
file whose magic says ELF, PE or squashfs, and `build.sh` points `core.hooksPath`
at `githooks/` every run, so a fresh clone is walled from its first build.
`./build.sh ci` is the buildless gate tier -- shellcheck, every first-party script
parsed, the learn authoring ledger, and a check that `repro/Dockerfile` still pins
its base by digest and packages to a frozen archive day -- no key, no image build,
so a runner or a pre-push hook can run it on every push (`XOS_NOVERIFY=1` overrides
for a WIP branch). the building gates and the qemu self-test stay a deliberate
`./build.sh gates` / `./selftest.sh`.

## keeping it current

xos never updates itself -- an immutable signed image can't, and shouldn't; that
is the point. you decide when. one command shows what is behind, and changes
nothing:

    ./build.sh outdated    # only looks -- no key, no build, never touches a stick

it reads every pinned version, checks it against that project's own upstream, and
prints the ones behind with the exact line to fix each. to take an update:

    ./build.sh bump kernel 6.18.54   # edits one version number for you
    ./build.sh all                   # rebuild -- re-checks the maintainer signature
    ./build.sh pin                   # only if `all` stopped at G13: the new image needs a new pin
    ./build.sh install /dev/sdX      # flash the new stick

if the rebuild stops on a signature or hash that does not match, that version is
not trusted -- do not ship it (put the old number back the same way). nothing
changes until you run these.

one pin goes stale with no upstream release at all: the **clock floor**, the build
date the stick refuses to run its clock behind. it may be at most 90 days old --
past that every build fails G30, on purpose. `outdated` lists it with the days
left and calls it DUE from day 60:

    ./build.sh bump epoch            # the floor moves to today; then all, pin, flash

    ./build.sh bump all              # or: the floor if due, plus every pin that is
                                     # behind and whose maintainer signature verifies

## checking it yourself

none of this asks you to trust whoever built the stick. five rungs, cheapest
first:

    ./build.sh vouch       git + ssh-keygen -- whose source this is
    ./build.sh verify_log  the attestation chain, in a second, no docker
    ./build.sh ci          reads the tree -- no key, no build, no network, no root
    ./build.sh verify      docker+git+gpg -- signed claim, then a rebuild that must match
    ./selftest.sh          your own keyset, qemu -- every tamper must be refused

reproducibility (above) proves the bytes match the source; it has no opinion about
*whose* source it is -- whoever takes the publishing account can push a tree that
reproduces perfectly. `vouch` is the other half: every commit since the epoch carries
an ssh signature from one key, pinned by fingerprint in `build.sh` and by public key
in `signers`, and G52 checks it on every gate run. run it first -- it is the cheapest
rung and the only one that answers *who*.

by hand, if you would rather not have `build.sh` vouch for `build.sh`:

    git -c gpg.ssh.allowedSignersFile=signers verify-commit HEAD
    git -c gpg.ssh.allowedSignersFile=signers log --format='%G? %h' | grep -v '^G '

the fingerprint `vouch` prints is worth something only against a copy you did
not get from this clone. what it buys and what it does not is in `SOURCES.md`,
"this tree's own commits".

`vouch` covers every commit; `attest/` covers each *release* -- one signed manifest
per release, chained so rewriting any entry breaks every link after it. `./build.sh
verify` checks the whole thing end to end:

```sh
git clone https://github.com/mellen9999/xos && cd xos
./build.sh verify
```

docker, git and gpg -- no signing key, qemu, root, KVM, Arch or host toolchain. it
walks the chain, checks every manifest against a release key pinned in `build.sh`,
re-derives each digest for that commit, then rebuilds it in the pinned container and
compares all four artifact digests. the rebuild takes **20-40 minutes** and pulls
~1 GB the first time -- it is compiling a kernel. `verify_log` and `verify_sigs` do
the first two steps alone, in a second, without docker.

each release announcement carries the chain **head**. pin it and a history
rewritten for you alone stops working:

```sh
XOS_EXPECT_HEAD=<the 64-hex head printed in the announcement you were sent> ./build.sh verify
```

building on a distro that is not arch: `docs/building.md`. `verify` and
`crepro` never were arch-bound -- they run everything in the container -- so
only the qemu lab and a local signing build need the host toolchain.

`docs/attestation.md` says what this defends against and, at the same length,
what it does not: a stolen key can still append honest-looking entries, a split
view shown to exactly one person is not covered, and a tree that reproduces
perfectly can still be malicious. reading the source is still your job.

`selftest.sh` generates its own keys and boots the real chain in a vm before
attacking it, so it proves the chain without trusting the keys that ship. the
signed-image gates in between are `./build.sh gates`.

## what the build enforces

the build fails, loudly, on any of these. `install` and `usb` run every one
before a byte is written.

- **binaries** -- dynamically linked, non-PIE, executable stack, built without
  the stack protector, setuid, world-writable, or undeclared by `manifest`
- **kernel** -- a module loader, a missing hardening option, a forbidden one, a
  firmware blob, or a driver that could bind sata, nvme or mmc
- **the chain** -- a root hash disagreeing with the filesystem, a cmdline missing
  its hardening params, a stick whose partitions don't match the built artifacts,
  a plaintext signing key on disk, an image listed in `revoked`
- **sources** -- a tarball whose digest misses `sources.sha256`, or (with gpg) one
  missing its maintainer's committed signature and pinned fingerprint, or one
  signed by an expired or revoked key. gpg prints "valid signature" for a dead key
  exactly as for a live one, and expiry is the only thing that stops a leaked key
  signing forever -- so the fingerprint match alone isn't enough. revocation is
  never waivable. lvm2 alone signs with a key it let expire (2022-06-09, still not
  extended anywhere); that waiver is named in `fetch()`, printed yellow every
  build, its fingerprint and digest pinned as ever
- **reproducibility** -- image, filesystem or verity hash off `image.sha256` on the
  pinned toolchain
- **provenance** -- a commit since `SIGN_EPOCH` not signed by the key pinned in
  `build.sh` and `signers`, a second or swapped key in `signers`, or a history
  rewritten so the epoch is no longer an ancestor of HEAD. the pre-push hook
  refuses to publish one; G52 refuses to call a build green with one
- **the shell** -- a second shell parser, a `/bin/sh` that is not busybox ash, or a
  first-party script the shipped ash cannot parse
- **the corpus** -- a shipped command with no `learn` entry or the reverse, a
  question whose answer is not in the reference it cites, a lesson using a command
  no earlier lesson introduced, a documented flag neither taught nor retired in
  `learn/skip`, a reference page out of sync with the binary's own `--help`

the self-test then boots the real chain in a vm and expects every attack to fail:
a flipped root byte, a flipped hash-tree byte, an unsigned kernel, a tampered
signature, a revoked image, a cert outside the trust store -- over both virtio and
emulated usb.

## hardening

who this defends against, what it protects, and where it deliberately gives up is
in `docs/threat-model.md` -- every item below is measured against it.

the kernel is built from `tinyconfig` up, so nothing is on that wasn't asked for.
on: KASLR, stack protector, page-table isolation, the full spectre/meltdown set,
hardened usercopy, slab freelist randomization + hardening, kernel-stack-offset
randomization, lockdown in confidentiality mode. out: /dev/mem, /dev/port, kexec,
hibernation, io_uring, the bpf syscall, ia32 emulation, the fixed vsyscall page.

at runtime the root is read-only and verity-covered; /proc, /sys, /tmp are
nosuid,nodev,noexec; every writable byte lives on tmpfs and is gone at reboot.
memory is zeroed on alloc and free. userland is static-PIE with the stack
protector, stack-clash protection and a non-executable stack. tls trusts exactly
the CAs in `trust/`, compiled into the binary rather than read from a directory, so
the set rides the hash tree.

- **fresh mac every boot** -- no stable link-layer identity for the networks it
  visits. it covers every nic init brings up, including a usb tether or dongle
  that enumerates during the boot network window -- so plug the uplink in before
  booting (remote access needs it there anyway). a nic you plug and bring up BY
  HAND after that window keeps its hardware address; init never auto-uses such a
  nic, and randomizing on hotplug would mean a resident uevent daemon, which the
  fort does not carry. `xos.realmac` opts back in, `xos.nonet` skips the network
  entirely
- **clock floor** -- `xos.epoch`, the build date pinned in the signed uki, is a
  floor the clock can't fall below. no ntp; init reads the Date header off an https
  response whose chain reaches the compiled-in anchors
- **dead-man switch** -- when the boot device is usb, init watches it and powers
  off within seconds of removal. `xos.notether` opts out
- **machine recon** -- on unlock, init diffs dmi identity, the pci/usb buses and the
  cpu against your last visit to that machine, and prints changes before the first
  console. clear an alarm with `recon_accept`
- **boot ledger** -- p3 counts its own opens and shows the count at unlock. boot 44
  when you left it at 47 means a rollback
- **scrub** -- type `scrub` to read every verity-covered byte now: a rotten block
  panics on the spot, a clean pass means every byte still matches
- **irc** -- type `irc` to reach libera over tls in one word: it brings up the
  tunnel and ii. `irc #chan` opens that channel as one screen -- incoming scrolls
  the top rows, you type at the bottom, both from the same two fifos, on a plain
  vt320 with no client and nothing new in the image. bare `irc` just prints the
  paths -- a channel is a directory you `tail -f` and an `in` you echo to, so every
  text tool still works on the log. `irc #chan <nick> <server>` overrides the
  defaults; a registered nick's password rides `IRC_PASS` from the environment,
  never argv or history

the one attack surface this knowingly accepts: the usb-net drivers (cdc-ether,
cdc-ncm, rndis, and the asix ax88179_178a / ax8817x dongle drivers) that make
tethering work, and the usb-serial drivers (ftdi, cp210x, ch341, pl2303,
cdc-acm) that reach a hardware terminal, parse whatever a plugged-in device
claims to be. that is the full set `kernel.config` enables (G14/G28 pin the
built kernel to it); reachable only by physically plugging something in, and
none of them can bind a disk.

## when it refuses

every alarm xos raises is a designed refusal, not a malfunction: it fails loud and
stops rather than continue quietly, so a message means the check worked. what each
one means and what to do, worst first, is in `docs/refusals.md` -- verity panics,
wrong fingerprint words, recon and ledger alarms, the dead-man switch, luks, the
tunnel, build gates, repro, the arsenal pins, clone, and the operational (non-security)
notes. the docs do not ship on the stick, so the operational subset is there too:
every login opens with a short start-here card. `help` at the prompt lists the
commands, `learn list` every command on the stick with a line on what it does, and
`help <alarm>` (e.g. `help recon`) says what that one means and the one thing to do
about it. `vlock -a` locks the screens before you walk away.

## the parts

anchors and the case for each part are in `SOURCES.md`.

| part | does |
|---|---|
| linux 6.18 lts, from `tinyconfig` | the kernel -- every driver is opt-in |
| busybox 1.38 | the userland and the one shell (ash) -- 156 applets in one binary |
| bearssl + `tlstunnel.c` | tls, with the trust set compiled in |
| cryptsetup | luks2 + hmac integrity for p3 |
| dropbear | ssh server, client and keygen in one binary -- the one listening service |
| wg | configures the in-kernel wireguard |
| abduco | detach and reattach a session |
| ii | irc, as files in a directory |
| tutorial | the first-boot front door -- three pages, then it hands you to learn |
| learn | the curriculum |

## the arsenal

capability rides p3 -- an operator key, wireguard home, offline docs, wordlists,
static tools, loot -- from what you carry and plug in, never from widening the
signed fort. every C source is pinned in `arsenal/arsenal.pins` and checked before
it builds (a tarball by sha256, a git repo by commit; gate G47); `arsenal/arsenal.lock`
is the post-build attestation, source + sha256:

| tool | does |
|---|---|
| ffuf | web fuzzer -- brute paths, params, vhosts against a target |
| httpx | fast http prober -- which hosts/ports answer, titles, tech |
| nuclei | template-driven vuln and misconfig scanner |
| subfinder | passive subdomain discovery |
| dnsx | fast dns toolkit -- resolve, bruteforce, record types |
| gobuster | dir/dns/vhost brute-forcer |
| masscan | internet-scale port scanner, fast and stateless |
| nmap | host/service/version/os scan + nse scripting -- what masscan can't |
| tcpdump | packet capture and inspection on the wire |
| chisel | tcp/udp tunnel over http -- pivot through a firewall |
| socat | swiss-army socket relay -- pivot, port-forward, tls-wrap, listen |
| ligolo-proxy / ligolo-agent | reverse-tunnel pivot -- proxy (operator) + agent (target) |
| hydra | online service login brute-forcer (ssh/http/ftp/...) |
| john | offline password hash cracker (bleeding-jumbo, cpu-only) |
| pspy | watch processes/cron without root -- local privesc enumeration |
| links | text-mode browser -- reads served zims and any html/http, no gui |
| mutool | pdf reader -- `draw -F txt` turns a pdf into readable text |
| frotz | z-machine interpreter -- plays the carried interactive-fiction library |
| viquest | a dungeon you walk with real vi keys -- the game that trains the editor's motions |
| whois | who registered this domain/ip -- the one basic busybox doesn't ship |
| jq | json parser/filter -- for the json every other tool here emits |
| rg | ripgrep -- fast search over the staged corpora and loot |
| zstd | decompress the .zst images, firmware and payloads nothing else here reads |
| ddrescue | image a dying disk -- copies what reads, logs the bad ranges, resumes |
| strace | trace a binary's syscalls -- files, connections, why it exits |
| testdisk | rebuild a lost or corrupt partition table and its boot sectors |
| photorec | carve files back off a formatted or damaged filesystem by signature |
| smartctl | a drive's SMART health -- is it dying before you trust or wipe it |
| file | identify an unknown blob by content -- where strings only shows text |
| mandoc | render a man page -- the reader for the staged man-pages, no roff |
| binwalk | scan a firmware blob for embedded filesystems, keys and streams |
| cc | compile C on the stick -- tcc + a musl sysroot, one static toolchain |
| radare2 | reverse a binary offline -- disassemble, analyse, hex-edit (r2/rabin2/rax2) |
| minisign | sign/verify a file -- ed25519, one binary, no gpg trust model |
| age | encrypt/decrypt a file -- modern, no gpg keyring, passphrase or keypair |
| dvtm | suckless terminal multiplexer -- split panes atop abduco, no server |
| rsync | sync/backup over ssh -- delta transfer, resumable |
| atlas | offline vector atlas -- natural-earth maps as characters: braille, dec line-art on a vt320, or plain ascii |
| view | image/pdf viewer -- renders any picture or pdf page as characters (braille to ascii), via mutool |
| qr | show data as a scannable qr -- move a key/config to a phone with no network |
| chart | ascii/braille bars + sparklines -- see learn stats, smart health, any numbers on a text box |
| python | full cpython 3.12 -- scripting, a repl, `http.server` |
| sqlmap | automated sql-injection detection and exploitation |
| impacket | windows/ad attack suite -- secretsdump, ntlmrelayx, psexec, kerberos (70 tools, pure-python) |
| kiwix-serve | serves offline zims (wikipedia, survival docs) on localhost |
| kiwix-search | greps the zim corpus without a server |

`sh ~/tools/arsenal` lists every carried tool on the stick itself, one line each,
and cross-checks `arsenal.lock` so an attested-but-missing or present-but-unattested
binary shows up loud instead of hiding. `arsenal <tool>` prints that tool's
canonical recipes and `arsenal chains` the mission workflows (recon, web, crack,
pivot, ad, forensics, crypto, reverse) wired end-to-end -- the offline how-to, in
`arsenal-playbook`; the base cli it sits on is taught by `learn`.

a lean static cli kit reaches most of a full kali install without the ~600 packages
and a desktop -- and unlike kali, every byte of it is reproducible and attested:

| area | kali | xos |
|---|---|---|
| net/forensics base | nc, dd, dig, ssh | nc netstat nslookup wget tftp telnet ip arp ping traceroute dbclient wg tlstunnel cryptsetup dd losetup blkid strings tar sha* |
| port/host scan | nmap, masscan | masscan nmap (musl) |
| packet capture | tcpdump, tshark | tcpdump; tshark not built (glib/static) |
| web fuzz/recon | ffuf, gobuster | ffuf gobuster nuclei httpx |
| recon suite | amass, subfinder | subfinder dnsx (go) |
| pivot / tunnel | chisel, socat | chisel socat ligolo (musl+go) |
| brute / crack | hydra, john | hydra john (musl); hashcat out (needs gpu) |
| disk recovery | ddrescue, testdisk | ddrescue testdisk photorec smartctl (musl) |
| reversing | radare2, gdb | radare2 strace file (musl); gdb not built -- r2's own debugger + strings + python cover it |
| crypto / sign | gpg | minisign age (musl) -- sign/verify + encrypt, no gpg trust model |
| sync / panes | rsync, tmux | rsync dvtm (musl) -- delta backup over ssh, split panes atop abduco |
| exploit framework | metasploit | out (ruby+db) -- carried python covers it |
| python tooling | sqlmap, impacket | carried python 3.12 via xexec -t |
| wireless | aircrack, wifite | out -- no wifi drivers, by design |
| gpu cracking | hashcat | out -- passive/headless |
| gui | burp, wireshark | out -- no gui |

two states behind the gaps: **out** is excluded on principle -- wireless, gpu, gui
and metasploit want drivers, hardware or a runtime xos won't carry, so they are
never coming. **not built** is buildable static-musl but not yet done (gdb, tshark)
-- the current toolset, not a promise of the next one.

**learning it.** `learn arsenal` is the graded school for the toolkit -- the same
engine as base `learn`, on the p3 side, opening on the same one-key menu. Nine missions, from safety and the
multiplexer through files, disks, the web, passwords, taking a thing apart, moving
loot, the professional tools and the rest of the kit -- every carried tool drilled
and graded by *running* what you type, with the same spaced-repetition cards -- and
the same vi line editor, so tab opens a tool's reference page mid-drill (`arsenal
learn ref <tool>` prints it too), exactly as base `learn` does. The
answers run jailed: each tool is staged onto a throwaway exec tmpfs and the answer
runs as `nobody` against practice targets the school stands up on `127.0.0.1`, so a
live tool can touch nothing real.

## learn

the first boot greets you with `tutorial` -- three short pages that say where you
are, how to keep more than one shell alive, and to run `learn` when ready. from
there `learn` teaches the whole shipped command surface -- the 204 commands: applets,
builtins, binaries and xos's own verbs (`irc`, `scrub`, `recon_accept`, `clone`) this image contains --
in dependency order. 35 levels, 964 questions, generated
not fixed: each rolls its own filenames, values and file contents, and is graded by
*running* what you type as `nobody` in a throwaway sandbox, so `sort -u` and
`sort | uniq` both pass.

it climbs one ladder, grouped into acts: from level 0 (`ls`, `cd`, before any flag)
up through the shell, the disk and the wire to root, and ends in the deep end -- sed
hold space, awk programs, regex, signals. tab opens a command's reference under the
prompt, tab again takes it away. every level ends with a named boss -- five questions,
thirty seconds each (more for a long answer), no hints. when the base is yours,
`learn arsenal` teaches the carried field toolkit the same way.

nobody is stuck on a card. a miss is quiet and you try again, as often as it takes,
and every miss makes `?` show more: the hint and what went wrong, then the answer's
shape (`ls -__ /___`), then the answer itself -- which you still type, and which comes
back in review. `?` also explains the words the question uses (`directory`, `stdout`,
`port`), `what WORD` explains any of them, and `brief` brings the level's teaching
page back. a level's first pass asks its cards in the order they are written, easy
to hard; after its boss falls they come shuffled.

    learn                resume where you stopped
    learn N              practice level N
    learn brief N        reprint level N's teaching brief
    learn what WORD      a word the lessons use, in one plain line
    learn ref CMD        the reference page for a command
    learn CMD            same, shorthand
    learn -k WORD        search the corpus for a word
    learn list           every command xos ships
    learn place          climb the curriculum, skip what you already know
    learn review         re-ask the weakest cards first
    learn daily          one hard question a day, boss rules, same for everyone
    learn challenge      timed chains, one life -- unlocked at the last boss
    learn scenario       narrative missions against the real machine
    learn project        write a program against a spec, graded by running it
    learn c [N]          the c track: read a lesson, write it in vi, it compiles and runs
    learn arsenal        the carried toolkit's school, once the arsenal is set up
    learn shell          a shell in that same sandbox, to try things in
    learn autopsy        read your own shell history, name the drills that fit
    learn explain LINE   name every command in a shell line and the syntax in it
    learn stats          what you have mastered
    learn fumbles        what you got wrong at the real prompt -- off until you say on
    learn reset          forget all progress

`learn c` is a second ladder: thirty lessons of modern c (c11) in three acts --
the language (`main` to the heap, files, bits, `_Generic`), then data structures
and discipline (lists, hash tables, trees, the preprocessor, parsers, binary
formats, arenas, undefined behaviour), then the unix system (descriptors,
directories, fork/exec, pipes, signals), ending in a shell and an interpreter. a unit
opens on one short page, and every program has its own page of lesson right before
it -- read a little, write a little, never five screens up front. then vi opens on the
program with the task in a comment at the top; leaving vi compiles it and runs hidden cases against a
reference, and a compile error reopens vi on the line. `t` runs your program by
hand on the keyboard, `p` at the track's menu is a scratch file that is never
graded, and `learn c -k WORD` finds the lesson that taught a word. once a unit is
written, `learn c review` (or `r` at the track's menu) re-opens a finished unit to
write again, oldest-practiced first -- a program does not decay like a card, so
review just walks the track to keep the muscle. the image ships no
compiler on purpose -- the track uses the arsenal's tcc through `xexec`, or a pc's
own cc, and the program runs as `nobody` under cpu, memory, time and output caps.

with no argument `learn` names the level it would open and where it picks up
before it opens anything -- `n` wipes every ledger for a new game, behind a
second confirm.

`learn fumbles on` puts a hook in the prompt: a command that exits nonzero at
`/bin/sh` has its NAME appended to a queue, and the next `learn` brings every card
whose answer runs that command due. a name is written only if this image ships a
reference page for it, so a password, a hostname or a typo is not a name that can
be recorded -- that is the mechanism, not a filter. no argument, path, time or exit
code is stored, ever, and nothing about it is on by default.

`learn/install.sh` puts it on this host as a standalone command -- the corpus and
the tree's own busybox, no stick needed. progress lives under `~/.local/state` and
re-installing never costs you it. from a fresh clone that is two commands, and
neither builds a kernel, a key or an image:

    ./build.sh fetch && ./build.sh busybox   # the one binary learn grades against
    ./learn/install.sh                       # -> ~/.local/bin/learn

it is not a repo of its own, and that is the point. every claim learn makes is
checked against the busybox THIS tree builds -- G24 holds the corpus to the
applet and builtin list that binary reports, G26 to the flags its own `--help`
documents, G25 runs the whole curriculum under it, G62 probes it for the bash
constructs it does not have. split the two apart and each of those gates becomes
a comparison against whatever busybox happened to be lying around, which is
exactly how `learn/builtins` went stale the last time something here was
maintained by hand.

everything shipped is documented and nothing documented is unshipped -- both
directions are build gates, not intentions.

## carrying it

the reference boot stick is a **Kanguru FlashBlu30 (16 GB)** -- its hardware
write-protect switch is what makes vault/work a per-boot mode (below). rough split of
that 16 GB: ~1 GB tools, 1-2 GB wordlists (a SecLists subset --
Discovery/Fuzzing/Passwords -- plus rockyou.txt flat at `~/wordlists/`), 1-2 GB docs
(exploit-db mirror, man-pages read with the arsenal's mandoc, gtfobins, an rfc
text bundle), the rest loot.

the knowledge payload is bigger and never needs exec, so it rides a second stick --
**any 256 GB stick**, exFAT, labelled `XOS-KNOW` -- instead of p3, everything
read-only. xos builds the
readers, never the content: kiwix (serve + search) and frotz ship from source, but
the zims are reference payload you populate yourself.

one-stick option: the 256 GB stick can also carry xos itself plus a
general-purpose alpine live daily-driver (dwl + emulators) alongside the
reference payload -- one pocketable device, ~99% read-only with a small ext4
slice for saves so it lasts. it costs the hardware vault: without a whole-disk
write-protect switch, xos there runs stateless RAM-only, not true vault, so
**keep the FlashBlu30 as the fort** for high-stakes work. `docs/carrier.md` has
the layout, the threat-model note, and the `build.sh sign` step that lets the
second os boot under xos's own secure boot.

| payload | what | source |
|---|---|---|
| wikipedia | offline zim -- `kiwix-search` from the cli, or `kiwix-serve` + `links` | you supply |
| where-there-is-no-doctor | field medicine when there's no signal and no clinic | you supply |
| ifixit | hardware repair guides for the field | you supply |
| `maps` | natural earth vector coastlines/borders/rivers/places, rendered by `atlas` | staged + pinned |
| `games/if` | the interactive fiction frotz plays | staged + pinned |
| `books` | the reference shelf -- c, python, the shell, sockets, git, sicp | staged + pinned |

xos stages three of these. the game library, because morale is a supply and interactive
fiction is the one genre a text-only box runs natively. `arsenal/build-games.sh`
fetches the freeware stories from the IF Archive, verifies each against a sha256 pin
and writes `arsenal/games.lock` -- infocom's zork is still copyright, so you drop
your own copy into `games/if/` by hand.

and the reference shelf, because the stick teaches the shell (`learn`) and carries a
compiler (tcc) and neither of those teaches you C. `arsenal/build-books.sh` stages
seven titles into `books/` -- Modern C, Think Python, SICP, The Linux Command Line,
Beej's network programming, Pro Git, and the python stdlib reference as text -- each
pinned by sha256 and each recorded in `arsenal/books.lock` with its LICENCE, which
is the column the other payloads do not need. **most of them are Creative Commons
NonCommercial: the shelf may be given away, a stick carrying it may not be sold**,
and the two NoDerivatives titles travel verbatim. `books/LICENCES` lands beside the
files so the terms ride the payload rather than the person who built it. gate G61
fails the build on a title with no pin, a licence outside the reviewed set, or a
lock claiming a hash the build script does not. titles that are free to READ and
not free to CARRY -- k&r, ostep, crafting interpreters -- are yours to add by hand,
the same rule as zork. 36 MB fetched, ~50 MB on the stick once the python text tree
is expanded. the console has no pdf renderer, so read them with the arsenal's
mutool: `mutool draw -F txt books/modern-c.pdf | less`. a figure or photo the
text extraction drops is still viewable -- `view` renders it as characters too,
and `links` opens one inline (via `.links/links.cfg`) while reading a served
zim -- work mode only, since vault mode's tmpfs $HOME shadows the p3 copy.

and the vector atlas, because xos is text-first behind a serial vt320 -- zero
pixels, pre-unicode on the bottom tier -- and a raster map tile is dead weight
there. a vector line is not, because `atlas` rasterizes it itself, onto a
character grid, at whatever tier the terminal actually has. `arsenal/build-maps.sh` stages ten Natural Earth
layers into `maps/` -- coastlines, country borders, rivers, lakes and named places,
at two zoom resolutions (1:110m and 1:50m) -- each pinned by sha256 and recorded in
`arsenal/maps.lock`. Natural Earth is public domain, so unlike books.lock there is
only one licence in the column, and gate G65 still checks it is that one. 11 MB
fetched, 3 MB staged (gzipped). `atlas` reads it at whatever the terminal has:
braille dots where it is utf8, connected DEC line-art (`─│┌┐`) on a real vt320,
plain ascii on a pre-ANSI vt52 with zero escape bytes at all -- colour on top of
any of them where the terminal has it. `atlas` alone opens the whole
world, interactive, vim keys to pan and zoom; `atlas paris` opens centred on a
match; `atlas --render --bbox=-10,35,40,60` renders once and exits, for a pager or
a slow line.

carried binaries can't run from noexec p3 directly -- `arsenal/xexec` opens a
single-use exec surface: tmpfs mounted exec, the tool copied in, the mount flipped
read-only, torn down on exit. `xexec -t dir entry` stages a whole interpreter tree
instead of one binary -- how carried python runs, since its `.so` extensions need a
dlopen that noexec p3 can't give directly.

the FlashBlu30's hardware write-protect switch is a per-boot mode: on is vault (stick
unalterable, runs in ram, zero trace, nothing persists), off is work (p3 unlocks
read-write, loot persists). it has to be a confirmed hardware switch, not a firmware
toggle, or vault mode is fiction -- that is why a stick with a real one is named.

playbook: attest (clean boot, prove it -- learn 29 / scenario 10), unlock p3, reach
disks over usb only (the host's internal nvme/sata never enumerates, by design), run
tools through xexec, phone home over the wireguard tunnel and ssh back down it. no
network at all: `qr` shows a key or config as a scannable code, read off by a phone.

two things never rebuild from source: your p3 secrets and your signing keys. back
both up offline, apart from the stick and each other -- a fireproof metal plate,
ideally split. everything else -- image, stick, tools -- rebuilds from source. for
the whole stick at once -- p3 included -- `./build.sh clone /dev/SRC /dev/DST` writes
a verified spare: it reads the source read-only, guards the target like a flash
(whole, removable, model typed back), copies the LUKS state as ciphertext so the
spare unlocks with the same passphrase, and reads every byte back under direct i/o
before it calls the copy good. gear beyond the boot stick: the 256 GB XOS-KNOW stick,
a passive usb<->sata/nvme adapter (reach a host's internal disk), a usb-a<->usb-c
adapter, and a second cloned FlashBlu30 stored apart.

provisioning: `build.sh usb /dev/sdX`, then `build.sh addstate /dev/sdX` for the
luks p3. the arsenal is built into `arsenal/` (run the builders from the repo root;
`$XOS_ARSENAL` points provisioning elsewhere) before it can be laid down -- nothing
in the signed image builds it. the tools, all required (`arsenal.lock` attests each one):
`arsenal/build-arsenal.sh` (the Go tools -- ffuf, httpx, nuclei, subfinder, dnsx,
gobuster, chisel, ligolo), `arsenal/build-arsenal-c.sh` (the static-musl C tools --
masscan, tcpdump, socat, nmap, hydra, john, and the rest -- plus `arsenal/build-terminfo.sh`,
the terminal entries testdisk, photorec and dvtm cannot start without), `arsenal/build-python.sh`
(carried python + sqlmap + impacket), `arsenal/build-ca.sh` and `arsenal/build-kiwix.sh`.
the knowledge, optional: `arsenal/build-wordlists.sh`,
`arsenal/build-docs.sh`, and `arsenal/build-games.sh` +
`arsenal/build-books.sh` + `arsenal/build-maps.sh` for the if library, the
reference shelf and the vector atlas onto the XOS-KNOW stick. each is pinned;
run whichever you carry. then
`arsenal/provision.sh /dev/sdX3` opens p3 and lays down `tools/` + the arsenal --
only what `arsenal.lock` attests ships, and a missing or drifted tool refuses the
whole run, naming the builder to re-run --
write-protect off (work mode) first, since p3 has to be writable. idempotent --
re-run to update.

## limits

- not a general distro -- no package manager, and no compiler in the signed
  image: `tcc` rides p3 with the arsenal, like every other capability
- pre-xHCI machines (roughly pre-2012) are out of scope
- no wifi: wired, usb-ethernet or tether, plus wireguard
- ipv4 only -- no ipv6 stack in the kernel. it is left out on purpose: an
  autoconfigured v6 address would give the visited LAN a stable way to reach
  the stick, against the dial-out-only posture that keeps a port scan finding
  nothing. `ping6`/`traceroute6` are not shipped for the same reason
- found-disk filesystems are ext4, vfat/exfat, ntfs (read-only) and iso9660.
  btrfs, xfs, f2fs and lvm are not in the kernel: reading them means adding a
  driver to the signed fort, and capability here comes from what rides p3, not
  from widening the kernel. mount a found disk over usb -- an internal sata or
  nvme never enumerates at all, by design
- iphone tethering needs usbmuxd, which xos does not ship; android works
- don't enroll these keys on hardware whose own secure boot chain you still need
- gcc is the root of trust and stays there: the compiler, binutils,
  squashfs-tools and veritysetup arrive as prebuilt distro packages, and
  nothing here detects a compiler that lies. `trust.manifest` enumerates the
  whole set as data, G60 checks it against the tree, and its closing section
  says which rungs above this one were scoped and rejected, and why
- a signature says who built it, never that they are honest; a reproducible
  build says the bytes match the source, never that the source is safe
- the attestation log has no witness network, so a consistent history shown to
  one person alone is not detectable from inside the repo -- pin the head you
  were told out of band (`XOS_EXPECT_HEAD`)

## license

gplv3 -- the scripts, configs and recipes in this repo. see `LICENSE`. a fork
that hardens xos and ships it has to ship its source too, which is the same
property the stick itself claims: you can read what you are running.

a built image is an aggregate, not a relicensing. linux, busybox, cryptsetup and
lvm2 stay under their own terms (gplv2-only, mostly), dropbear and bearssl under
theirs; `SOURCES.md` names every upstream and where it came from. build it
yourself and the question never arises -- hand someone a stick and you are
distributing their work as well as this, on their terms.
