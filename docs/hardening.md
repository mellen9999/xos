# hardening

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

## limits

- not a general distro -- no package manager, and no compiler in the signed
  image: `tcc` rides p3 with the arsenal, like every other capability
- machines without xhci usb are out of scope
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
