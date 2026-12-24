# cmdchamp

`cmdchamp` is [cmdchamp](https://github.com/mellen9999/cmdchamp) -- the same game,
the same bosses, the same progress file -- with the cards only xos can teach
merged in: abduco, dropbear, ii and tlstunnel, the disk tools busybox carries,
the read-only root and the signing chain. `learn`, its old name, is the same
command.

the first boot greets you with `tutorial` -- three short pages that say where you
are, how to keep more than one shell alive, and to run `cmdchamp` when ready. from
there `cmdchamp` teaches the whole shipped command surface -- applets,
builtins, binaries and xos's own verbs (`irc`, `scrub`, `recon_accept`, `clone`) this image contains --
in dependency order. questions are generated
not fixed: each rolls its own filenames, values and file contents, and is graded by
*running* what you type as `nobody` in a throwaway sandbox, so `sort -u` and
`sort | uniq` both pass.

it climbs one ladder, grouped into acts: from level 0 (`ls`, `cd`, before any flag)
up through the shell, the disk and the wire to root, and ends in the deep end -- sed
hold space, awk programs, regex, signals. tab opens a command's reference under the
prompt -- the flags it teaches, in page order, never marking the one the card wants --
and tab again takes it away. every level ends with a named boss: a sandbox it broke,
fixed against the clock with real commands, graded on what the tree ends up as.
no hints, no reference; tab finishes file names instead, and the fight scrolls like
a shell, so what you ran stays on screen above. when the base is yours,
`cmdchamp tools` teaches the carried field toolkit the same way.

nobody is stuck on a card. a miss is quiet and you try again, as often as it takes,
and every miss makes `?` show more: the hint and what went wrong, then the answer's
shape (`ls -__ /___`), then the answer itself -- which you still type, and which comes
back in review. `?` also explains the words the question uses (`directory`, `stdout`,
`port`), `what WORD` explains any of them, and `brief` brings the level's teaching
page back. a level's first pass asks its cards in the order they are written, easy
to hard; after its boss falls they come shuffled.

    cmdchamp             resume where you stopped
    cmdchamp N           practice level N
    cmdchamp brief N     reprint level N's teaching brief
    cmdchamp what WORD   a word the lessons use, in one plain line
    cmdchamp ref CMD     the reference page for a command
    cmdchamp CMD         same, shorthand
    cmdchamp -k WORD     search the corpus for a word
    cmdchamp list        every command xos ships
    cmdchamp map         the skill map: every command and flag, filling in
    cmdchamp place       climb the curriculum, skip what you already know
    cmdchamp review      re-ask the weakest cards first
    cmdchamp daily       one hard question a day, boss rules, same for everyone
    cmdchamp challenge   timed chains, one life -- unlocked at the last boss
    cmdchamp scenario    narrative missions against the real machine
    cmdchamp project     write a program against a spec, graded by running it
    cmdchamp c [N]       the c track: read a lesson, write it in vi, it compiles and runs
    cmdchamp tools       the carried toolkit's school, once the arsenal is set up
                         (also `cmdchamp arsenal`)
    cmdchamp shell       a shell in that same sandbox, to try things in
    cmdchamp autopsy     read your own shell history, name the drills that fit
    cmdchamp explain L   name every command in shell line L and the syntax in it
    cmdchamp stats       what you have mastered
    cmdchamp fumbles     what you got wrong at the real prompt -- off until you say on
    cmdchamp reset       forget all progress

`cmdchamp c` is a second ladder: lessons of modern c (c11) in three acts --
the language (`main` to the heap, files, bits, `_Generic`), then data structures
and discipline (lists, hash tables, trees, the preprocessor, parsers, binary
formats, arenas, undefined behaviour), then the unix system (descriptors,
directories, fork/exec, pipes, signals), ending in a shell and an interpreter. a unit
opens on one short page, and every program has its own page of lesson right before
it -- read a little, write a little, never five screens up front. then vi opens on the
program with the task in a comment at the top; leaving vi compiles it and runs hidden cases against a
reference, and a compile error reopens vi on the line. `t` runs your program by
hand on the keyboard, `p` at the track's menu is a scratch file that is never
graded, and `cmdchamp c -k WORD` finds the lesson that taught a word. once a unit is
written, `cmdchamp c review` (or `r` at the track's menu) re-opens a finished unit to
write again, oldest-practiced first -- a program does not decay like a card, so
review just walks the track to keep the muscle. the image ships no
compiler on purpose -- the track uses the arsenal's tcc through `xexec`, or a pc's
own cc, and the program runs as `nobody` under cpu, memory, time and output caps.

with no argument `cmdchamp` names the level it would open and where it picks up
before it opens anything -- `n` wipes every ledger for a new game, behind a
second confirm.

`cmdchamp fumbles on` puts a hook in the prompt: a command that exits nonzero at
`/bin/sh` has its NAME appended to a queue, and the next `cmdchamp` brings every card
whose answer runs that command due. a name is written only if this image ships a
reference page for it, so a password, a hostname or a typo is not a name that can
be recorded -- that is the mechanism, not a filter. no argument, path, time or exit
code is stored, ever, and nothing about it is on by default.

some cards need what this stick leaves out on purpose, and each level's page
says which. the practice network and a process table of the card's own need
namespaces, which this kernel does not have; a card that runs a file it wrote
needs an exec mount, and /tmp here is noexec. those cards are asked all the
same and graded on the line you type, and a boss whose fight runs such a file
is fought on cards. a card for a command xos does not ship (curl, git, tmux) is
not asked, and its level says so.

on a pc, cmdchamp itself is the standalone command: progress lives under
`~/.local/state/learn` on both, so the file a stick writes reads the same in it.

the source is two directories. `learn/` is cmdchamp's repo, pinned with
`git subtree`: a fix to the engine or a shared card goes to cmdchamp and comes
back with `git subtree pull --prefix=learn --squash`, and ci refuses a `learn/`
edited here (learn-pin). `learn-xos/` is what only xos teaches -- card fragments
appended to the level they name, its own missions, pages for commands only it
ships (`ref/`) or ships smaller (`ref-over/`: lsblk and nc take no options here, ping and
traceroute have no -4), the cmdchamp
cards the stick cannot run (`drop`), skip rows, the builtin and verb lists,
the `learn` door and the rekeys of a reworded xos card. the build
merges the two (`./build.sh learntree`), and the merged tree is what ships and
what every gate reads.

every claim cmdchamp makes here is still checked against the busybox THIS tree builds --
G24 holds the corpus to the applet and builtin list that binary reports and every
flag its own `--help` lists to a page or a skip row, G26 to every flag taught or
retired, G25 runs the whole curriculum under it, G62 probes it for the bash
constructs it does not have.

everything shipped is documented and nothing documented is unshipped -- both
directions are build gates, not intentions.
