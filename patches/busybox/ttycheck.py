#!/usr/bin/env python3
"""stop or kill a program that took the terminal raw, and check the shell gets it back.

    ttycheck.py BUSYBOX

gate G46, for patch 0026. ash is run interactive on a pty, with job control.
a program that sets the terminal raw and is then killed by a signal, or
stopped with ^Z, never restores it, and a shell that does not put it back
leaves its user typing blind: no echo, no line editing, and nothing on the
screen to say why. so here: a program killed raw, then less stopped with ^Z.
after each, the shell's own stty must say icanon and echo. then fg, and less
must draw its page again and take a key without Enter.

patch 0030: the command of a $(...) killed by a signal. ash put back a state
saved for an earlier job, or as a fresh shell's first command one it had never
saved: all zeroes, no echo, speed 0. so, each in a fresh shell: a $(...) whose
command kills itself, and one stopped with ^C, must leave icanon and echo;
and after stty -echo, a killed $(...) must leave echo off. exit 0 when all hold.
"""
import os, pty, re, select, sys, tempfile, time

if len(sys.argv) != 2:
    sys.exit("usage: ttycheck.py BUSYBOX")
bb = os.path.abspath(sys.argv[1])
tmp = tempfile.mkdtemp(prefix="ttycheck.")
page = os.path.join(tmp, "page")
with open(page, "w") as f:
    for i in range(1, 200):
        f.write("line %d of the page\n" % i)

def shell():
    """a fresh ash -i on a pty of its own"""
    p, f = pty.fork()
    if p == 0:
        os.environ.update(HOME=tmp, PS1="$ ", TERM="vt100", ENV="", LINES="24", COLUMNS="80")
        os.execv(bb, [bb, "ash", "-i"])
    return p, f


pid, fd = shell()
buf = b""


def read_until(pat, secs=8):
    """everything the pty says until PAT shows, or the time runs out"""
    global buf
    end = time.time() + secs
    while time.time() < end:
        if re.search(pat, buf):
            return True
        r, _, _ = select.select([fd], [], [], 0.2)
        if r:
            try:
                buf += os.read(fd, 65536)
            except OSError:
                break
    return bool(re.search(pat, buf))


def send(s):
    os.write(fd, s.encode() if isinstance(s, str) else s)


def tty_sane(tag, n, words=("icanon", "echo"), lost="the shell was left without icanon and echo"):
    """ask the shell's terminal what it is now: SANE-2-N when it has both
    WORDS, as stty -a spells them. computed, so the line typed can never
    pass for it"""
    global buf
    buf = b""
    send("echo SANE-$(%s stty -a | %s tr -s ' ;' '\\n\\n' | %s grep -cx %s)-$((%d+1))\n"
         % (bb, bb, bb, " ".join("-e %s" % w for w in words), n))
    m = read_until(rb"SANE-\d-%d" % (n + 1)) and re.search(rb"SANE-(\d)-%d" % (n + 1), buf)
    if not m:
        print("ttycheck: %s: the shell never answered" % tag)
        return False
    if m.group(1) != b"2":
        print("ttycheck: %s: %s" % (tag, lost))
        return False
    return True


def fresh():
    """end the shell and start another: nothing run in it, nothing saved"""
    global pid, fd, buf
    try:
        os.kill(pid, 9)
        os.waitpid(pid, 0)
    except OSError:
        pass
    os.close(fd)
    pid, fd = shell()
    buf = b""
    read_until(rb"\$ $")


bad = 0
read_until(rb"\$ $")
# a raw program killed by a signal
send("%s sh -c '%s stty raw -echo; kill -9 $$'\n" % (bb, bb))
time.sleep(0.5)
bad += not tty_sane("killed raw", 1)
# less, stopped with ^Z
buf = b""
send("%s less %s\n" % (bb, page))
read_until(rb"line 2 of the page")
send(b"\x1a")
read_until(rb"Stopped|\$ $")
time.sleep(0.3)
bad += not tty_sane("less stopped", 2)
# fg: less draws its page again, and a key works without Enter
buf = b""
send("fg\n")
if not read_until(rb"line 2 of the page"):
    print("ttycheck: fg: less did not draw its page again")
    bad += 1
buf = b""
send("G")
if not read_until(rb"line 199 of the page", 4):
    print("ttycheck: fg: less did not take a key without Enter")
    bad += 1
send("q")
time.sleep(0.3)
send("exit\n")
time.sleep(0.3)
# 0030: a $(...) whose command is killed, as a shell's first command
fresh()
send("x=$(%s sh -c 'kill -9 $$')\n" % bb)
time.sleep(0.5)
bad += not tty_sane("killed $(...)", 3)
# the same by hand: ^C while a $(...) runs
fresh()
send("x=$(%s sleep 5)\n" % bb)
time.sleep(0.5)
send(b"\x03")
time.sleep(0.5)
bad += not tty_sane("^C in $(...)", 4)
# and an stty made since the last job stays made
send("%s stty -echo\n" % bb)
time.sleep(0.3)
send("x=$(%s sh -c 'kill -9 $$')\n" % bb)
time.sleep(0.5)
bad += not tty_sane("stty -echo, killed $(...)", 5, ("icanon", "-echo"),
                    "a killed $(...) undid the shell's stty -echo")
try:
    os.kill(pid, 9)
except OSError:
    pass
for f in os.listdir(tmp):
    os.unlink(os.path.join(tmp, f))
os.rmdir(tmp)
sys.exit(1 if bad else 0)
