# keeping it current

xos never updates itself -- an immutable signed image can't, and shouldn't; that
is the point. you decide when. one command shows what is behind, and changes
nothing:

    ./build.sh outdated    # only looks -- no key, no build, never touches a stick

it reads every pinned version, checks it against that project's own upstream, and
prints the ones behind with the exact line to fix each. to take an update:

    ./build.sh bump kernel X.Y.Z    # edits one version number for you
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
