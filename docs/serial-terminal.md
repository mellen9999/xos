# serial terminal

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
not read. a wyse or televideo in its own mode works too: the line editor, `vi`,
`less`, `top`, `hexedit` and `cmdchamp` draw with that terminal's own codes, and
`irc` shows its chat as lines that scroll by. the vt mode is still the better
one -- its arrow keys are read, where a native mode's arrows are not (use the
letter keys: `hjkl` in `vi` and `less`), and only it has a scroll region.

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

nothing on screen assumes more than the terminal has. what cmdchamp draws on each
terminal comes from that terminal's terminfo entry: colour where it has the
eight, bold, underline and reverse on a monochrome vt, and on a terminal that
reads no ansi escape -- a vt52, a wyse 60 in its own mode, an adm-3a -- plain
text, the marks in a question becoming the quotes and backticks you would have
typed. a name xos has no entry for is treated the same way, unless the
terminal answers a cursor-position query, which only one that reads escapes
can. the banner and `cmdchamp` degrade to ascii on a terminal that reports no
utf-8.

which names read ansi is decided once, from every terminfo entry: one whose
cursor moves by no ansi escape -- an hp 2621, a data general, a teletype,
`unknown` -- is sent none, by the shell, `vi`, `less`, `abduco`, `cmdchamp` and
the arsenal alike. on such a terminal the shell sets `NO_COLOR=1` (and
`WG_COLOR_MODE=never` for `wg`), so the carried tools print plain; a few also
need a flag there, named on their reference pages: `ffuf -s`, `gobuster --nc
--np`, `-nc` for httpx, nuclei, subfinder and dnsx, `ddrescue -q`. links'
screen, radare2's shell, ligolo-proxy's console and viquest need a terminal
that reads ansi: there use `links -dump`, `r2 -qc 'CMDS' FILE`, or an ssh
session from one that does.
