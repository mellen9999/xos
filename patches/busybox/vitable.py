#!/usr/bin/env python3
"""type a table of keys into an editor and say where it answers differently.

    vitable.py EDITOR TABLE

EDITOR is a busybox, whose vi is run, or a vim. each row of TABLE is a text,
the keys to type into it, and the file that must be left behind (the format
is at the top of 0003-vi-does-vim-keys.table). exit 0 when every row agrees.

two uses. gate G70 runs it on the busybox a build just made: the vi patch is
right when its vi leaves what the table says. and anyone can run it on vim,
to see that the table is vim's own answer and nobody's opinion:

    docker run --rm -v "$PWD/patches/busybox:/t:ro" alpine:3.20 sh -c \\
      'apk add -q vim python3 && python3 /t/vitable.py /usr/bin/vim /t/0003-vi-does-vim-keys.table'

the keys are typed at a terminal, one at a time, the way fingers send them.
feeding them as a script would not do: vim takes a whole script as one step
for `u`, and vi reads an ESC with a key right behind it as an arrow key.
"""
import fcntl, os, pty, select, shutil, struct, sys, tempfile, termios, time

if len(sys.argv) != 3:
    sys.exit("usage: vitable.py EDITOR TABLE")
editor, table = sys.argv[1], sys.argv[2]
ESC = b"\x1b"
HUNG = b"<it hung>"
if os.path.basename(editor).startswith("vim"):
    # no vimrc, no viminfo, no swap file, and an ESC that is an ESC at once
    argv = ["vim", "-u", "NONE", "-i", "NONE", "-N", "-n", "--cmd", "set ttimeout ttimeoutlen=0"]
else:
    argv = ["busybox", "vi"]    # busybox picks its applet by the name it is run as

def unesc(s):
    out = bytearray(); i = 0
    while i < len(s):
        if s[i] != "\\":
            out.append(ord(s[i])); i += 1
        elif s[i + 1] == "x":
            out.append(int(s[i + 2:i + 4], 16)); i += 4
        else:
            out.append({"n": 10, "t": 9, "e": 27, "r": 13, "\\": 92}[s[i + 1]]); i += 2
    return bytes(out)

rows = []
for n, line in enumerate(open(table, encoding="ascii"), 1):
    line = line.rstrip("\n")
    if not line or line.startswith("#"): continue
    f = line.split("\t")
    if len(f) != 3: sys.exit("%s:%d: not three fields" % (table, n))
    rows.append((n, f[0], unesc(f[0]), unesc(f[1]), unesc(f[2])))
if len(rows) < 200: sys.exit("%s: %d rows -- the table was cut short" % (table, len(rows)))

def drain(fd, quiet, until):
    """read what the editor draws until it has been quiet for that long"""
    while time.time() < until:
        if not select.select([fd], [], [], quiet)[0]: return True
        try:
            if not os.read(fd, 65536): return False
        except OSError: return False
    return False

def run(path, text, keys, slow):
    with open(path, "wb") as f: f.write(text)
    pid, fd = pty.fork()
    if pid == 0:
        fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        # what is left in the file is checked, not the screen; but a dumb
        # terminal has no screen to edit on, and vi (0031) says so and stops
        os.environ["TERM"] = "vt100"
        os.execv(editor, argv + [path])
    # an editor that draws without end is cut off here, not waited on
    until = time.time() + 20 * slow
    alive = drain(fd, 0.15 * slow, until)
    # vi waits 50ms after an ESC to see whether it begins an arrow key, and
    # drops what arrives with it: each ESC goes alone, then a pause. after
    # the row's keys an @ is typed, to show where the cursor ended, and :wq
    for i, part in enumerate((keys + ESC + b"i@" + ESC + b":wq\r").split(ESC)):
        if i and alive:
            os.write(fd, ESC); alive = drain(fd, 0.09 * slow, until)
        for j in range(len(part)):
            if not alive: break
            os.write(fd, part[j:j + 1]); alive = drain(fd, 0.004 * slow, until)
    end = min(time.time() + 5, until + 1)
    while time.time() < end:
        drain(fd, 0.05, end)
        if os.waitpid(pid, os.WNOHANG)[0]: break
    else:
        os.kill(pid, 9); os.waitpid(pid, 0); os.close(fd)
        return HUNG
    os.close(fd)
    with open(path, "rb") as f: return f.read()

tmp = tempfile.mkdtemp()
r, w = os.pipe()
jobs = min(8, os.cpu_count() or 1)
kids = []
for k in range(jobs):
    pid = os.fork()
    if pid: kids.append(pid); continue
    os.close(r)
    for n, shown, keys, text, want in rows[k::jobs]:
        # a loaded machine can be late past a pause: ask again, slower, before
        # calling a row wrong. an editor that hung is asked once more and then
        # believed: a machine that stalled looks the same from here, and a vi
        # that spins must not cost a minute a row
        slows, hangs = [1, 3, 8], 0
        while slows:
            got = run("%s/%d" % (tmp, n), text, keys, slows[0])
            if got == want: break
            if got == HUNG:
                hangs += 1
                if hangs == 2: break
            else:
                slows.pop(0)
        if got != want:
            os.write(w, ("%d\t%s\t%.300r\n" % (n, shown, got)).encode())
    os._exit(0)
os.close(w)
bad = b""
while True:
    b = os.read(r, 65536)
    if not b: break
    bad += b
ok = all(os.waitpid(p, 0)[1] == 0 for p in kids)
shutil.rmtree(tmp, ignore_errors=True)
for line in sorted(bad.decode().splitlines(), key=lambda s: int(s.split("\t")[0])):
    n, keys, got = line.split("\t", 2)
    sys.stderr.write("    %s:%s: after %s it left %s\n" % (table, n, keys, got))
if ok and not bad:
    print("%d rows, all as the table says" % len(rows))
sys.exit(0 if ok and not bad else 1)
