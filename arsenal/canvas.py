#!/usr/bin/env python3
# canvas -- the shared engine behind every character renderer in the
# arsenal (atlas, view): tier detection, the semantic 8-colour palette, and
# a subpixel Canvas that packs braille (utf8) or plain ascii (not), down to
# a real vt320 with zero CSI escapes. no third-party library, stdlib only.
#
# tier ladder mirrors learn/lib/ui's _ui_tier exactly (colour/mono/none by
# TERM, NO_COLOR, tty-ness) plus a second, separate question ui does not have
# to ask: whether the terminal is utf8, which is what braille needs. a real
# vt320 is mono AND not utf8 -- that combination is the whole reason every
# tool built on this has an ascii floor and not just a fallback string.

import os, re, sys

# ---------------------------------------------------------------- tier ----
# what terminfo says of every terminal the arsenal ships an entry for: its
# tier, whether it reads CSI, whether it draws DEC's line glyphs from ESC(0.
# written by arsenal/build-terminfo.sh beside learn/lib/ui's table, from the
# same entries; G71 holds the two to one answer for every name. edit the
# script, not the table.
# BEGIN terms
KNOWN = {
    "linux": ("colour", 1, 1), "ansi": ("colour", 1, 0), "vt525": ("colour", 1, 1),
    "xterm": ("colour", 1, 1), "xterm-color": ("colour", 1, 1), "xterm-256color": ("colour", 1, 1),
    "screen": ("colour", 1, 1), "screen-256color": ("colour", 1, 1), "tmux": ("colour", 1, 1),
    "tmux-256color": ("colour", 1, 1), "dvtm": ("colour", 1, 1), "dvtm-256color": ("colour", 1, 1),
    "foot": ("colour", 1, 1), "alacritty": ("colour", 1, 1), "st-256color": ("colour", 1, 1),
    "vt100": ("mono", 1, 1), "vt102": ("mono", 1, 1), "vt220": ("mono", 1, 1),
    "vt320": ("mono", 1, 1), "vt330": ("mono", 1, 1), "vt340": ("mono", 1, 1),
    "vt420": ("mono", 1, 1), "vt510": ("mono", 1, 1), "vt520": ("mono", 1, 1),
    "wy75": ("mono", 1, 1), "wy85": ("mono", 1, 1), "wy185": ("mono", 1, 1),
    "wy370": ("mono", 1, 1), "wy520": ("mono", 1, 1), "tvi955": ("mono", 1, 0),
    "dumb": ("none", 0, 0), "vt52": ("none", 0, 0), "wy50": ("none", 0, 0),
    "wy60": ("none", 0, 0), "wy99gt": ("none", 0, 0), "wy120": ("none", 0, 0),
    "wy160": ("none", 0, 0), "wy325": ("none", 0, 0), "wy350": ("none", 0, 0),
    "tvi910": ("none", 0, 0), "tvi912": ("none", 0, 0), "tvi920c": ("none", 0, 0),
    "tvi925": ("none", 0, 0), "tvi950": ("none", 0, 0), "adm3a": ("none", 0, 0),
    "adm5": ("none", 0, 0), "h19": ("none", 0, 0), "hz1500": ("none", 0, 0),
    "ibm3151": ("none", 0, 0), "qvt101": ("none", 0, 0),
}
NOCSI = frozenset("9term MtxOrb MtxOrb162 MtxOrb204 aaa-rv-unk aas1901 abm80 abm85 abm85e abm85h act4 act5 addrinfo adds980 adm11 adm1178 adm12 adm1a adm2 adm20 adm21 adm22 adm3 adm31 adm3a adm42 adm5 aepro aj510 aj830 alto-h19 altos4 altos7 altos7pc ampex175 ampex210 ampex232 ampex232w ampex80 annarbor4080 ansi-mr apollo apple-80 apple-ae apple-soroc apple-uterm apple-uterm-vb apple-videx apple-videx2 apple-videx3 apple-vm80 apple2e apple80p appleII appleIIgs atari-old att4420 att5310 att5620-s avatar avatar0 aws awsc bantam basis beacon beehive beehive3 beehive4 bg1.25 bg1.25nv bg1.25rv bg2.0 bg2.0rv bitgraph blit bobcat c100 c108 ca22851 cad68-2 cad68-3 cbblit cbunix cci cdc456 cdc721 cdc721ll cdc752 cdc756 cg7900 citoh coco3 commodore contel300 contel301 cops10 ct8500 ctrm cyb110 cyb83 d132 d200 d210-dg d211-dg d216-dg d216-unix d216-unix-25 d217-unix d217-unix-25 d220-dg d230c-dg d400 d410-dg d412-dg d412-unix d412-unix-25 d412-unix-s d412-unix-sr d412-unix-w d413-unix d413-unix-25 d413-unix-s d413-unix-sr d413-unix-w d414-unix d414-unix-25 d414-unix-s d414-unix-sr d414-unix-w d430c-dg d430c-dg-ccc d430c-unix d430c-unix-25 d430c-unix-25-ccc d430c-unix-ccc d430c-unix-s d430c-unix-s-ccc d430c-unix-sr d430c-unix-sr-ccc d430c-unix-w d430c-unix-w-ccc d470c-dg d555-dg d577-dg delta dg-generic dg200 dg211 dg450 dg6053 diablo1620 diablo1640 diablo1740-lm digilog djgpp203 dku7102-old dm1520 dm2500 dm3025 dm3045 dm80 dmchat dmterm dp3360 dp8242 dt100 dt100w dt110 dt80-sas dtc300s dtc382 dumb dw1 dw2 dw3 dw4 dwk elks emu ep40 ep48 esprit ex155 excel62 f100 f110 f200 f200vi falco fos fox gator-52 gator-52t glasstty gsi gt40 gt42 h19 h19k ha8675 ha8686 hmod1 hp110 hp150 hp2 hp236 hp2382a hp2392 hp2397a hp2621 hp2621b hp2621p hp2622 hp2623 hp2624 hp2624b-10p-p hp2624b-p hp2626 hp2627a hp2627c hp262x hp2640a hp2640b hp2641a hp2645 hp2648 hp300h hp700-wy hp70092 hp9837 hp9845 hp98550 hpex hpgeneric hpsub hpterm hz1000 hz1420 hz1500 hz1510 hz1520 hz1552 hz2000 i100 ibm-apl ibm-pc ibm-system1 ibm3101 ibm3151 ibm3161 ibm3162 ibm3164 ibm327x ibm5081-c ibm8514-c ibmaed ibmapa8c ibmega ibmmono ibmvga icl6404 ifmr ims950 infoton infoton2 intertube intertube2 intext kaypro kermit kt7 kt7ix ln03 lpr megatek memhp mgr microb mime mime2a mime314 mime3a mime3ax minitel1 minitel1b mm340 modgraph2 msk227 msk22714 msk227am mt70 mterm ncr160vppp ncr160vpwpp ncr160wy60pp ncr160wy60wpp ncr260vppp ncr260vpwpp ncr260wy325pp ncr260wy325wpp ncr260wy350pp ncr260wy350wpp ncr260wy60pp ncr260wy60wpp ncr7900i ncr7900iv ncr7901 ndr9500 nec5520 newhp newhpkeyboard nextshell northstar oblit oc100 oldpc3 omron osborne osexec otek4112 owl p19 pc-coherent pc-venix pckermit pckermit120 pe1251 pe7000c pe7000m pilot pmcons prism2 prism4 prism5 pro350 psterm pt100 pt210 pt250 pty qdss qnx qnxm qnxt qnxt2 qnxtmono qnxw qume5 qvt101 qvt102 rbcomm rca regent regent100 regent20 regent25 regent40 regent60 rtpc sb1 sb2 sbi scanset screwpoint scrhp sibo simterm soroc120 soroc140 st52 stv52 stv52pc superbee-xsb superbeeic superbrain swtp synertek t10 t1061 t1061f t16 t3700 t3800 tandem6510 tandem653 tek tek4013 tek4014 tek4015 tek4023 tek4024 tek4025-17 tek4025-17-ws tek4025-cr tek4025-ex tek4025a tek4025ex tek4107 tek4113 tek4207-s teletec terminet1200 ti700 ti703 ti924 ti924w ti926 ti931 trs16 trs2 tt52 tty33 tty37 tty40 tty43 tvi803 tvi9065 tvi910 tvi912 tvi912b tvi912cc tvi920b tvi920c tvi921 tvi924 tvi925 tvi92B tvi92D tvi950 tvipt tw52 unknown vanilla vc303 vc303a vc404 vc414 vc415 vi200 vi50 vi500 vi50adm vi55 viewdata viewpoint vp60 vp90 vremote vt52 wsiris wy100 wy100q wy120 wy160 wy30 wy325 wy350 wy370-tek wy50 wy60 wy99f wy99fa wy99gt wyse-vp xerox1720 xerox820 xterm-vt52 z100 z100bw z29 zen30 zen50 ztx".split())
ANSIKIN = frozenset("elks-ansi emu-220 excel62-w h19-a minitel1b-80 minitel1b-nb mterm-ansi".split())
# END terms

MODERN = re.compile(r"(screen|tmux|xterm|rxvt|st$|st-|linux|foot|alacritty|dvtm|kitty|konsole|putty|cygwin)"
                    r"|.*-(256color|direct|16color)$")


def _tier_of(t):
    """(tier, csi, dec, unknown) for the name t -- learn/lib/ui's _ui_tier,
    arm for arm: the table, then the names a table entry goes by, then the
    patterns, and a name nothing knows is plain until it answers"""
    if t in KNOWN:
        return KNOWN[t] + (0,)
    if t.startswith("dec-"):
        return _tier_of(t[4:])
    # every other name terminfo knows: NOCSI reads no CSI, nor a variant of
    # one; ANSIKIN reads it though its model does not, and is asked
    if t in ANSIKIN:
        return "none", 0, 0, 1
    if t in NOCSI or t.split("-")[0] in NOCSI:
        return "none", 0, 0, 0
    m = re.fullmatch(r"(.*)-(m|mono|nc)", t)
    if m:
        tier, csi, dec, unk = _tier_of(m.group(1))
        return ("mono" if tier == "colour" else tier), csi, dec, unk
    if "-" in t and t.split("-")[0] in KNOWN:
        return KNOWN[t.split("-")[0]] + (0,)
    # pre-ANSI: a vt and exactly two digits. never vt52*: vt520 and vt525
    if re.fullmatch(r"vt[0-9][0-9]([^0-9].*)?", t) or t in ("dumb", ""):
        return "none", 0, 0, 0
    if t.startswith("vt525"):
        return "colour", 1, 1, 0
    if t.startswith("vt"):
        return "mono", 1, 1, 0
    if t.startswith(("wy", "tvi", "adm")):
        return "mono", 1, 0, 0
    if MODERN.match(t):
        return "colour", 1, 1, 0
    return "none", 0, 0, 1


def _answers_cpr():
    """an unknown name reads CSI if it answers where the cursor is. the
    question is wiped with plain characters: one that is not CSI would not
    know an escape to wipe it with"""
    import termios, tty, select
    fd = sys.stdin.fileno()
    try:
        old = termios.tcgetattr(fd)
    except termios.error:
        return False
    got = b""
    try:
        tty.setraw(fd)
        sys.stdout.write("\033[6n")
        sys.stdout.flush()
        while select.select([fd], [], [], 0.3)[0]:
            c = os.read(fd, 1)
            if not c:
                break
            got += c
            if c == b"R":
                break
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        sys.stdout.write("\r          \r")
        sys.stdout.flush()
    return re.search(rb"\033\[[0-9;]*R", got) is not None


def term_caps(term, is_tty):
    """(tier, csi, dec) for term on this tty, before NO_COLOR"""
    tier, csi, dec, unk = _tier_of(term or "")
    if unk and is_tty and sys.stdin.isatty() and _answers_cpr():
        tier, csi, dec = "colour", 1, 0
    return tier, bool(csi), bool(dec)


def detect_tier(term, no_color, is_tty):
    """the drawing tier and whether CSI is read. NO_COLOR takes the colour,
    not the screen control, as in learn/lib/ui; a pipe is plain"""
    tier, csi, _ = term_caps(term, is_tty)
    if no_color or not is_tty:
        tier = "none"
    return tier, csi


def detect_dec(term):
    """whether ESC(0 draws DEC's line glyphs there (terminfo's acsc)"""
    return bool(_tier_of(term or "")[2])

def detect_utf8(env):
    for k in ("LC_ALL", "LC_CTYPE", "LANG"):
        v = env.get(k, "")
        if "utf-8" in v.lower() or "utf8" in v.lower():
            return True
    return False

# one meaning per colour, the terminal's own eight, never a 256 ramp -- same
# doctrine as learn/lib/ui: those always exist and arrive in the reader's own
# scheme. LAND is the quiet frame (D, 90), BORDER rides with it (dimmer still
# matters less than coast), WATER is the one slot ui never uses (blue, 34),
# CITY is live text (W), MARK is a point's own dot (bold on top of CITY on
# colour; mono has nothing bold to stack on, so it just reuses CITY), SEL is
# the one mark every attribute tier has (reverse). the names are atlas's, but
# the slots generalise -- a tool with no cities or coastlines just leaves the
# ones it does not need at "".
class Pal:
    def __init__(self, tier):
        if tier == "colour":
            self.N, self.LAND, self.BORDER, self.WATER, self.CITY, self.MARK, self.SEL = (
                "\033[0m", "\033[90m", "\033[90m", "\033[34m", "\033[37m", "\033[1;37m", "\033[7m")
        elif tier == "mono":
            # a vt320 has bold/underline/reverse and nothing else -- no colour
            # channel to lose, so every slot above collapses onto those three.
            self.N, self.LAND, self.BORDER, self.WATER, self.CITY, self.MARK, self.SEL = (
                "\033[0m", "", "", "", "\033[1m", "\033[1m", "\033[7m")
        else:
            self.N = self.LAND = self.BORDER = self.WATER = self.CITY = self.MARK = self.SEL = ""

# --------------------------------------------------------------- canvas ---
DOTS = [[0x01, 0x08], [0x02, 0x10], [0x04, 0x20], [0x40, 0x80]]  # braille bit order

# DEC Special Graphics line glyphs, picked by which of a cell's 4 sides
# connect to another line cell. the charset is entered with ESC(0, so these
# ASCII letters print as box-drawing: q=horizontal, x=vertical, l/k/m/j the
# four corners, t/u/v/w the tees, n the cross, ~ a lone centred dot. this is
# the pre-unicode way a real vt320 draws a line -- the whole reason the tier
# exists, instead of a field of '#'. see pack_dec / to_text's SCS path.
def _dec_glyph(n, e, s, w):
    if n and e and s and w: return "n"   # ┼
    if n and s and e:       return "t"   # ├
    if n and s and w:       return "u"   # ┤
    if e and w and n:       return "v"   # ┴
    if e and w and s:       return "w"   # ┬
    if n and s:             return "x"   # │
    if e and w:             return "q"   # ─
    if s and e:             return "l"   # ┌
    if s and w:             return "k"   # ┐
    if n and e:             return "m"   # └
    if n and w:             return "j"   # ┘
    if n or s:              return "x"   # │ stub
    if e or w:              return "q"   # ─ stub
    return "~"                           # · lone cell

class Canvas:
    """a cols x rows character grid backed by a subpixel bit/owner plane --
    2x4 subpixels per cell for braille (utf8), 1x1 (i.e. no subpixels at all)
    for plain ascii. plot()/line() draw into the subpixel plane; pack() packs
    it down to characters + a colour key per cell; to_text() is the final
    tier-aware assembly (zero escapes on tier "none", colour-run-length-
    encoded escapes otherwise). grid/cell_colour stay accessible after pack()
    so a caller can overlay cell-level marks (a city dot, a label) that never
    went through the subpixel plane at all.
    """
    def __init__(self, cols, rows, braille):
        self.cols, self.rows, self.braille = cols, rows, braille
        self.sx, self.sy = (2, 4) if braille else (1, 1)
        self.W, self.H = cols * self.sx, rows * self.sy
        self.bits = bytearray(self.W * self.H)
        self.owner = bytearray(self.W * self.H)  # 0 = untouched, else caller's key
        self.grid = [[" "] * cols for _ in range(rows)]
        self.cell_colour = [[""] * cols for _ in range(rows)]
        # a cell rendered as a DEC Special Graphics line glyph (pack_dec) is
        # marked here so to_text wraps it in the SCS charset; everything else
        # (braille, ascii, an overlaid label) stays False and normal-charset.
        self.cell_scs = [[False] * cols for _ in range(rows)]

    def plot(self, x, y, key):
        if 0 <= x < self.W and 0 <= y < self.H:
            i = y * self.W + x
            self.bits[i] = 1
            if key > self.owner[i]:
                self.owner[i] = key

    def line(self, x0, y0, x1, y1, key):  # bresenham
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sxx = 1 if x0 < x1 else -1
        syy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.plot(x0, y0, key)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy; x0 += sxx
            if e2 <= dx:
                err += dx; y0 += syy

    def pack(self, ascii_glyphs, colours):
        """glyphs/colours into self.grid/self.cell_colour from the subpixel
        plane. ascii_glyphs: {key: char} used only off braille. colours:
        {key: escape string} used on any tier above none."""
        cols, rows, W = self.cols, self.rows, self.W
        if self.braille:
            for cy in range(rows):
                for cx in range(cols):
                    b = 0
                    own = 0
                    for dyi in range(4):
                        for dxi in range(2):
                            i = (cy * 4 + dyi) * W + (cx * 2 + dxi)
                            if self.bits[i]:
                                b |= DOTS[dyi][dxi]
                                own = max(own, self.owner[i])
                    if b:
                        self.grid[cy][cx] = chr(0x2800 + b)
                        self.cell_colour[cy][cx] = colours.get(own, "")
        else:
            for cy in range(rows):
                for cx in range(cols):
                    i = cy * W + cx
                    if self.bits[i]:
                        own = self.owner[i]
                        self.grid[cy][cx] = ascii_glyphs[own]
                        self.cell_colour[cy][cx] = colours.get(own, "")

    def pack_dec(self, colours):
        """pack the 1x1 plane into DEC line glyphs, each chosen by its 4-
        neighbour connectivity, and mark cell_scs so to_text wraps it in the
        SCS charset. the real-vt320 path (mono/colour, csi, NOT utf8): braille
        needs utf8 and the pre-ANSI floor has no SCS, so this sits exactly
        between them. assumes braille is off (a 1x1 plane); a caller overlaying
        an ascii label afterwards must clear cell_scs for that cell itself."""
        cols, rows, W, b = self.cols, self.rows, self.W, self.bits
        def on(cx, cy):
            return 0 <= cx < cols and 0 <= cy < rows and b[cy * W + cx]
        for cy in range(rows):
            for cx in range(cols):
                if not b[cy * W + cx]:
                    continue
                self.grid[cy][cx] = _dec_glyph(
                    on(cx, cy - 1), on(cx + 1, cy), on(cx, cy + 1), on(cx - 1, cy))
                self.cell_scs[cy][cx] = True
                self.cell_colour[cy][cx] = colours.get(self.owner[cy * W + cx], "")

    def to_text(self, tier, reset):
        """the final row assembly: plain and rstripped on tier none (zero
        escapes, ever), otherwise colour-run-length-encoded -- one reset/set
        pair per colour change, not per cell -- plus, for any cell pack_dec
        marked, a matching ESC(0/ESC(B charset run so DEC line glyphs print as
        line-draw while labels stay normal text. the charset tracking is inert
        when nothing set cell_scs, so braille/ascii output is unchanged."""
        SO, SI = "\033(0", "\033(B"  # into / out of DEC Special Graphics
        lines = []
        for cy in range(self.rows):
            if tier == "none":
                lines.append("".join(self.grid[cy]).rstrip())
                continue
            out, cur, scs = [], "", False
            for cx in range(self.cols):
                want_scs = self.cell_scs[cy][cx]
                if want_scs != scs:
                    out.append(SO if want_scs else SI)
                    scs = want_scs
                c = self.cell_colour[cy][cx]
                if c != cur:
                    if cur:
                        out.append(reset)
                    if c:
                        out.append(c)
                    cur = c
                out.append(self.grid[cy][cx])
            if cur:
                out.append(reset)
            if scs:
                out.append(SI)  # never leak the charset past the row
            lines.append("".join(out).rstrip())
        return "\n".join(lines)
