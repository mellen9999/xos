#!/usr/bin/env python3
"""play every glass terminal busybox can meet, and check what it was sent.

    glasscheck.py BUSYBOX [ABDUCO]

gate G74. a glass terminal -- a vt52, an adm3a, a wyse or a televideo in
its own mode, a hazeltine -- reads no ANSI escape: ESC [ is two letters to
it, and the rest of the sequence prints as text. patch 0031 has busybox
draw there with each terminal's own codes (libbb/glass.c). here each one is
played from what terminfo says of it -- its cursor address, its moves, its
clears, its standout, whether its margin wraps at once -- and anything else
it is sent is a miss. vi and less are typed at and told to draw their
screen again, and the screen before must be the screen after; the shell's
line editor is typed at, a line edited and wrapped and recalled, and what
the terminal shows must be the line it holds; top, watch, clear, reset, ls
and hexedit must draw only what the terminal knows, and hexedit's rows must be
the file. dumb, which has no cursor to move, must be sent no escape at all.
given ABDUCO, an attach on each of them must send no escape either (its
patch 0001), and on a vt420 must still take the alternate screen. exit 0
when every terminal agrees.
"""
import concurrent.futures, fcntl, os, pty, random, re, select, shutil, struct, subprocess, sys, tempfile, termios, time

if len(sys.argv) not in (2, 3):
    sys.exit("usage: glasscheck.py BUSYBOX [ABDUCO]")
bb = os.path.abspath(sys.argv[1])
abduco = os.path.abspath(sys.argv[2]) if len(sys.argv) == 3 else None

# the terminals patch 0031 draws for: every one terminfo gives a cursor
# address that is not CSI (arsenal/build-terminfo.sh's none tier)
GLASS = ["vt52", "wy50", "wy60", "wy99gt", "wy120", "wy160", "wy325", "wy350", "tvi910", "tvi912",
         "tvi920c", "tvi925", "tvi950", "adm3a", "adm5", "h19", "hz1500", "ibm3151", "qvt101"]


def caps(term):
    """terminfo's entry for term: booleans, numbers and strings, padding out"""
    out = subprocess.run(["infocmp", "-1", "-I", term], capture_output=True, text=True, check=True).stdout
    b, n, s = set(), {}, {}
    for line in out.splitlines():
        line = line.strip().rstrip(",")
        if not line or line.startswith("#") or "|" in line:
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            s[k] = unescape(re.sub(r"\$<[0-9.*/]+>", "", v))
        elif "#" in line:
            k, v = line.split("#", 1)
            n[k] = int(v, 0)
        else:
            b.add(line)
    return b, n, s


def unescape(v):
    o, i = "", 0
    while i < len(v):
        c = v[i]
        if c == "\\":
            d = v[i + 1]
            if d in "eE": o += "\x1b"; i += 2
            elif d in "01234567":
                m = re.match(r"[0-7]{1,3}", v[i + 1:]).group()
                o += chr(int(m, 8) or 0x80); i += 1 + len(m)
            else:
                o += {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "s": " ", "l": "\n",
                      "^": "^", "\\": "\\", ",": ",", ":": ":"}[d]
                i += 2
        elif c == "^":
            d = v[i + 1]
            o += "\x7f" if d == "?" else chr(ord(d) & 0x1f); i += 2
        else:
            o += c; i += 1
    return o


def tparm(cap, p1, p2):
    """the parameter language, as far as these entries use it"""
    out, stack, i, prm, skip = "", [], 0, [p1, p2], False
    while i < len(cap):
        c = cap[i]
        if c != "%":
            if not skip:
                out += c
            i += 1
            continue
        d = cap[i + 1]
        i += 2
        if d == ";": skip = False; continue
        if d == "t":
            skip = not stack.pop(); continue
        if skip: continue
        if d == "p": stack.append(prm[int(cap[i]) - 1]); i += 1
        elif d == "'": stack.append(ord(cap[i])); i += 2
        elif d == "{":
            j = cap.index("}", i); stack.append(int(cap[i:j])); i = j + 1
        elif d == "+": b = stack.pop(); stack.append(stack.pop() + b)
        elif d == ">": b = stack.pop(); stack.append(int(stack.pop() > b))
        elif d == "c": out += chr(stack.pop() & 0xff)
        elif d == "d": out += str(stack.pop())
        elif d == "i": prm = [prm[0] + 1, prm[1] + 1]
        elif d == "?": pass
        else: raise ValueError("tparm: %%%s in %r" % (d, cap))
    return out


class Glass:
    """a terminal that knows exactly what its terminfo entry says it knows"""

    def __init__(self, term, rows, cols):
        b, n, s = caps(term)
        self.R, self.C = rows, cols
        self.xenl = "xenl" in b
        self.cells = [[(" ", 0)] * cols for _ in range(rows)]
        self.r = self.c = 0
        self.attr = 0
        self.wrap = False
        self.unknown = []
        self.pend = ""
        self.seq = {}
        for k in ("cuu1", "cuf1", "cub1", "el", "ed", "clear", "home", "smso", "rmso", "il1", "dl1", "bel"):
            if s.get(k):
                self.seq[s[k]] = k
        if "cup" in s:
            for r in range(rows):
                for c in range(cols):
                    self.seq.setdefault(tparm(s["cup"], r, c), ("cup", r, c))
        self.lead = {k[0] for k in self.seq if k[0] not in "\r\n\b\x07\t" and not k[0].isalnum()}
        self.longest = max((len(k) for k in self.seq), default=1)

    def blank(self):
        return [(" ", 0)] * self.C

    def lf(self):
        if self.r == self.R - 1:
            del self.cells[0]
            self.cells.append(self.blank())
        else:
            self.r += 1

    def put(self, ch):
        if self.wrap:
            self.c, self.wrap = 0, False
            self.lf()
        row = list(self.cells[self.r])
        row[self.c] = (ch, self.attr)
        self.cells[self.r] = row
        if self.c < self.C - 1:
            self.c += 1
        elif self.xenl:
            self.wrap = True
        else:  # the margin wraps at once, and at the bottom the screen scrolls
            self.c = 0
            self.lf()

    def do(self, k):
        self.wrap = False
        if isinstance(k, tuple):
            self.r, self.c = k[1], k[2]
        elif k == "cuu1": self.r = max(0, self.r - 1)
        elif k == "cuf1": self.c = min(self.C - 1, self.c + 1)
        elif k == "cub1": self.c = max(0, self.c - 1)
        elif k == "home": self.r = self.c = 0
        elif k in ("el", "ed"):
            row = list(self.cells[self.r])
            row[self.c:] = [(" ", 0)] * (self.C - self.c)
            self.cells[self.r] = row
            if k == "ed":
                for i in range(self.r + 1, self.R):
                    self.cells[i] = self.blank()
        elif k == "clear":
            self.cells = [self.blank() for _ in range(self.R)]
            self.r = self.c = 0
        elif k == "smso": self.attr = 1
        elif k == "rmso": self.attr = 0
        elif k == "il1":
            self.cells.insert(self.r, self.blank()); del self.cells[-1]; self.c = 0
        elif k == "dl1":
            del self.cells[self.r]; self.cells.append(self.blank()); self.c = 0

    def feed(self, data):
        s = self.pend + data.decode("latin-1")
        self.pend = ""
        i = 0
        while i < len(s):
            ch = s[i]
            if ch in self.lead or ch == "\x1b" or (ord(ch) < 32 and ch not in "\r\n\b\x07\t"):
                hit = None
                for L in range(min(self.longest, len(s) - i), 0, -1):
                    if s[i:i + L] in self.seq:
                        hit = s[i:i + L]
                        break
                if hit is None:
                    if len(s) - i < self.longest and any(k.startswith(s[i:]) for k in self.seq):
                        self.pend = s[i:]
                        return
                    if ch in self.lead and ch >= " " and ch != "\x7f":
                        self.put(ch)  # a hazeltine's ~ that leads nothing
                    else:
                        self.unknown.append(repr(s[i:i + 6]))
                    i += 1
                    continue
                self.do(self.seq[hit])
                i += len(hit)
                continue
            if ch == "\r": self.c, self.wrap = 0, False
            elif ch == "\n": self.wrap = False; self.lf()
            elif ch == "\b": self.c, self.wrap = max(0, self.c - 1), False
            elif ch == "\t": self.c, self.wrap = min(self.C - 1, (self.c // 8 + 1) * 8), False
            elif ch == "\x07": pass
            elif ch == "\x7f" or ord(ch) >= 0x80: self.unknown.append(repr(ch))
            else: self.put(ch)
            i += 1

    def lines(self):
        return ["".join(ch if not a else ch.upper() if ch.isalpha() else "#" for ch, a in row) for row in self.cells]


class Dumb:
    """cr, lf, bel and nothing else: any escape at all is a miss"""

    def __init__(self, rows, cols):
        self.out, self.unknown = "", []

    def feed(self, data):
        s = data.decode("latin-1")
        self.out += s
        for m in re.finditer(r"[\x00-\x06\x0b-\x0c\x0e-\x1f\x7f]", s):
            self.unknown.append(repr(s[m.start():m.start() + 6]))


def abduco_run(term):
    """an attach: the session's own output, and on a glass terminal nothing
    of abduco's"""
    t = Dumb(24, 80)
    pid, m, d = spawn([abduco, "-c", "g", bb, "sh", "-c", "echo attached; sleep 0.5"], term, 24, 80, [],
                      prog=abduco)
    drain(m, t, 1.5)
    finish(pid, d)
    alt = "\x1b[?1049h" in t.out
    if "attached" not in t.out:
        return "abduco on %s never showed the session: %r" % (term, t.out[-120:])
    if term == "vt420":
        return None if alt else "abduco on a vt420 took no alternate screen: %r" % t.out[:80]
    if t.unknown or "\x1b" in t.out:
        return "abduco on %s sent %r" % (term, t.out[:80])
    return None


def spawn(argv, term, rows, cols, files, env=None, prog=None):
    d = tempfile.mkdtemp()
    for name, text in files:
        with open(os.path.join(d, name), "w") as f:
            f.write(text)
    pid, m = pty.fork()
    if pid == 0:
        os.chdir(d)
        os.environ.clear()
        os.environ.update(TERM=term, LINES=str(rows), COLUMNS=str(cols), HOME=d, PATH="/nonexistent", **(env or {}))
        os.execv(prog or bb, argv)
    fcntl.ioctl(m, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    return pid, m, d


def drain(m, term, t, sent=None):
    end = time.time() + t
    while True:
        w = end - time.time()
        if w <= 0 or not select.select([m], [], [], w)[0]:
            return
        try:
            data = os.read(m, 65536)
        except OSError:
            return
        if not data:
            return
        if sent is not None:
            sent[0] += len(data)
        term.feed(data)
        end = time.time() + 0.08


def finish(pid, d):
    try:
        os.kill(pid, 9)
    except OSError:
        pass
    os.waitpid(pid, 0)
    shutil.rmtree(d)


def typed(m, term, k):
    for ch in k:
        os.write(m, ch.encode("latin-1"))
        drain(m, term, 0.15 if ch == "\x1b" else 0.02)
    drain(m, term, 0.1)


VI_KEYS = (["j"] * 8 + ["k"] * 5 + ["\x05"] * 6 + ["\x19"] * 5 +
           ["\x06", "\x02", "\x04", "\x15", "G", "gg", "H", "L", "M", "}", "{", "w", "b", "$", "0", "x",
            "dd", "p", "P", "u", "\x12", "ohi\x1b", "Onew\x1b", "J", ".", "n", "N", "*", "#", "z\r",
            "3j", "10j", "20k", "vjj\x1b", "yy", ">>", "/in\r", "?if\r", ":5\r", "80l", "3dd", "A tail\x1b",
            ":1,3d\r", "zt", "zb", ":nosuch\r", ":set flash\r"])
LESS_KEYS = (["j"] * 8 + ["k"] * 6 + ["e", "y", "\r"] * 2 +
             [" ", "f", "b", "w", "d", "u", "g", "G", "<", ">", "5e", "3y", "10\r",
              "40g", "50p", "/line\r", "n", "N", "?draw\r", "-N", "-S", "ma", "'a", ":n", ":p", "=", "/\r"])


def screen_run(term, argv, rows, cols, seed, files, keys, nkeys=70):
    """vi or less, typed at; every 7 keys the screen held must be the screen
    drawn from nothing"""
    redraw = "r" if argv[0] == "less" else "\x0c"
    t = Glass(term, rows, cols)
    rnd = random.Random(seed)
    pid, m, d = spawn(argv, term, rows, cols, files)
    bad, seq = None, []
    drain(m, t, 1.0)
    for n in range(nkeys):
        k = rnd.choice(keys)
        seq.append(k)
        typed(m, t, k)
        if n % 7 == 6 or n == nkeys - 1:
            before = t.lines()[:-1]
            typed(m, t, redraw)
            drain(m, t, 0.3)
            after = t.lines()[:-1]
            if before != after:
                bad = "after %r the screen and a redraw of it differ:\n%s" % (seq[-8:], "\n".join(
                    "    held  %r\n    drawn %r" % (a, b) for a, b in zip(before, after) if a != b))
                break
        if t.unknown:
            bad = "sent what %s does not know: %s" % (term, sorted(set(t.unknown))[:6])
            break
    finish(pid, d)
    return bad


def shell_run(term, rows, cols):
    """the line editor: type, wrap, delete, recall, kill; what the terminal
    shows of the line must be the line"""
    t = Glass(term, rows, cols)
    pid, m, d = spawn(["sh", "-i"], term, rows, cols, [], {"PS1": "P> ", "ENV": "/nonexistent"})
    drain(m, t, 0.8)
    bad = None
    long_ = " ".join("word%d" % i for i in range(30))  # wraps at 80, twice at 40

    def shown():
        # the input: from the last row above the cursor the prompt starts
        # on, down to the first blank row
        L = t.lines()
        for i in range(t.r, -1, -1):
            if L[i].startswith("P>"):
                j = i + 1
                while j < len(L) and L[j].strip():
                    j += 1
                return "".join(L[i:j]).rstrip()
        return None

    steps = [
        ("echo short", "P> echo short"),
        ("\x7f\x7f\x7f", "P> echo sh"),
        ("ort " + long_, "P> echo short " + long_),
        ("\x7f" * 12, "P> echo short " + long_[:-12]),
        ("\x15", "P>"),                              # ^U
        ("echo one\r", None),
        ("echo a-longer-line-than-the-last\r", None),
        ("\x1bk", "P> echo a-longer-line-than-the-last"),  # vi mode: k recalls
        ("k", "P> echo one"),
        ("j", "P> echo a-longer-line-than-the-last"),
        ("0wD", "P> echo"),
        ("A" + long_ + "\x1b", "P> echo " + long_),
        ("0w", "P> echo " + long_),
        ("dw", "P> echo " + long_[len("word0 "):]),
        ("\x0c", "P> echo " + long_[len("word0 "):]),
    ]
    typed(m, t, "set -o vi\r")
    drain(m, t, 0.3)
    typed(m, t, "\x0c")
    for k, want in steps:
        typed(m, t, k)
        drain(m, t, 0.2)
        if t.unknown:
            bad = "after %r, sent what %s does not know: %s" % (k, term, sorted(set(t.unknown))[:6])
            break
        if want is not None:
            got = shown()
            if got != want:
                bad = "after %r the line shows %r, not %r" % (k, got, want)
                break
    finish(pid, d)
    return bad


def hexedit_run(term, rows, cols):
    t = Glass(term, rows, cols)
    data = bytes(range(256)) * 16
    d0 = tempfile.mkdtemp()
    path = os.path.join(d0, "f")
    with open(path, "wb") as f:
        f.write(data)
    pid, m, d = spawn(["hexedit", path], term, rows, cols, [])
    bad = None
    drain(m, t, 0.8)
    rnd = random.Random(74)
    keys = ["\x1b[B"] * 6 + ["\x1b[A"] * 6 + ["\x1b[C"] * 3 + ["\x1b[D"] * 3 + ["\x1b[6~", "\x1b[5~"]
    for n in range(60):
        os.write(m, rnd.choice(keys).encode())
        drain(m, t, 0.05)
        if t.unknown:
            bad = "sent what %s does not know: %s" % (term, sorted(set(t.unknown))[:6])
            break
        for line in t.lines():
            mm = re.match(r"([0-9a-f]{8}) ((?:[0-9A-F]{2} ){16})", line)
            if mm:
                off = int(mm.group(1), 16)
                want = " ".join("%02X" % x for x in data[off:off + 16]) + " "
                if mm.group(2) != want:
                    bad = "a row shows %r, the file has %r there" % (line[:60], want)
                    break
            elif line.strip():
                bad = "a row that is no row of the file: %r" % line
                break
        if bad:
            break
    finish(pid, d)
    shutil.rmtree(d0)
    return bad


def tools_run(term, rows, cols):
    """top, watch, clear, reset, ls: only codes the terminal knows"""
    for argv, keys, wait in ((["top", "-d", "1"], "q", 1.5), (["watch", "-n", "1", "echo", "hi"], "\x03", 1.5),
                             (["clear"], "", 0.3), (["reset"], "", 0.5), (["ls", "-a", "/"], "", 0.3)):
        t = Glass(term, rows, cols)
        pid, m, d = spawn(argv, term, rows, cols, [])
        drain(m, t, wait)
        shown = t.lines()
        if keys:
            typed(m, t, keys)
        finish(pid, d)
        if t.unknown:
            return "%s sent what %s does not know: %s" % (argv[0], term, sorted(set(t.unknown))[:6])
        if argv[0] == "top" and not shown[0].startswith("Mem:"):
            return "top's screen does not start at the top: %r" % shown[:2]
        if argv[0] == "watch" and not (shown[0].startswith("Every 1") and shown[2].startswith("hi")):
            return "watch drew %r" % shown[:3]
    return None


def dumb_run():
    """dumb: no cursor to move. the shell edits in the kernel's own way, vi
    and hexedit say why they cannot run, less pages, top prints one screen,
    and not one escape goes out"""
    rows, cols = 24, 80
    text = "".join("line %d\n" % i for i in range(60))
    out = []
    for argv, keys, check in (
            (["sh", "-i"], "echo hel\x7flo\r", lambda o: "helo" in o),
            (["vi", "t"], "", lambda o: "no cursor to move" in o),
            (["hexedit", "t"], "", lambda o: "no cursor to move" in o),
            (["less", "t"], " q", lambda o: "line 30" in o and "--less--" in o and "line 59" not in o),
            (["top"], "", lambda o: "Mem:" in o),
            (["clear"], "", lambda o: o == ""),
            (["ls", "-a", "/"], "", lambda o: "proc" in o)):
        t = Dumb(rows, cols)
        pid, m, d = spawn(argv, "dumb", rows, cols, [("t", text)], {"PS1": "P> ", "ENV": "/nonexistent"})
        drain(m, t, 0.8)
        for ch in keys:
            os.write(m, ch.encode())
            drain(m, t, 0.2)
        drain(m, t, 0.5)
        finish(pid, d)
        if t.unknown:
            out.append("dumb: %s sent %s" % (argv[0], sorted(set(t.unknown))[:6]))
        elif not check(t.out):
            out.append("dumb: %s showed %r" % (argv[0], t.out[-200:]))
    return out


fails = 0


def say(what, why):
    global fails
    if why:
        fails += 1
        print("%s: %s" % (what, why))


def main():
    rnd = random.Random(74)
    words = "the a line of text that vi will scroll and draw again if it must do so".split()
    prose = "".join(" ".join(rnd.choice(words) for _ in range(rnd.randint(0, 14))) + "\n" for _ in range(200))
    code = "".join(("\t" * rnd.randint(0, 3)) + "if (x) { y(%d); }\n" % i if i % 5 else "\n" for i in range(200))
    wide = "".join(" ".join(rnd.choice(words) for _ in range(rnd.randint(0, 30))) +
                   ("\x01" if i % 9 == 0 else "") + "\n" for i in range(200))
    jobs = []
    for i, term in enumerate(GLASS):
        jobs.append(("%s vi" % term, screen_run, (term, ["vi", "t"], 24, 80, i, [("t", prose if i % 2 else code)], VI_KEYS)))
        jobs.append(("%s less" % term, screen_run, (term, ["less", "t", "u"], 24, 80, 100 + i, [("t", wide), ("u", code)], LESS_KEYS)))
        jobs.append(("%s shell" % term, shell_run, (term, 24, 80 if i % 2 else 40)))
        jobs.append(("%s hexedit" % term, hexedit_run, (term, 24, 80)))
        jobs.append(("%s top watch clear reset ls" % term, tools_run, (term, 24, 80)))
    with concurrent.futures.ProcessPoolExecutor(min(32, len(jobs))) as pool:
        done = [(what, pool.submit(fn, *a)) for what, fn, a in jobs]
        dumb = pool.submit(dumb_run)
        if abduco:
            done += [("%s abduco" % term, pool.submit(abduco_run, term)) for term in GLASS + ["dumb", "vt420"]]
        for what, f in done:
            say(what, f.result())
        for why in dumb.result():
            say("dumb", why)
    print("glass terminals: %d terminals, every screen what it holds" % len(GLASS) if not fails else "%d run(s) failed" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
