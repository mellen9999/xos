# learn

`learn` is [cmdchamp](https://github.com/mellen9999/cmdchamp) -- the same game,
the same bosses, the same progress file -- with the cards only xos can teach
merged in: abduco, dropbear, ii and tlstunnel, the disk tools busybox carries,
the read-only root and the signing chain. `cmdchamp` is the same command.

the first boot greets you with `tutorial` -- three short pages that say where you
are, how to keep more than one shell alive, and to run `learn` when ready. from
there `learn` teaches the whole shipped command surface -- applets,
builtins, binaries and xos's own verbs (`irc`, `scrub`, `recon_accept`, `clone`) this image contains --
in dependency order. questions are generated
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
    learn map            the skill map: every command and flag, filling in
    learn place          climb the curriculum, skip what you already know
    learn review         re-ask the weakest cards first
    learn daily          one hard question a day, boss rules, same for everyone
    learn challenge      timed chains, one life -- unlocked at the last boss
    learn scenario       narrative missions against the real machine
    learn project        write a program against a spec, graded by running it
    learn c [N]          the c track: read a lesson, write it in vi, it compiles and runs
    learn arsenal        the carried toolkit's school, once the arsenal is set up
                         (also `learn tools`)
    learn shell          a shell in that same sandbox, to try things in
    learn autopsy        read your own shell history, name the drills that fit
    learn explain LINE   name every command in a shell line and the syntax in it
    learn stats          what you have mastered
    learn fumbles        what you got wrong at the real prompt -- off until you say on
    learn reset          forget all progress

`learn c` is a second ladder: lessons of modern c (c11) in three acts --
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

the practice network some cards use off the stick needs namespaces, which this
kernel leaves out on purpose; here those cards are asked all the same and graded
on the line you type. a card for a command xos does not ship (curl, git, tmux) is
not asked, and its level says so.

on a pc, cmdchamp itself is the standalone command: progress lives under
`~/.local/state/learn` on both, so the file a stick writes reads the same in it.

the source is two directories. `learn/` is cmdchamp's repo, pinned with
`git subtree`: a fix to the engine or a shared card goes to cmdchamp and comes
back with `git subtree pull --prefix=learn --squash`, and ci refuses a `learn/`
edited here (learn-pin). `learn-xos/` is what only xos teaches -- card fragments
appended to the level they name, its own missions, pages for commands only it
ships (`ref/`) or ships smaller (`ref-over/`, busybox's lsblk), the cmdchamp
cards the stick cannot run (`drop`), skip rows, the builtin and verb lists,
the `learn` door. the build
merges the two (`./build.sh learntree`), and the merged tree is what ships and
what every gate reads.

every claim learn makes is still checked against the busybox THIS tree builds --
G24 holds the corpus to the applet and builtin list that binary reports and every
flag its own `--help` lists to a page or a skip row, G26 to every flag taught or
retired, G25 runs the whole curriculum under it, G62 probes it for the bash
constructs it does not have.

everything shipped is documented and nothing documented is unshipped -- both
directions are build gates, not intentions.
