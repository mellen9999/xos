#!/usr/bin/env python3
"""the carried tools on a terminal that reads no ANSI escape.

    unshare -rnm toolglass.py [ARSENAL_DIR]

each tool the arsenal carries is run on a pty the way xexec runs it -- its
terminfo and no other, its nmap data, its magic db, NO_COLOR where /etc/shrc
says the terminal reads no CSI, and the flags its ref page names for such a
terminal -- with no network at all (the namespaces unshare gives it). a tool
that only prints is run on a wyse 60 in its own mode, a vt52, an adm-3a, an
hp2621 and dumb, and must send none of them an escape. a curses tool is run
on every glass terminal and the hp2621, and must send each only the codes
its terminfo entry holds. the few that need an ANSI terminal whatever they
are told are named, with what to use instead, and not run. exit 0 when
every tool agrees. ARSENAL_DIR is the staging provision copies from,
arsenal/ in the main checkout.
"""
import concurrent.futures, fcntl, importlib.util, json, os, pty, re, select, shutil
import signal, struct, subprocess, sys, tempfile, termios, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True  # no __pycache__ left in the tree
spec = importlib.util.spec_from_file_location("glasscheck", os.path.join(HERE, "..", "patches", "busybox", "glasscheck.py"))
gc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gc)

A = None  # the staging, set by main()
PLAIN_TERMS = ["wy60", "vt52", "adm3a", "hp2621", "dumb"]
CURSES_TERMS = gc.GLASS + ["hp2621"]

# what needs an ANSI terminal whatever it is told, what to use there, and the
# ref pages that must say so
NEEDS_ANSI = [
    ("links (its screen)", "links -dump URL prints the page as text", ["links"]),
    ("radare2's shell and visual mode", "r2 -e scr.color=0 -qc 'CMDS' FILE runs the same commands",
     ["radare2", "r2"]),
    ("ligolo-proxy's console", "drive it from an ssh session on a terminal that reads ANSI", ["ligolo-proxy"]),
]

SHRC = open(os.path.join(HERE, "..", "overlay", "etc", "shrc")).read()
NOCSI_SH = re.search(r'^_NOCSI=.*?\n_ANSIKIN=.*?\n', SHRC, re.M).group(0) + \
    re.search(r'^_nocsi\(\) \{.*?^\}\n', SHRC, re.S | re.M).group(0)


def nocsi(term):
    """/etc/shrc's own answer, so this holds what the shell would set"""
    return subprocess.run(["sh", "-c", NOCSI_SH + '_nocsi "$1"', "_", term]).returncode == 0


def run(argv, term, keys=(), wait=1.5, files=(), path="/usr/bin:/bin", rows=24, cols=80):
    d = tempfile.mkdtemp()
    for name, text in files:
        with open(os.path.join(d, name), "w") as f:
            f.write(text)
    env = {"TERM": term, "HOME": d, "PATH": path, "LINES": str(rows), "COLUMNS": str(cols),
           "TERMINFO_DIRS": os.path.join(A, "terminfo"), "NMAPDIR": os.path.join(A, "nmapdata"),
           "MAGIC": os.path.join(A, "file.mgc"), "SSL_CERT_FILE": os.path.join(A, "cacert.pem")}
    if nocsi(term):
        env["NO_COLOR"] = "1"
    pid, m = pty.fork()
    if pid == 0:
        try:
            # the stick has no terminfo and no library cache of its own: a
            # curses tool finds only the carried entries, as it would there,
            # and python's ctypes no host library
            os.unshare(os.CLONE_NEWNS)
            for t in ("/usr/share/terminfo", "/etc/terminfo", "/lib/terminfo", "/usr/lib/terminfo"):
                if os.path.isdir(t) and not os.path.islink(t):
                    subprocess.run(["mount", "-t", "tmpfs", "-o", "ro", "none", t], check=True)
            if os.path.exists("/etc/ld.so.cache"):
                subprocess.run(["mount", "--bind", "/dev/null", "/etc/ld.so.cache"], check=True)
            os.chdir(d)
            os.environ.clear()
            os.environ.update(env)
            os.execv(argv[0], argv)
        finally:
            os._exit(127)
    fcntl.ioctl(m, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    out = b""

    def drain(t):
        nonlocal out
        end = time.time() + t
        while True:
            w = end - time.time()
            if w <= 0 or not select.select([m], [], [], w)[0]:
                return
            try:
                c = os.read(m, 65536)
            except OSError:
                return
            if not c:
                return
            out += c

    drain(wait)
    for k in keys:
        os.write(m, k.encode("latin-1"))
        drain(0.4)
    drain(0.3)
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass
    os.waitpid(pid, 0)
    os.close(m)
    shutil.rmtree(d)
    return out


def escapes(out):
    s = out.decode("latin-1")
    return sorted({repr(s[m.start():m.start() + 8]) for m in re.finditer(r"[\x00-\x06\x0b\x0c\x0e-\x1f\x7f]", s)})


KNOWN = r"""
import curses, itertools, json, re, sys
term, rows, cols = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
curses.setupterm(term)
out = set()
for cap in [l.split("=")[0].strip() for l in sys.stdin.read().split(",") if "=" in l]:
    v = curses.tigetstr(cap)
    if not v:
        continue
    if b"%" not in v:
        out.add(v)
    elif cap == "sgr":
        for ps in itertools.product((0, 1), repeat=9):
            out.add(curses.tparm(v, *ps))
    elif cap in ("cup", "mrcup"):
        for r in range(rows):
            for c in range(cols):
                out.add(curses.tparm(v, r, c))
    elif cap == "csr":
        for a in range(rows):
            for b in range(a, rows):
                out.add(curses.tparm(v, a, b))
    else:
        for n in range(max(rows, cols) + 1):
            try:
                out.add(curses.tparm(v, n))
            except curses.error:
                pass
# padding is time, not a code: ncurses sends it as NULs
print(json.dumps(sorted({re.sub(rb"\$<[0-9.*/]+>", b"", x).decode("latin-1") for x in out} - {""})))
"""


def known(term, rows=24, cols=80):
    """every string terminfo's entry for term can send, parameters filled
    (a process of its own: curses sets one terminal up per process)"""
    caps = subprocess.run(["infocmp", "-1", "-I", term], capture_output=True, text=True, check=True).stdout
    got = subprocess.run([sys.executable, "-c", KNOWN, term, str(rows), str(cols)], input=caps,
                         capture_output=True, text=True, check=True)
    return set(json.loads(got.stdout))


def strangers(out, caps):
    """what in out is an escape or control the entry does not hold"""
    s = out.decode("latin-1")
    lead = {}
    for k in caps:
        lead.setdefault(k[0], []).append(k)
    for k in lead:
        lead[k].sort(key=len, reverse=True)
    bad, i = set(), 0
    while i < len(s):
        ch = s[i]
        # a code can open on a printable lead (a hazeltine's ~), so the
        # terminal's own codes are looked for first
        hit = next((k for k in lead.get(ch, ()) if s.startswith(k, i)), None)
        if hit:
            i += len(hit)
            continue
        # NUL is padding: a terminal that needs time to clear is given it
        if ch in "\r\n\t\b\x07\x00" or " " <= ch < "\x7f" or ord(ch) >= 0xa0:
            i += 1
            continue
        bad.add(repr(s[i:i + 8]))
        i += 1
    return sorted(bad)


def plain(name, argv, keys=(), wait=1.5, files=(), path="/usr/bin:/bin"):
    """a tool that prints: no escape on any of the terminals"""
    bad = []
    for term in PLAIN_TERMS:
        e = escapes(run(argv, term, keys, wait, files, path))
        if e:
            bad.append("%s on %s sent %s" % (name, term, e[:4]))
    return bad


def drawn(name, argv, keys=(), wait=2.0, files=(), path="/usr/bin:/bin"):
    """a curses tool: on each terminal only that terminal's own codes"""
    bad = []
    for term in CURSES_TERMS:
        e = strangers(run(argv, term, keys, wait, files, path), known(term))
        if e:
            bad.append("%s on %s sent what it does not know: %s" % (name, term, e[:4]))
    return bad


def _init(a):
    global A
    A = a


def main():
    global A
    A = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else HERE)
    t = lambda *p: os.path.join(A, *p)
    py = t("python", "bin", "python3")
    words = [("w", "a\nb\nadmin\n"), ("l", "example.invalid\n")]
    blob = [("f", "x" * 100000), ("g", "")]
    # name, argv, keys, wait, files, PATH. python's runs see no host library
    # (an empty PATH: no ldconfig, gcc or ld for ctypes to find one with)
    prints = [
        ("ffuf -s", [t("ffuf"), "-s", "-u", "http://127.0.0.1:9/FUZZ", "-w", "w"], (), 2.5, words),
        ("gobuster --nc --np", [t("gobuster"), "dir", "-u", "http://127.0.0.1:9/", "-w", "w", "--nc", "--np"], (), 2.5, words),
        ("httpx -nc", [t("httpx"), "-duc", "-nc", "-u", "127.0.0.1:9"], (), 3, ()),
        ("nuclei -nc", [t("nuclei"), "-duc", "-nc", "-u", "http://127.0.0.1:9", "-t", "w"], (), 3, words),
        ("subfinder -nc", [t("subfinder"), "-duc", "-nc", "-d", "example.invalid"], (), 2, ()),
        ("dnsx -nc", [t("dnsx"), "-duc", "-nc", "-l", "l"], (), 2, words),
        ("chisel", [t("chisel"), "server", "-p", "8999"], (), 1.5, ()),
        ("pspy", [t("pspy")], (), 1.5, ()),
        ("ligolo-agent", [t("ligolo-agent"), "-h"], (), 1, ()),
        ("age", [t("age"), "--version"], (), 0.5, ()),
        ("masscan", [t("masscan"), "-p9", "127.0.0.1", "--rate", "10"], (), 1, ()),
        ("nmap", [t("nmap"), "-sT", "-Pn", "-p9", "127.0.0.1"], (), 3, ()),
        ("tcpdump", [t("tcpdump"), "--version"], (), 0.5, ()),
        ("socat", [t("socat"), "-V"], (), 0.5, ()),
        ("whois", [t("whois"), "--version"], (), 0.5, ()),
        ("hydra", [t("hydra"), "-l", "a", "-p", "b", "127.0.0.1", "ftp"], (), 1.5, ()),
        ("john", [t("john", "john"), "--test=1", "--format=raw-md5"], (), 4, ()),
        ("jq", [t("jq"), ".", "j"], (), 0.5, [("j", '{"a": [1, "x", null]}\n')]),
        ("rg", [t("rg"), "-n", "line", "f"], (), 0.5, [("f", "a line\nanother line\n")]),
        ("zstd", [t("zstd"), "-f", "f"], (), 0.5, blob),
        ("ddrescue -q", [t("ddrescue"), "-q", "-f", "f", "g", "map"], (), 1.5, blob),
        ("strace", [t("strace"), "-V"], (), 0.5, ()),
        ("smartctl", [t("smartctl"), "-V"], (), 0.5, ()),
        ("file", [t("file"), "f"], (), 0.5, [("f", "#!/bin/sh\necho\n")]),
        ("binwalk", [t("binwalk"), "f"], (), 2, [("f", "x" * 1000 + "\x1f\x8b\x08" + "y" * 1000)]),
        ("mandoc", [t("mandoc"), "-T", "utf8", "p.1"], (), 0.5,
         [("p.1", ".TH P 1\n.SH NAME\np \\- a page\n.SH DESCRIPTION\n\\fBbold\\fR and \\fIit\\fR\n")]),
        ("minisign", [t("minisign"), "-v"], (), 0.5, ()),
        ("rsync", [t("rsync"), "-a", "--progress", "f", "d/"], (), 1, blob),
        ("qrencode -t utf8", [t("qrencode"), "-t", "utf8", "hi"], (), 0.5, ()),
        ("mutool", [t("mutool"), "-v"], (), 0.5, ()),
        ("kiwix-search", [t("kiwix-search"), "--version"], (), 0.5, ()),
        ("radare2 -qc", [t("radare2"), "-e", "scr.color=0", "-qc", "pd 5", "/bin/true"], (), 2, ()),
        ("links -dump", [t("links"), "-dump", "p.html"], (), 1, [("p.html", "<h1>hi</h1><p>text</p>")]),
        ("cc", [t("cc", "cc"), "-v"], (), 0.5, ()),
        ("python", [py, "-c", "print(1)"], (), 1, (), "/nonexistent"),
        ("python's prompt", [py], ("1+1\r", "exit()\r"), 1.5, (), "/nonexistent"),
        ("sqlmap", [py, t("sqlmap", "sqlmap.py"), "-u", "http://127.0.0.1:9/?id=1", "--batch"], (), 4, (), "/nonexistent"),
        ("impacket", [py, t("impacket", "secretsdump.py"), "-h"], (), 2, (), "/nonexistent"),
    ]
    img = [("img", "\0" * 65536)]
    screens = [
        ("testdisk", [t("testdisk"), "img"], ("\r", "q", "q", "q"), 2, img),
        ("photorec", [t("photorec"), "img"], ("\r", "q", "q", "q"), 2, img),
        ("dvtm", [t("dvtm")], ("echo hi\r", "exit\r"), 2, ()),
    ]
    missing = [j[0] for j in prints + screens if not os.path.exists(j[1][0]) or
               any(a.startswith(A) and not os.path.exists(a) for a in j[1][1:2])]
    if missing:
        sys.exit("toolglass: not staged in %s: %s" % (A, ", ".join(missing)))
    # what a glass terminal needs is said where the school sends the learner:
    # each flag a tool is run with here on its ref page, and that a tool needs
    # ANSI on each of its pages
    def page(tool):
        f = os.path.join(HERE, "ref", tool)
        return open(f).read() if os.path.exists(f) else None
    unsaid = []
    for name in [j[0] for j in prints]:
        tool, *flags = name.split()
        text = page(tool)
        unsaid += ["arsenal/ref/%s names no %s" % (tool, f) for f in flags
                   if text is not None and f.startswith("-") and f not in text]
    for what, instead, pages in NEEDS_ANSI:
        unsaid += ["arsenal/ref/%s does not say it needs a terminal that reads ANSI" % p
                   for p in pages if "reads ANSI" not in (page(p) or "")]
    for why in unsaid:
        print(why)
    fails = len(unsaid)
    # fresh workers, handed the staging (a fork of this process could inherit
    # a lock one of the pool's threads holds)
    with concurrent.futures.ProcessPoolExecutor(16, initializer=_init, initargs=(A,)) as pool:
        done = [(j[0], pool.submit(plain, *j)) for j in prints] + [(j[0], pool.submit(drawn, *j)) for j in screens]
        for name, f in done:
            for why in f.result():
                fails += 1
                print(why)
    for what, instead, pages in NEEDS_ANSI:
        print("needs ANSI: %s -- %s" % (what, instead))
    print("%d tools, %d terminals: %s" % (len(prints) + len(screens), len(CURSES_TERMS),
                                         "every one plain where it must be" if not fails else "%d miss(es)" % fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
