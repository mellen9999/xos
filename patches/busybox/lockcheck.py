#!/usr/bin/env python3
"""vlock with no password to check must ask for one, and open only on it.

    lockcheck.py BUSYBOX

gate G46, for patch 0029. vlock runs on a pty, which is no VT, as a user
whose password it cannot read (root on the stick: "x" and no shadow; a
build user: a shadow file it may not open). before 0029 vlock died on the
VT ioctl, and on a VT no input could ever open it. run as a user, vlock
runs under `unshare -r`, as root in a user namespace.

  - ^D at the first question leaves without locking, exit not 0
  - two different answers are asked again
  - the lock says "Terminal locked", refuses a wrong passphrase, and
    opens on the right one, exit 0
exit 0 when all hold.
"""
import os, pty, re, select, sys, time

if len(sys.argv) != 2:
    sys.exit("usage: lockcheck.py BUSYBOX")
bb = os.path.abspath(sys.argv[1])
bad = 0


def spawn():
    pid, fd = pty.fork()
    if pid == 0:
        # vlock wants root (it is setuid where it is not run as root);
        # a user namespace maps the build user to root without privilege
        if os.getuid() != 0:
            os.execvp("unshare", ["unshare", "-r", bb, "vlock"])
        os.execv(bb, [bb, "vlock"])
    buf = [b""]

    def until(pat, secs=8):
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
    return pid, fd, buf, until


def status(pid, secs=8):
    end = time.time() + secs
    while time.time() < end:
        p, st = os.waitpid(pid, os.WNOHANG)
        if p:
            return os.waitstatus_to_exitcode(st)
        time.sleep(0.1)
    os.kill(pid, 9)
    os.waitpid(pid, 0)
    return None


def fail(msg):
    global bad
    print("lockcheck: " + msg)
    bad += 1


# ^D: no lock
pid, fd, buf, until = spawn()
if not until(rb"passphrase for this lock"):
    fail("vlock did not ask for a passphrase with no password to check")
os.write(fd, b"\x04")
rc = status(pid)
if rc in (0, None) or re.search(rb"locked by", buf[0]):
    fail("^D at the question locked, or did not leave (rc %s)" % rc)
os.close(fd)

# a mismatch, then the lock, a wrong answer, the right one
pid, fd, buf, until = spawn()
until(rb"passphrase for this lock")
os.write(fd, b"tern\r")
until(rb"again: ")
os.write(fd, b"tarn\r")
if not until(rb"they differ"):
    fail("two different passphrases were not asked again")
buf[0] = b""
until(rb"passphrase for this lock")
os.write(fd, b"tern\r")
until(rb"again: ")
os.write(fd, b"tern\r")
if not until(rb"Terminal locked by"):
    fail("off a VT the terminal was not locked")
until(rb"[Pp]assword: ")
buf[0] = b""
os.write(fd, b"tarn\r")
if not until(rb"Incorrect password", 12):
    fail("a wrong passphrase was not refused")
if os.waitpid(pid, os.WNOHANG)[0]:
    fail("vlock left on a wrong passphrase")
else:
    until(rb"[Pp]assword: ", 12)
    os.write(fd, b"tern\r")
    rc = status(pid)
    if rc != 0:
        fail("the right passphrase did not open the lock (rc %s)" % rc)
os.close(fd)
sys.exit(1 if bad else 0)
