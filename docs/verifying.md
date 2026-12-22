# checking it yourself

what this source builds is not a matter of taking the author's word: each push
is rebuilt from nothing on a machine the author does not run, and compared byte
for byte with the pinned digest. the log is public --
https://github.com/mellen9999/xos/actions/workflows/witness.yml -- and the
command is the one you can run yourself: `./build.sh crepro`, docker only.

none of this asks you to trust whoever built the stick. five rungs, cheapest
first:

    ./build.sh vouch       git + ssh-keygen -- whose source this is
    ./build.sh verify_log  the attestation chain, in a second, no docker
    ./build.sh ci          reads the tree -- no key, no build, no network, no root
    ./build.sh verify      docker+git+gpg -- signed claim, then a rebuild that must match
    ./selftest.sh          your own keyset, qemu -- every tamper must be refused

reproducibility (below) proves the bytes match the source; it has no opinion about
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
parsed, the cmdchamp authoring ledger, and a check that `repro/Dockerfile` still pins
its base by digest and packages to a frozen archive day -- no key, no image build,
so a runner or a pre-push hook can run it on every push (`XOS_NOVERIFY=1` overrides
for a WIP branch). the building gates and the qemu self-test stay a deliberate
`./build.sh gates` / `./selftest.sh`.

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
  never waivable. an upstream that signs with a key it let expire is a
  named waiver in `fetch()`, printed yellow every
  build, its fingerprint and digest pinned as ever
- **reproducibility** -- image, filesystem or verity hash off `image.sha256` on the
  pinned toolchain
- **provenance** -- a commit since `SIGN_EPOCH` not signed by the key pinned in
  `build.sh` and `signers`, a second or swapped key in `signers`, or a history
  rewritten so the epoch is no longer an ancestor of HEAD. the pre-push hook
  refuses to publish one; G52 refuses to call a build green with one
- **the shell** -- a second shell parser, a `/bin/sh` that is not busybox ash, or a
  first-party script the shipped ash cannot parse
- **the corpus** -- a shipped command with no cmdchamp page or the reverse, a
  question whose answer is not in the reference it cites, a lesson using a command
  no earlier lesson introduced, a documented flag neither taught nor retired in
  `learn/skip`, a reference page out of sync with the binary's own `--help`

the self-test then boots the real chain in a vm and expects every attack to fail:
a flipped root byte, a flipped hash-tree byte, an unsigned kernel, a tampered
signature, a revoked image, a cert outside the trust store -- over both virtio and
emulated usb.
