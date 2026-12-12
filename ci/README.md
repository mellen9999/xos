# ci

unattended CI for xos, in three tiers, each a runner plus a systemd --user timer.
none needs the production signing key or a human.

- **repro tier** (`xos-repro`, nightly, guarded): clones the pushed `main` and
  runs `./build.sh vouch`, `./build.sh ci` (shellcheck, every script parsed, the
  learn ledger, the Dockerfile-pin check), `verify_log` + `verify_sigs`, then
  `./build.sh crepro` -- a full reproducibility rebuild inside the pinned
  toolchain container. docker only; no host toolchain.

  `vouch` runs first and echoes the fingerprint, so the journal records which
  key signed the tree it rebuilt. CI only ever *verifies* signatures and never
  makes one -- no signing key of any kind reaches a runner. neither tier clones
  shallow: the chain back to the epoch has to be walkable or the check reports
  unverified forever.

  it checks `git ls-remote` first and exits immediately if nothing was pushed
  since the last pass, so it costs nothing on a quiet day and rebuilds once per
  active one. weekly used to mean a seven-day blind window on the one claim a
  stranger is told to rely on; per-push would queue container rebuilds for
  intermediate commits nobody will ever attest.

  it also prints a `WITNESS` line carrying the chain head it was served. the
  journal then holds a dated record of every head this machine saw, independent
  of the git remote -- the cheapest mitigation for the split-view gap the
  attestation design cannot close from inside the repo:

      grep WITNESS ~/.local/state/xos-ci/witness

- **full tier** (`xos-ci-full`, weekly, staggered): a complete SIGNED build with
  every gate and the qemu self-test. it mints a throwaway keyset sealed with a
  random per-run passphrase (`XOS_KEYPASS`), so the signed path runs with no
  production secret -- CI validates structure and behaviour, which a throwaway
  key satisfies; only a release needs the real one. needs the full host
  toolchain (qemu, ovmf, sbsign, ukify) and KVM/TCG. `G13` SKIPs here (the repro
  tier is where reproducibility is checked).

- **refresh tier** (`xos-refresh`, weekly): prepares the next update and proves
  it, and stops there. in a throwaway clone of `main` it runs `./build.sh bump
  all` -- every pin that is behind *and* whose maintainer signature verifies,
  plus the clock floor once it is due. nothing moved: it says so and exits. if
  something did, the candidate gets the whole full tier (signed build with a
  throwaway keyset, every gate, the qemu self-test) and then its pin, taken in
  the pinned container. the result is one patch and one line:

      refresh READY 2026-12-14 11:10Z  kernel:6.18.67->6.18.68 -- proven on 4f1c0a2b9e77

  it never signs, never pushes, never touches a stick -- "xos never updates
  itself" stays true. what it removes is finding out late: the kernel once sat
  seven releases behind with two security releases waiting, and the clock floor
  ran out, on a tree that was green the last day anyone looked.

  a candidate that fails says which step, which is news of its own: the next
  upstream release does not build, known the week it shipped. lvm2 (a dead
  signing key, needs a second opinion taken by hand) and wireguard-tools (no
  signature at all) are named in the verdict and never taken.

all three run in a throwaway clone; no working tree is touched. only a release,
signed with the real sealed key, still needs a human.

## landing a refresh

`xos-ci-status` says `refresh READY`. the candidate is one patch -- the bumps,
the new signatures in `sigs/` and the pin -- already built, gated, booted and
reproduced. landing it is the part a machine may not do: a signed commit.

    git switch -c refresh origin/main            # in a worktree, never the main checkout
    git apply --index ~/.local/state/xos-ci/refresh.patch
    git commit -m "build: <what the READY line names>"
    ./build.sh ci                                # the pin must match this source
    git push origin refresh:main

the patch was cut against the `main` named in the READY line. if `main` has
moved since, `git apply` refuses and next week's run cuts a new one -- or start
it now: `systemctl --user start xos-refresh.service`.

## evidence

the journal is not where a CI record can live. this box keeps
`SystemMaxUse=500M` and is already over it, so the user journal rotates inside a
day -- the full tier failed on 2026-09-17 and three days later there was nothing
left to read, not even which step died. so every runner also appends to files
nothing rotates:

    ~/.local/state/xos-ci/xos-repro.log      every repro run, newest last
    ~/.local/state/xos-ci/xos-ci-full.log    every full run
    ~/.local/state/xos-ci/witness            the WITNESS ledger, append-only

`XOS_CI_LOGDIR` moves them. these are per-machine facts and never claims, so
like the repro tier's last-verified head they live outside the repo.

a failing run also shouts, once, on both channels that reach a headless box and
a desktop alike: `logger` and `notify-send -u critical`. a red CI nobody is told
about is a decoration, not a wall.

## when you change a runner

the installed copy in `~/.local/bin` is a COPY, and a copy drifts in silence:
the full tier ran for days on a `--depth 1` clone the repo had already fixed,
and a shallow clone makes `G52` SKIP forever -- the provenance check reporting
"did not run" underneath a green summary. each runner now compares itself
against the `ci/` copy in the tree it just cloned and refuses if they differ, so
**editing a runner means reinstalling it** (the install block above is
idempotent). `G48` parse-checks all three files, so a syntax error in one is
caught by the build rather than by a timer firing into a rotated journal.

install (systemd --user, survives reboot via linger):

    install -Dm644 ci/lib.sh "$HOME/.local/bin/lib.sh"   # every runner sources it
    install -Dm755 ci/xos-ci-status "$HOME/.local/bin/xos-ci-status"
    for u in xos-repro xos-ci-full xos-refresh; do
      install -Dm755 "ci/$u" "$HOME/.local/bin/$u"
      install -Dm644 "ci/$u.service" "$HOME/.config/systemd/user/$u.service"
      install -Dm644 "ci/$u.timer"   "$HOME/.config/systemd/user/$u.timer"
    done
    loginctl enable-linger "$USER"
    systemctl --user daemon-reload
    systemctl --user enable --now xos-repro.timer xos-ci-full.timer xos-refresh.timer

the repro tier was called `xos-ci` and ran weekly. if the old unit is still
installed:

    systemctl --user disable --now xos-ci.timer
    rm -f ~/.config/systemd/user/xos-ci.{service,timer} ~/.local/bin/xos-ci

what the tiers last said, one line each (reads the per-machine logs under
`~/.local/state/xos-ci/`, never the journal, which rotates inside a day here;
exit 1 if a tier is red, so a hook or a prompt can show it). it also shows the
clock floor against its 90-day limit, and inside an xos tree whether the pinned
kernel is the newest of its series:

    xos-ci-status
    xos-ci-status -q     # silent unless something needs a human -- for a hook
                         # that runs in every session, xos or not; no network

a red tier is also printed, yellow and non-fatal, at the top of `./build.sh ci`
-- so a push from this machine is never made blind to it. run one now, or read
the whole last run:

    systemctl --user start xos-ci-full.service
    less +G ~/.local/state/xos-ci/xos-ci-full.log

needs a non-interactive git remote (an unencrypted deploy key, or an agent).
point either elsewhere with `XOS_CI_REPO=/path` and `XOS_CI_BRANCH=name`.
