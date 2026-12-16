#!/usr/bin/env python3
"""a write that does not fit: vi must say so, and ash must keep its history.

    fullcheck.py BUSYBOX

gate G46, for patches 0027 and 0028. vi and ash run on a pty.

vi: a 600-byte file grown past `ulimit -f 1` (512 bytes, SIGXFSZ ignored) is
a write cut short, as on a full disk. :w must say "File too large", and ZZ
"Write error: File too large" and stay in vi. before 0027, :w said
"'f' 1L, 0C" as if all was well and ZZ said nothing.

ash: with HISTSIZE=1 the history file is trimmed through HISTFILE.PID.new
once it holds more than 4 lines. that name is made a link to /dev/full, so
the trimmed copy cannot be written. the history must stay a file with every
line in it. before 0027 the copy was renamed over it all the same.

gzip: a 40000-byte random file under the same ulimit. gzip must fail and
leave the original and no .gz. before 0028 a cut-short f.gz stayed.
exit 0 when all hold.
"""
import os, pty, re, select, signal, sys, tempfile, time

if len(sys.argv) != 2:
    sys.exit("usage: fullcheck.py BUSYBOX")
bb = os.path.abspath(sys.argv[1])
tmp = tempfile.mkdtemp(prefix="fullcheck.")
env = dict(HOME=tmp, PS1="$ ", TERM="vt100", ENV="", LINES="24", COLUMNS="80",
           PATH=os.environ.get("PATH", "/bin"))


def spawn(argv, extra=None):
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(tmp)
        os.environ.clear()
        os.environ.update(env, **(extra or {}))
        os.execv(bb, argv)
    return pid, fd


def reader(fd):
    buf = [b""]

    def read_until(pat, secs=8):
        end = time.time() + secs
        while time.time() < end:
            if re.search(pat, buf[0]):
                return True
            r, _, _ = select.select([fd], [], [], 0.2)
            if r:
                try:
                    buf[0] += os.read(fd, 65536)
                except OSError:
                    break
        return bool(re.search(pat, buf[0]))
    return buf, read_until


def alive(pid):
    try:
        return os.waitpid(pid, os.WNOHANG)[0] == 0
    except ChildProcessError:
        return False


def kill(pid):
    try:
        os.kill(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
    except OSError:
        pass


bad = 0

# vi: a write cut short
with open(os.path.join(tmp, "f"), "w") as f:
    f.write(("a" * 59 + "\n") * 10)
pid, fd = spawn([bb, "ash", "-c", "trap '' XFSZ; ulimit -f 1; exec %s vi f" % bb])
buf, read_until = reader(fd)
read_until(rb"aaaa")
os.write(fd, b"Go" + b"b" * 1000 + b"\x1b")
time.sleep(0.3)
buf[0] = b""
os.write(fd, b":w\r")
if not read_until(rb"File too large"):
    print("fullcheck: vi :w did not say a write cut short failed")
    bad += 1
buf[0] = b""
os.write(fd, b"ZZ")
if not read_until(rb"Write error: File too large"):
    print("fullcheck: vi ZZ did not say a write cut short failed")
    bad += 1
if not alive(pid):
    print("fullcheck: vi ZZ left with the file cut short")
    bad += 1
os.write(fd, b":q!\r")
time.sleep(0.3)
kill(pid)
os.close(fd)

# ash: a history trim that cannot be written
hist = os.path.join(tmp, "h")
with open(hist, "w") as f:
    f.write("x1\nx2\nx3\n")
pid, fd = spawn([bb, "ash", "-i"], dict(HISTFILE=hist, HISTSIZE="1"))
buf, read_until = reader(fd)
read_until(rb"\$ $")
buf[0] = b""
os.write(fd, b'ln -s /dev/full "$HISTFILE.$$.new"\n')
read_until(rb"\$ $")
buf[0] = b""
os.write(fd, b"echo two\n")
read_until(rb"\$ $")
time.sleep(0.2)
kill(pid)
os.close(fd)
if os.path.islink(hist) or not os.path.isfile(hist):
    print("fullcheck: ash renamed a history copy it could not write over the history")
    bad += 1
else:
    with open(hist) as f:
        lines = f.read().split("\n")
    if "x1" not in lines or "echo two" not in lines:
        print("fullcheck: ash lost history lines to a trim that could not be written")
        bad += 1
if [n for n in os.listdir(tmp) if n.endswith(".new")]:
    print("fullcheck: ash left its unwritable history copy behind")
    bad += 1

# gzip: an output cut short
gz = os.path.join(tmp, "g")
os.mkdir(gz)
with open(os.path.join(gz, "f"), "wb") as f:
    f.write(os.urandom(40000))
pid = os.fork()
if pid == 0:
    os.chdir(gz)
    os.execv(bb, [bb, "ash", "-c", "trap '' XFSZ; ulimit -f 1; exec %s gzip f 2>/dev/null" % bb])
_, st = os.waitpid(pid, 0)
if os.waitstatus_to_exitcode(st) == 0:
    print("fullcheck: gzip said success on an output cut short")
    bad += 1
if sorted(os.listdir(gz)) != ["f"]:
    print("fullcheck: gzip left %s after an output cut short" % sorted(os.listdir(gz)))
    bad += 1
for n in os.listdir(gz):
    os.unlink(os.path.join(gz, n))
os.rmdir(gz)

for n in os.listdir(tmp):
    os.unlink(os.path.join(tmp, n))
os.rmdir(tmp)
sys.exit(1 if bad else 0)
