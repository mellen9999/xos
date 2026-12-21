#!/usr/bin/env python3
"""type keys into busybox vi and less and check that what each drew is what it holds.

    screencheck.py BUSYBOX

gate G72. vi draws only what changed (and patch 0014 scrolls the lines the
terminal already shows rather than drawing them again); less drew its whole
screen on every key, and patch 0015 has it do the same as vi. cheap down a
serial line, and wrong the moment the screen a program keeps and the
terminal's part ways. so here a small terminal takes everything sent -- the
cursor moves, the erases, the scroll region, the reverse video -- and after
every few keys the program is told to draw the whole screen from nothing
(^L in vi, r in less). the screen before must be the screen after, bar the
status line, where the redraw puts the file's name in place of the last
message. random keys, fixed
seeds, three sizes. exit 0 when every one agrees, and twenty lines scrolled
cost what scrolling costs; a sequence sent that this terminal does not know
is a miss too, not something to skip.
"""
import concurrent.futures, fcntl, os, pty, random, re, select, shutil, struct, sys, tempfile, termios, time

if len(sys.argv) != 2:
    sys.exit("usage: screencheck.py BUSYBOX")
bb = os.path.abspath(sys.argv[1])


class Term:
    """the vt100 subset vi and less use, with deferred wrap and a scroll region"""

    def __init__(self, rows, cols):
        self.R, self.C = rows, cols
        self.cells = [[(" ", 0)] * cols for _ in range(rows)]
        self.r = self.c = 0
        self.top, self.bot = 0, rows - 1
        self.attr = 0
        self.wrap = False
        self.saved = (0, 0)
        self.unknown = []
        self.pend = b""

    def scroll(self, n):  # n > 0: the region's lines move up
        for _ in range(abs(n)):
            blank = [(" ", 0)] * self.C
            if n > 0:
                del self.cells[self.top]
                self.cells.insert(self.bot, blank)
            else:
                del self.cells[self.bot]
                self.cells.insert(self.top, blank)

    def lf(self):
        if self.r == self.bot:
            self.scroll(1)
        elif self.r < self.R - 1:
            self.r += 1

    def put(self, ch):
        if self.wrap:
            self.c, self.wrap = 0, False
            self.lf()
        row = list(self.cells[self.r])
        row[self.c] = (ch, self.attr)
        self.cells[self.r] = row
        if self.c == self.C - 1:
            self.wrap = True
        else:
            self.c += 1

    def csi(self, priv, params, final):
        p = [int(x) if x else 0 for x in params.split(";")] if params else []
        one = lambda i: p[i] if len(p) > i and p[i] else 1
        self.wrap = False
        if priv:
            if final not in "hl":
                self.unknown.append("CSI %s%s%s" % (priv, params, final))
        elif final in "Hf":
            self.r, self.c = min(one(0), self.R) - 1, min(one(1), self.C) - 1
        elif final == "K":
            row = list(self.cells[self.r])
            a, b = {0: (self.c, self.C), 1: (0, self.c + 1), 2: (0, self.C)}[p[0] if p else 0]
            row[a:b] = [(" ", 0)] * (b - a)
            self.cells[self.r] = row
        elif final == "J":
            mode = p[0] if p else 0
            if mode == 0:
                self.csi("", "0", "K")
                rng = range(self.r + 1, self.R)
            else:
                rng = range(self.R)
            for i in rng:
                self.cells[i] = [(" ", 0)] * self.C
        elif final == "m":
            for x in p or [0]:
                if x == 0:
                    self.attr = 0
                elif x in (1, 4, 5, 7):
                    self.attr |= 1 << x
                else:
                    self.unknown.append("SGR %d" % x)
        elif final == "r":
            t, b = (one(0), p[1] if len(p) > 1 and p[1] else self.R) if p else (1, self.R)
            self.top, self.bot = t - 1, b - 1
            self.r = self.c = 0
        elif final in "ABCD":
            n = one(0)
            if final == "A": self.r = max(self.top if self.r >= self.top else 0, self.r - n)
            if final == "B": self.r = min(self.bot if self.r <= self.bot else self.R - 1, self.r + n)
            if final == "C": self.c = min(self.C - 1, self.c + n)
            if final == "D": self.c = max(0, self.c - n)
        else:
            self.unknown.append("CSI %s%s" % (params, final))

    def feed(self, data):
        s = (self.pend + data).decode("latin-1")
        self.pend = b""
        i = 0
        while i < len(s):
            ch = s[i]
            if ch == "\x1b":
                m = re.match(r"\x1b\[([?>]?)([0-9;]*)([@-~])", s[i:])
                if m:
                    self.csi(m.group(1), m.group(2), m.group(3))
                    i += m.end()
                    continue
                if i + 1 >= len(s) or (s[i + 1] == "[" and not re.match(r"\x1b\[[?>]?[0-9;]*[@-~]", s[i:])
                                       and re.fullmatch(r"\x1b\[[?>]?[0-9;]*", s[i:])):
                    self.pend = s[i:].encode("latin-1")
                    return
                e = s[i + 1]
                self.wrap = False
                if e == "7": self.saved = (self.r, self.c)
                elif e == "8": self.r, self.c = self.saved
                elif e == "M":
                    if self.r == self.top: self.scroll(-1)
                    elif self.r > 0: self.r -= 1
                elif e == "D": self.lf()
                elif e == "E": self.c = 0; self.lf()
                else: self.unknown.append("ESC %r" % e)
                i += 2
                continue
            if ch == "\r": self.c, self.wrap = 0, False
            elif ch == "\n": self.wrap = False; self.lf()
            elif ch == "\b": self.c, self.wrap = max(0, self.c - 1), False
            elif ch == "\t": self.c, self.wrap = min(self.C - 1, (self.c // 8 + 1) * 8), False
            elif ch == "\x07": pass
            elif ch >= " ": self.put(ch)
            else: self.unknown.append("byte %#x" % ord(ch))
            i += 1

    def text(self):  # the lines of text: ^L puts the file's name on the status line
        return "\n".join("".join(ch if not a else ch.upper() if ch.isalpha() else "#" for ch, a in row)
                         for row in self.cells[:-1])


VI_KEYS = (["j"] * 8 + ["k"] * 5 + ["\x05"] * 6 + ["\x19"] * 5 +
           ["\x06", "\x02", "\x04", "\x15", "G", "gg", "H", "L", "M", "}", "{", "w", "b", "$", "0", "x",
            "dd", "p", "P", "u", "\x12", "ohi\x1b", "Onew\x1b", "J", ".", "n", "N", "*", "#", "z\r", "z.",
            "z-", "3j", "5\x05", "7\x19", "10j", "20k", "vjj\x1b", "V3j\x1b", "\x16jjl\x1b", "yy", ">>",
            "/in\r", "?if\r", ":5\r", "ix\ry\rz\x1b", "o\r\r\x1b", "80l", "3dd", "dG", "A tail\x1b",
            ":1,3d\r", ":" + "x" * 90 + "\r", ":" + "x" * 85 + "\r", ":" + "x" * 90 + "\x7f" * 20 + "\r", "zt", "zb", "%"])
LESS_KEYS = (["j"] * 8 + ["k"] * 6 + ["e", "y", "\r", "\x1b[B", "\x1b[A"] * 2 +
             [" ", "f", "b", "w", "d", "u", "g", "G", "<", ">", "\x1b[5~", "\x1b[6~", "5e", "3y", "10\r",
              "40g", "50p", "/line\r", "n", "N", "?draw\r", "2n", "-N", "-S", "-M", "ma", "'a", ":n", ":p",
              "=", "r", "[", "]", "/\r"])


def run(argv, rows, cols, seed, files, nkeys, keys=None, script=None, top=None):
    """argv run on files at rows x cols; the screen held after every 7th key
    must be the screen drawn from nothing (^L in vi, r in less). returns
    (what went wrong, bytes the last key cost); top, when given, is what the
    first row must show once it starts"""
    redraw = b"r" if argv[0] == "less" else b"\x0c"
    rnd = random.Random(seed)
    sent = [0]
    d = tempfile.mkdtemp()
    for name, text in files:
        open(os.path.join(d, name), "w").write(text)
    pid, m = pty.fork()
    if pid == 0:
        os.chdir(d)
        os.environ.update(TERM="vt420", LINES=str(rows), COLUMNS=str(cols))
        os.execv(bb, argv)
    fcntl.ioctl(m, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    term = Term(rows, cols)

    def drain(t):
        end = time.time() + t
        while True:
            w = end - time.time()
            if w <= 0 or not select.select([m], [], [], w)[0]:
                return
            try:
                d = os.read(m, 65536)
            except OSError:
                return
            if not d:
                return
            sent[0] += len(d)
            term.feed(d)
            end = time.time() + 0.08

    drain(1.0)
    sent[0] = 0
    bad = None
    seq = []
    if top is not None and term.text().split("\n")[0].rstrip() != top:
        bad = "it started with %r on the top line, not %r" % (term.text().split("\n")[0].rstrip(), top)
    for n in range(0 if bad else nkeys):
        k = script[n] if script else rnd.choice(keys)
        seq.append(k)
        # an arrow goes as one write, as a terminal sends it; an Esc that
        # ends a vi command is waited after, or the next key reads as its tail
        for ch in [k] if k.startswith("\x1b[") else k:
            os.write(m, ch.encode("latin-1"))
            drain(0.15 if ch == "\x1b" else 0.02)
        drain(0.1)
        if n == nkeys - 1:
            cost = sent[0]
        if (n % 7 == 6 and not script) or n == nkeys - 1:
            before = term.text()
            os.write(m, redraw)
            drain(0.3)
            after = term.text()
            if before != after:
                bad = "after %r, the screen and a redraw of it differ:\n%s" % (seq[-8:], "\n".join(
                    "    held  %r\n    drawn %r" % (a, b) for a, b in zip(before.split("\n"), after.split("\n")) if a != b))
                break
        if term.unknown:
            bad = "%s sent what this terminal does not know: %s" % (argv[0], sorted(set(term.unknown)))
            break
    try:
        os.kill(pid, 9)
    except OSError:
        pass
    os.waitpid(pid, 0)
    shutil.rmtree(d)
    return bad, (sent[0] if bad else cost)


rnd = random.Random(72)
words = "the a line of text that vi will scroll and draw again if it must do so".split()
prose = "".join(" ".join(rnd.choice(words) for _ in range(rnd.randint(0, 14))) + "\n" for _ in range(300))
code = "".join(("\t" * rnd.randint(0, 3)) + "if (x) { y(%d); }\n" % i if i % 5 else "\n" for i in range(300))
# less wraps what is wider than the screen and shows control bytes in reverse
wide = "".join(" ".join(rnd.choice(words) for _ in range(rnd.randint(0, 40))) +
               ("\x01\x7f" if i % 9 == 0 else "") + "\n" for i in range(300))
fails = 0


def say(what, why):
    global fails
    if why:
        fails += 1
        print("%s: %s" % (what, why))


def main():
    # every run waits on its program, not the cpu: all of them at once
    jobs = [("vi %dx%d seed %d" % (rows, cols, seed), (["vi", "t"], rows, cols, seed, [("t", text)], 120, VI_KEYS))
            for rows, cols, seed, text in ((24, 80, 1, prose), (48, 132, 2, code), (10, 40, 3, prose), (24, 80, 4, code))]
    jobs += [("%s %dx%d seed %d" % (" ".join(argv), rows, cols, seed),
              (argv, rows, cols, seed, [("t", wide), ("u", code)], 120, LESS_KEYS))
             for rows, cols, seed, argv in ((24, 80, 5, ["less", "t", "u"]), (48, 132, 6, ["less", "-N", "u", "t"]),
                                            (10, 40, 7, ["less", "-M", "t", "u"]), (24, 80, 8, ["less", "-S", "-I", "t"]))]
    # a status line wider than the screen wrapped on the bottom row and scrolled
    # the text up a line, the file's first line off the top
    name = "a-file-name-as-long-as-a-path-in-a-deep-tree.txt"
    jobs.append(("less -M on a name wider than 40 columns",
                 (["less", "-M", name], 10, 40, 9, [(name, prose)], 30, LESS_KEYS, None, prose.split("\n")[0][:40].rstrip())))
    # and what moving costs: twenty lines down at 24x80. drawn again, each line
    # costs most of a screen -- 10000 to 20000 bytes for twenty, ten seconds at
    # 19200 baud; scrolled, a line and a few bytes
    costs = [(argv[0], (argv, 24, 80, 0, [("t", prose)], 20, None, [key] * 20))
             for argv, key in ((["vi", "t"], "\x05"), (["less", "t"], "j"))]
    with concurrent.futures.ProcessPoolExecutor(len(jobs) + len(costs)) as pool:
        done = [pool.submit(run, *a) for _, a in jobs + costs]
        for (what, _), f in zip(jobs, done):
            say(what, f.result()[0])
        print("vi and less: every screen matched a redraw of itself" if not fails else "%d run(s) differed" % fails)
        for (what, _), f in zip(costs, done[len(jobs):]):
            why, cost = f.result()
            print("%s: twenty lines scrolled for %d bytes" % (what, cost))
            if why or cost > 4000:
                say("  " + what, "that is not scrolling%s" % (": " + why if why else " (over 4000)"))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
