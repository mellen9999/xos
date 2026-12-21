#!/usr/bin/env python3
# termcheck.py BUSYBOX -- gate G71: a serial line knows its terminal.
#
# init's serial_ask is run under the ash the stick ships, on a pty, against a
# stand-in terminal that answers (or does not) as each real one does: the
# model it says it is, and where the cursor stopped when sent to 999;999.
# then /etc/shrc's term verb, the same way, on a line named as a serial one
# and on one that is not. then the lists of terminal names -- the
# terminfo the arsenal ships, learn's table, term's names, and the two lists
# of every other name terminfo knows -- held to each other. and learn's ui on
# a name it has never heard of: plain, unless the terminal answers where its
# cursor is. run from the repo root. prints each
# miss, exits 1 on any.
import os, pty, re, select, subprocess, sys, tempfile, time

bb = sys.argv[1]
bad = 0


def miss(what):
    global bad
    bad += 1
    print('    ' + what)


def fns(path, names):
    src = open(path).read()
    return ''.join(re.search(r'^%s\(\) \{.*?^\}\n' % n, src, re.S | re.M).group(0) for n in names)


# -- serial_ask: name, pinned, size given, DA2 answer, DA1 answer, CPR answer, term, size
# serial_ask asks /etc/shrc's _nocsi about a pinned name: here, this tree's
ask = fns('init', ('serial_reply', 'serial_ask')).replace('/etc/shrc', os.path.abspath('overlay/etc/shrc'))
WIPE = b'\r' + b' ' * 40 + b'\r'
cases = [
    ('vt420', '', '', '\x1b[>41;10;0c', None, '\x1b[48;132R', 'vt420', '48 132'),
    ('wyse 520 as a vt420', '', '', '\x1b[>99;1;0c', '\x1b[?64;1;2;6;8;9;15;18;21;22c', '\x1b[24;80R', 'vt420', '24 80'),
    ('vt320', '', '', '\x1b[>24;1;0c', None, '\x1b[24;80R', 'vt320', '24 80'),
    ('vt525 at 72x160', '', '', '\x1b[>65;1;0c', None, '\x1b[72;160R', 'vt525', '72 160'),
    ('vt340', '', '', '\x1b[>19;1;0c', None, '\x1b[24;80R', 'vt340', '24 80'),
    ('vt240: no terminfo, its class', '', '', '\x1b[>2;1;0c', '\x1b[?62;1;2c', '\x1b[24;80R', 'vt220', '24 80'),
    ('vt102', '', '', None, '\x1b[?6c', '\x1b[24;80R', 'vt102', '24 80'),
    ('vt100', '', '', None, '\x1b[?1;2c', None, 'vt100', '24 80'),
    ('silent: as before', '', '', None, None, None, 'vt320', '24 80'),
    ('pinned: no model asked', 'vt220', '', '\x1b[>41;10;0c', None, '\x1b[36;80R', 'vt320', '36 80'),
    ('pinned and sized: nothing asked', 'wy60', '30 100', '\x1b[>41;10;0c', None, '\x1b[48;132R', 'vt320', '30 100'),
    ('a size that stopped nowhere', '', '', '\x1b[>41;10;0c', None, '\x1b[999;999R', 'vt420', '24 80'),
    ('garbage', '', '', 'z' * 64, None, 'R', 'vt320', '24 80'),
    ('pinned, no ANSI: asked nothing', 'wy60', '', '\x1b[>41;10;0c', None, '\x1b[48;132R', 'vt320', '24 80'),
    ('pinned variant, no ANSI', 'wy60-25', '', None, None, None, 'vt320', '24 80'),
    ('pinned dec-vt52', 'dec-vt52', '', None, None, None, 'vt320', '24 80'),
    ('pinned vt61', 'vt61', '', None, None, None, 'vt320', '24 80'),
]
# -- a line that says back what it is sent: no terminal, asked no more
for name, back in (('a modem echoing', lambda q: q), ("a console's tty echoing ^[", lambda q: q.replace(b'\x1b', b'^['))):
    m, s = pty.openpty()
    sn = os.ttyname(s)
    script = ask + '_term=vt320\nserial_ask "" "" <>%s\necho "rc=$? term=$_term"\n' % sn
    p = subprocess.Popen([bb, 'ash', '-c', script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    got, t0 = b'', time.time()
    while p.poll() is None and time.time() - t0 < 10:
        if select.select([m], [], [], 0.05)[0]:
            c = os.read(m, 1024)
            got += c
            os.write(m, back(c))
    out = p.communicate(timeout=10)[0].decode().strip()
    os.close(m), os.close(s)
    if out != 'rc=3 term=vt320' or got != b'\x1b[>c':
        miss('serial_ask, %s: %r, sent %r (want rc=3 term=vt320, one question)' % (name, out, got))

# what the terminal must see beyond the questions: nothing at all, the wipe
# that clears questions a terminal printed as text, or no wipe
see = {'silent: as before': 'wipe', 'garbage': 'wipe', 'vt420': 'nowipe', 'vt100': 'nowipe',
       'pinned: no model asked': 'nowipe', 'pinned, no ANSI: asked nothing': 'nothing',
       'pinned variant, no ANSI': 'nothing', 'pinned dec-vt52': 'nothing', 'pinned vt61': 'nothing'}
for name, pin, size, da2, da1, cpr, want_t, want_s in cases:
    m, s = pty.openpty()
    sn = os.ttyname(s)
    script = ask + '_term=vt320\nstty -F %s rows 24 cols 80\nserial_ask "%s" "%s" <>%s\necho "term=$_term size=$(stty -F %s size)"\n' % (sn, pin, size, sn, sn)
    p = subprocess.Popen([bb, 'ash', '-c', script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    buf, got, t0 = b'', b'', time.time()
    while p.poll() is None and time.time() - t0 < 10:
        if not select.select([m], [], [], 0.05)[0]:
            continue
        c = os.read(m, 1024)
        buf += c; got += c
        for q, a in ((b'\x1b[>c', da2), (b'\x1b[c', da1), (b'\x1b[6n', cpr)):
            if q in buf:
                buf = buf.replace(q, b'', 1)
                if a:
                    os.write(m, a.encode())
    out = p.communicate(timeout=10)[0].decode().strip()
    os.close(m), os.close(s)
    if out != 'term=%s size=%s' % (want_t, want_s):
        miss('serial_ask, %s: %r (want term=%s size=%s)' % (name, out, want_t, want_s))
    if time.time() - t0 > 3:
        miss('serial_ask, %s: %.1fs -- a login waits on this' % (name, time.time() - t0))
    w = see.get(name)
    if (w == 'nothing' and got) or (w == 'wipe' and WIPE not in got) or (w == 'nowipe' and WIPE in got):
        miss('serial_ask, %s: the terminal was sent %r (want %s)' % (name, got, w))

# -- term: what it saves, what it refuses, and that it saves nothing off a serial line
src = open('overlay/etc/shrc').read()
lists = re.search(r'^_NOCSI=.*?\n_ANSIKIN=.*?\n', src, re.M).group(0)
verb = re.search(r'^_TERMS=.*?\n', src, re.M).group(0) + lists \
    + fns('overlay/etc/shrc', ('_nocsi', '_plainenv', '_prompt', '_fit', 'term'))


def term(tty, body, home):
    m, s = pty.openpty()
    script = verb + ('tty() { echo /dev/%s; }\n' % tty if tty else '') \
        + 'export XDG_CONFIG_HOME=%s TERM=vt320\nstty rows 24 cols 80\n%s' % (home, body)
    subprocess.run([bb, 'ash', '-c', script], stdin=s, stdout=s, stderr=s, timeout=20)
    os.close(s)
    out = b''
    while select.select([m], [], [], 0.2)[0]:
        try:
            d = os.read(m, 4096)
        except OSError:
            break
        if not d:
            break
        out += d
    os.close(m)
    return out.decode().replace('\r', '')


with tempfile.TemporaryDirectory() as home:
    f = os.path.join(home, 'xos/term/ttyUSB0')
    out = term('ttyUSB0', 'term vt420 48x132; echo "now=$TERM $(stty size)"', home)
    if 'now=vt420 48 132' not in out or open(f).read() != 'vt420 48 132 -\n':
        miss('term vt420 48x132 on a serial line: %r' % out)
    term('ttyUSB0', 'term baud 38400', home)
    if open(f).read() != 'vt420 48 132 38400\n':
        miss('term baud 38400 kept: %r' % open(f).read())
    # a size missing a half once passed: 48 as 48x48, x132 and 48x saving
    # an empty field that shifted every one after it
    for bad_word in ('term baud 9999', "term 'a b'", 'term vt100 9x9', 'term vt100 48xx',
                     'term vt100 48', 'term vt100 x132', 'term vt100 48x'):
        term('ttyUSB0', bad_word, home)
        if open(f).read() != 'vt420 48 132 38400\n':
            miss('%s changed what was saved: %r' % (bad_word, open(f).read()))
    term('ttyUSB0', 'term vt420 0048x0132', home)
    if open(f).read() != 'vt420 48 132 38400\n':
        miss('term vt420 0048x0132 saved its zeros: %r' % open(f).read())
    term('ttyUSB0', 'term ask', home)
    if os.path.exists(f):
        miss('term ask left the line said')
    out = term(None, 'term wy60; echo "now=$TERM"; case "$PS1_CMD" in *"[\\\\$]"*) echo plainmark ;; esac', home)
    if 'now=wy60' not in out or 'plainmark' not in out or 'not found' in out or os.listdir(os.path.join(home, 'xos/term')):
        miss('term on an ssh line kept something, or did not set the session: %r' % out)

# -- help and term on any width: every line fits the screen (bar a word longer
# than a line), no word is lost or moved, and at 132 columns nothing changes
desk = fns('overlay/etc/shrc', ('_fit', 'help', '_help'))
for cols in (20, 40, 52, 80, 132):
    for say in ('help', 'help recon', 'help fingerprint', 'help nosuch', 'term'):
        with tempfile.TemporaryDirectory() as home:
            raw = term(None, 'stty rows 24 cols 200\n' + desk + say.replace('help', '_help'), home)
            got = term(None, 'stty rows 24 cols %d\n' % cols + desk + say, home)
            raw, got = (re.sub(r'by \d+(\s+)columns,', r'by N\1columns,', o) for o in (raw, got))
        wide = [ln for ln in got.split('\n') if len(ln) >= cols and ' ' in ln.strip()]
        if wide or got.split() != raw.split() or (cols == 132 and got != raw):
            miss('%s at %d columns: %s' % (say, cols, wide or 'words lost or moved: %r' % got))

# -- a name learn has never heard of is plain until the terminal answers where
# its cursor is: a hazeltine reads no ANSI escape and used to be sent colour
# and cursor moves it printed as text. a name terminfo knows as no ANSI
# terminal (an hp2621) is asked nothing at all, and one that reads ANSI though
# its model does not (h19-a) is asked. lib/ui is sourced on a pty against a
# stand-in terminal that answers ESC[6n, or stays silent.
def ui_probe(term, answers):
    m, s = pty.openpty()
    sn = os.ttyname(s)
    script = 'cd "%s"; TERM=%s; unset NO_COLOR; . ./learn/lib/ui; echo "csi=$_csi colour=${C:+yes} sync=${SYNC_BEG:+yes}"' % (os.getcwd(), term)
    p = subprocess.Popen([bb, 'ash', '-c', script], stdin=s, stdout=s, stderr=s, preexec_fn=os.setsid)
    got, t0 = b'', time.time()
    while p.poll() is None and time.time() - t0 < 10:
        if select.select([m], [], [], 0.05)[0]:
            try:
                c = os.read(m, 4096)
            except OSError:
                break
            got += c
            if answers and (b'\x1b[6n' in c):
                os.write(m, b'\x1b[3;3R')
    try:
        while select.select([m], [], [], 0.2)[0]:
            c = os.read(m, 4096)
            if not c:
                break
            got += c
    except OSError:
        pass
    p.wait(timeout=10)
    os.close(m), os.close(s)
    return got.replace(b'\r', b'')


for term, answers, want, escs in (('hp2621', False, b'csi=0 colour= sync=', 0),
                                  ('hp2621-48', False, b'csi=0 colour= sync=', 0),
                                  ('hazeltine', False, b'csi=0 colour= sync=', 1),
                                  ('hazeltine', True, b'csi=1 colour=yes sync=yes', None),
                                  ('h19-a', True, b'csi=1 colour=yes sync=yes', None),
                                  ('xterm-kitty', False, b'csi=1 colour=yes sync=yes', None),
                                  ('vt420', False, b'csi=1 colour=yes sync=', None)):
    out = ui_probe(term, answers)
    if want + b'\n' not in out:
        miss('ui on %s%s: %r (want %s)' % (term, ' that answers' if answers else '', out, want.decode()))
    if escs is not None and out.count(b'\x1b') != escs:
        miss('ui on silent %s: sent %d escapes, want %d: %r' % (term, out.count(b'\x1b'), escs, out))
    if term == 'vt420' and (b'?2026' in out or b'[3J' in out):
        miss('ui on vt420 sent a mode or erase it does not have: %r' % out)

# -- one list of terminals, three places
lst = open('arsenal/build-terminfo.sh').read()
shipped = re.search(r'^for t in (.*?); do', lst, re.S | re.M).group(1).replace('\\\n', ' ').split()
modern = {n for n in shipped if re.match(r'(linux|xterm|screen|tmux|dvtm|foot|alacritty|st-)', n)}
told = re.search(r'^_TERMS="(.*)"', src, re.M).group(1).split()
if set(told) != set(shipped) - modern:
    miss("term's names are not the arsenal's hardware terminfo: +%s -%s"
         % (sorted(set(told) - (set(shipped) - modern)), sorted((set(shipped) - modern) - set(told))))
ui = open('learn/lib/ui').read()
block = re.search(r'^# BEGIN terms\n(.*?)^# END terms', ui, re.S | re.M).group(1)
known = set('|'.join(re.findall(r'^\t\t(\S+)\) ', block, re.M)).split('|')) - {'*'}
if known != set(shipped):
    miss("learn's table is not the arsenal's terminfo (rerun arsenal/build-terminfo.sh): +%s -%s"
         % (sorted(known - set(shipped)), sorted(set(shipped) - known)))
# the two lists every name is decided by, the prompt's and learn's alike,
# and every no-CSI terminal learn ships an entry for among them
nocsi = set(re.search(r'^_NOCSI="(.*)"', src, re.M).group(1).split())
kin = set(re.search(r'^_ANSIKIN="(.*)"', src, re.M).group(1).split())
plain = set('|'.join(re.findall(r'^\t\t(\S+)\) _tier=none; _csi=0', block, re.M)).split('|'))
if not plain <= nocsi:
    miss("learn's no-CSI terminals are not all in the prompt's _NOCSI: %s" % sorted(plain - nocsi))
for name, mine in (('_UI_NOCSI', nocsi), ('_UI_ANSIKIN', kin)):
    theirs = set(re.search(r'^%s="(.*)"' % name, block, re.M).group(1).split())
    if theirs != mine:
        miss("learn's %s is not the prompt's (rerun arsenal/build-terminfo.sh): +%s -%s"
             % (name, sorted(theirs - mine)[:8], sorted(mine - theirs)[:8]))

# -- the arsenal's drawing engine (atlas, view, chart) answers as learn does,
# name for name: its table, and every pattern after it
sys.path.insert(0, 'arsenal')
import canvas
ckeys = set(canvas.KNOWN)
if canvas.NOCSI != nocsi or canvas.ANSIKIN != kin:
    miss("canvas.py's two lists are not the prompt's (rerun arsenal/build-terminfo.sh)")
if ckeys != known:
    miss("canvas.py's table is not learn's (rerun arsenal/build-terminfo.sh): +%s -%s"
         % (sorted(ckeys - known), sorted(known - ckeys)))
probe = sorted(set(shipped) | {'dec-vt52', 'dec-vt420', 'vt52-basic', 'vt05', 'vt61', 'vt55x', 'wy60-25', 'wy520-48',
                               'vt420-w', 'vt525-w', 'vt520-m', 'xterm-mono', 'linux-nc', 'screen.vt320', 'xterm-kitty',
                               'rxvt-unicode', 'st', 'putty-256color', 'wy999', 'tvi999', 'adm31', 'hp2621',
                               'hazeltine', 'vt1000', 'konsole-direct', 'foo-16color', 'h19-a', 'tvi970',
                               'adm36', 'wy99-ansi', 'wy75ap', 'tty33', 'unknown', 'wy30', 'hp2621-48', 'dec-wy60',
                               'glasstty', 'minitel1b-80', 'ansi-mr'})
ui_say = re.search(r'^_UI_NOCSI=.*?\n_UI_ANSIKIN=.*?\n', ui, re.M).group(0) + \
    fns('learn/lib/ui', ('_ui_known', '_ui_tier')) + \
    'for t in %s; do _ui_tier "$t"; echo "$t $_tier $_csi $_unk"; done' % ' '.join(probe)
out = subprocess.run([bb, 'ash', '-c', ui_say], capture_output=True, text=True, timeout=10).stdout.split('\n')
for line in filter(None, out):
    t, tier, csi, unk = line.split()
    ct, ccsi, _, cunk = canvas._tier_of(t)
    if (ct, ccsi, cunk) != (tier, int(csi), int(unk)):
        miss('canvas on %s: %s csi=%d unknown=%d, learn: %s csi=%s unknown=%s' % (t, ct, ccsi, cunk, tier, csi, unk))
if len(list(filter(None, out))) != len(probe):
    miss("learn's _ui_tier answered %d of %d names" % (len(list(filter(None, out))), len(probe)))

# -- the vi-mode prompt mark: reverse where CSI is read, brackets where it is not
pr = lists + fns('overlay/etc/shrc', ('_nocsi', '_plainenv', '_prompt'))
for t, esc in (('vt420', True), ('vt100', True), ('xterm', True), ('wy60', False), ('vt52', False),
               ('vt52-basic', False), ('adm3a', False), ('dumb', False), ('vt61', False),
               ('vt55', False), ('dec-vt52', False), ('wy60-25', False), ('vt520', True),
               ('vt525-w', True), ('dec-vt420', True), ('wy520-48', True), ('vt420-w', True),
               ('wy520', True), ('tvi970', True), ('h19-a', True), ('hp2621', False), ('hp2621-48', False),
               ('tty33', False), ('wy30', False), ('', False)):
    out = subprocess.run([bb, 'ash', '-c', pr + 'TERM=%s; _prompt; printf %%s "$PS1_CMD"' % t],
                         capture_output=True, timeout=10).stdout
    if (b'\x1b[0;7m' in out) != esc or (not esc and b'\x1b' in out):
        miss('prompt mark on %s: %r' % (t, out))
sys.exit(1 if bad else 0)
