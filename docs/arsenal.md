# the arsenal

capability rides p3 -- an operator key, wireguard home, offline docs, wordlists,
static tools, loot -- from what you carry and plug in, never from widening the
signed fort. every C source is pinned in `arsenal/arsenal.pins` and checked before
it builds (a tarball by sha256, a git repo by commit; gate G47); `arsenal/arsenal.lock`
is the post-build attestation, source + sha256:

| tool | does |
|---|---|
| ffuf | web fuzzer -- brute paths, params, vhosts against a target |
| httpx | fast http prober -- which hosts/ports answer, titles, tech |
| nuclei | template-driven vuln and misconfig scanner |
| subfinder | passive subdomain discovery |
| dnsx | fast dns toolkit -- resolve, bruteforce, record types |
| gobuster | dir/dns/vhost brute-forcer |
| masscan | internet-scale port scanner, fast and stateless |
| nmap | host/service/version/os scan + nse scripting -- what masscan can't |
| tcpdump | packet capture and inspection on the wire |
| chisel | tcp/udp tunnel over http -- pivot through a firewall |
| socat | swiss-army socket relay -- pivot, port-forward, tls-wrap, listen |
| ligolo-proxy / ligolo-agent | reverse-tunnel pivot -- proxy (operator) + agent (target) |
| hydra | online service login brute-forcer (ssh/http/ftp/...) |
| john | offline password hash cracker (bleeding-jumbo, cpu-only) |
| pspy | watch processes/cron without root -- local privesc enumeration |
| links | text-mode browser -- reads served zims and any html/http, no gui |
| mutool | pdf reader -- `draw -F txt` turns a pdf into readable text |
| frotz | z-machine interpreter -- plays the carried interactive-fiction library |
| viquest | a dungeon you walk with real vi keys -- the game that trains the editor's motions |
| whois | who registered this domain/ip -- the one basic busybox doesn't ship |
| jq | json parser/filter -- for the json every other tool here emits |
| rg | ripgrep -- fast search over the staged corpora and loot |
| zstd | decompress the .zst images, firmware and payloads nothing else here reads |
| ddrescue | image a dying disk -- copies what reads, logs the bad ranges, resumes |
| strace | trace a binary's syscalls -- files, connections, why it exits |
| testdisk | rebuild a lost or corrupt partition table and its boot sectors |
| photorec | carve files back off a formatted or damaged filesystem by signature |
| smartctl | a drive's SMART health -- is it dying before you trust or wipe it |
| file | identify an unknown blob by content -- where strings only shows text |
| mandoc | render a man page -- the reader for the staged man-pages, no roff |
| binwalk | scan a firmware blob for embedded filesystems, keys and streams |
| cc | compile C on the stick -- tcc + a musl sysroot, one static toolchain |
| radare2 | reverse a binary offline -- disassemble, analyse, hex-edit (r2/rabin2/rax2) |
| minisign | sign/verify a file -- ed25519, one binary, no gpg trust model |
| age | encrypt/decrypt a file -- modern, no gpg keyring, passphrase or keypair |
| dvtm | suckless terminal multiplexer -- split panes atop abduco, no server |
| rsync | sync/backup over ssh -- delta transfer, resumable |
| atlas | offline vector atlas -- natural-earth maps as characters: braille, dec line-art on a vt320, or plain ascii |
| view | image/pdf viewer -- renders any picture or pdf page as characters (braille to ascii), via mutool |
| qr | show data as a scannable qr -- move a key/config to a phone with no network |
| chart | ascii/braille bars + sparklines -- see cmdchamp stats, smart health, any numbers on a text box |
| python | full cpython -- scripting, a repl, `http.server` |
| sqlmap | automated sql-injection detection and exploitation |
| impacket | windows/ad attack suite -- secretsdump, ntlmrelayx, psexec, kerberos (pure-python) |
| kiwix-serve | serves offline zims (wikipedia, survival docs) on localhost |
| kiwix-search | greps the zim corpus without a server |

`sh ~/tools/arsenal` lists every carried tool on the stick itself, one line each,
and cross-checks `arsenal.lock` so an attested-but-missing or present-but-unattested
binary shows up loud instead of hiding. `arsenal <tool>` prints that tool's
canonical recipes and `arsenal chains` the mission workflows (recon, web, crack,
pivot, ad, forensics, crypto, reverse) wired end-to-end -- the offline how-to, in
`arsenal-playbook`; the base cli it sits on is taught by `cmdchamp`.

a lean static cli kit reaches most of a full kali install without the ~600 packages
and a desktop -- and unlike kali, every byte of it is reproducible and attested:

| area | kali | xos |
|---|---|---|
| net/forensics base | nc, dd, dig, ssh | nc netstat nslookup wget tftp telnet ip arp ping traceroute dbclient wg tlstunnel cryptsetup dd losetup blkid strings tar sha* |
| port/host scan | nmap, masscan | masscan nmap (musl) |
| packet capture | tcpdump, tshark | tcpdump; tshark not built (glib/static) |
| web fuzz/recon | ffuf, gobuster | ffuf gobuster nuclei httpx |
| recon suite | amass, subfinder | subfinder dnsx (go) |
| pivot / tunnel | chisel, socat | chisel socat ligolo (musl+go) |
| brute / crack | hydra, john | hydra john (musl); hashcat out (needs gpu) |
| disk recovery | ddrescue, testdisk | ddrescue testdisk photorec smartctl (musl) |
| reversing | radare2, gdb | radare2 strace file (musl); gdb not built -- r2's own debugger + strings + python cover it |
| crypto / sign | gpg | minisign age (musl) -- sign/verify + encrypt, no gpg trust model |
| sync / panes | rsync, tmux | rsync dvtm (musl) -- delta backup over ssh, split panes atop abduco |
| exploit framework | metasploit | out (ruby+db) -- carried python covers it |
| python tooling | sqlmap, impacket | carried python via xexec -t |
| wireless | aircrack, wifite | out -- no wifi drivers, by design |
| gpu cracking | hashcat | out -- passive/headless |
| gui | burp, wireshark | out -- no gui |

two states behind the gaps: **out** is excluded on principle -- wireless, gpu, gui
and metasploit want drivers, hardware or a runtime xos won't carry, so they are
never coming. **not built** is buildable static-musl but not yet done (gdb, tshark)
-- the current toolset, not a promise of the next one.

**learning it.** `cmdchamp tools` is the graded school for the toolkit -- the same
engine as base `cmdchamp`, on the p3 side, opening on the same one-key menu. missions run from safety and the
multiplexer through files, disks, the web, passwords, taking a thing apart, moving
loot, the professional tools and the rest of the kit -- every carried tool drilled
and graded by *running* what you type, with the same spaced-repetition cards -- and
the same vi line editor, so tab opens a tool's reference page mid-drill (`cmdchamp
tools ref <tool>` prints it too), exactly as base `cmdchamp` does. The
answers run jailed: each tool is staged onto a throwaway exec tmpfs and the answer
runs as `nobody` against practice targets the school stands up on `127.0.0.1`, so a
live tool can touch nothing real.

## carrying it

the reference boot stick is a **Kanguru FlashBlu30 (16 GB)** -- its hardware
write-protect switch is what makes vault/work a per-boot mode (below). rough split of
that 16 GB: ~1 GB tools, 1-2 GB wordlists (a SecLists subset --
Discovery/Fuzzing/Passwords -- plus rockyou.txt flat at `~/wordlists/`), 1-2 GB docs
(exploit-db mirror, man-pages read with the arsenal's mandoc, gtfobins, an rfc
text bundle), the rest loot.

the knowledge payload is bigger and never needs exec, so it rides a second stick --
**any 256 GB stick**, exFAT, labelled `XOS-KNOW` -- instead of p3, everything
read-only. xos builds the
readers, never the content: kiwix (serve + search) and frotz ship from source, but
the zims are reference payload you populate yourself.

one-stick option: the 256 GB stick can also carry xos itself plus a
general-purpose alpine live daily-driver (dwl + emulators) alongside the
reference payload -- one pocketable device, ~99% read-only with a small ext4
slice for saves so it lasts. it costs the hardware vault: without a whole-disk
write-protect switch, xos there runs stateless RAM-only, not true vault, so
**keep the FlashBlu30 as the fort** for high-stakes work. `docs/carrier.md` has
the layout, the threat-model note, and the `build.sh sign` step that lets the
second os boot under xos's own secure boot.

| payload | what | source |
|---|---|---|
| wikipedia | offline zim -- `kiwix-search` from the cli, or `kiwix-serve` + `links` | you supply |
| where-there-is-no-doctor | field medicine when there's no signal and no clinic | you supply |
| ifixit | hardware repair guides for the field | you supply |
| `maps` | natural earth vector coastlines/borders/rivers/places, rendered by `atlas` | staged + pinned |
| `games/if` | the interactive fiction frotz plays | staged + pinned |
| `books` | the reference shelf -- c, python, the shell, sockets, git, sicp | staged + pinned |

xos stages three of these. the game library, because morale is a supply and interactive
fiction is the one genre a text-only box runs natively. `arsenal/build-games.sh`
fetches the freeware stories from the IF Archive, verifies each against a sha256 pin
and writes `arsenal/games.lock` -- infocom's zork is still copyright, so you drop
your own copy into `games/if/` by hand.

and the reference shelf, because the stick teaches the shell (`cmdchamp`) and carries a
compiler (tcc) and neither of those teaches you C. `arsenal/build-books.sh` stages
titles into `books/` -- Modern C, Think Python, SICP, The Linux Command Line,
Beej's network programming, Pro Git, and the python stdlib reference as text -- each
pinned by sha256 and each recorded in `arsenal/books.lock` with its LICENCE, which
is the column the other payloads do not need. **most of them are Creative Commons
NonCommercial: the shelf may be given away, a stick carrying it may not be sold**,
and the two NoDerivatives titles travel verbatim. `books/LICENCES` lands beside the
files so the terms ride the payload rather than the person who built it. gate G61
fails the build on a title with no pin, a licence outside the reviewed set, or a
lock claiming a hash the build script does not. titles that are free to READ and
not free to CARRY -- k&r, ostep, crafting interpreters -- are yours to add by hand,
the same rule as zork. 36 MB fetched, ~50 MB on the stick once the python text tree
is expanded. the console has no pdf renderer, so read them with the arsenal's
mutool: `mutool draw -F txt books/modern-c.pdf | less`. a figure or photo the
text extraction drops is still viewable -- `view` renders it as characters too,
and `links` opens one inline (via `.links/links.cfg`) while reading a served
zim -- work mode only, since vault mode's tmpfs $HOME shadows the p3 copy.

and the vector atlas, because xos is text-first behind a serial vt320 -- zero
pixels, pre-unicode on the bottom tier -- and a raster map tile is dead weight
there. a vector line is not, because `atlas` rasterizes it itself, onto a
character grid, at whatever tier the terminal actually has. `arsenal/build-maps.sh` stages Natural Earth
layers into `maps/` -- coastlines, country borders, rivers, lakes and named places,
at two zoom resolutions (1:110m and 1:50m) -- each pinned by sha256 and recorded in
`arsenal/maps.lock`. Natural Earth is public domain, so unlike books.lock there is
only one licence in the column, and gate G65 still checks it is that one. 11 MB
fetched, 3 MB staged (gzipped). `atlas` reads it at whatever the terminal has:
braille dots where it is utf8, connected DEC line-art (`─│┌┐`) on a real vt320,
plain ascii on a pre-ANSI vt52 with zero escape bytes at all -- colour on top of
any of them where the terminal has it. `atlas` alone opens the whole
world, interactive, vim keys to pan and zoom; `atlas paris` opens centred on a
match; `atlas --render --bbox=-10,35,40,60` renders once and exits, for a pager or
a slow line.

carried binaries can't run from noexec p3 directly -- `arsenal/xexec` opens a
single-use exec surface: tmpfs mounted exec, the tool copied in, the mount flipped
read-only, torn down on exit. `xexec -t dir entry` stages a whole interpreter tree
instead of one binary -- how carried python runs, since its `.so` extensions need a
dlopen that noexec p3 can't give directly.

the FlashBlu30's hardware write-protect switch is a per-boot mode: on is vault (stick
unalterable, runs in ram, zero trace, nothing persists), off is work (p3 unlocks
read-write, loot persists). it has to be a confirmed hardware switch, not a firmware
toggle, or vault mode is fiction -- that is why a stick with a real one is named.

playbook: attest (clean boot, prove it -- cmdchamp 29 / scenario 10), unlock p3, reach
disks over usb only (the host's internal nvme/sata never enumerates, by design), run
tools through xexec, phone home over the wireguard tunnel and ssh back down it. no
network at all: `qr` shows a key or config as a scannable code, read off by a phone.

two things never rebuild from source: your p3 secrets and your signing keys. back
both up offline, apart from the stick and each other -- a fireproof metal plate,
ideally split. everything else -- image, stick, tools -- rebuilds from source. for
the whole stick at once -- p3 included -- `./build.sh clone /dev/SRC /dev/DST` writes
a verified spare: it reads the source read-only, guards the target like a flash
(whole, removable, model typed back), copies the LUKS state as ciphertext so the
spare unlocks with the same passphrase, and reads every byte back under direct i/o
before it calls the copy good. gear beyond the boot stick: the 256 GB XOS-KNOW stick,
a passive usb<->sata/nvme adapter (reach a host's internal disk), a usb-a<->usb-c
adapter, and a second cloned FlashBlu30 stored apart.

provisioning: `build.sh usb /dev/sdX`, then `build.sh addstate /dev/sdX` for the
luks p3. the arsenal is built into `arsenal/` (run the builders from the repo root;
`$XOS_ARSENAL` points provisioning elsewhere) before it can be laid down -- nothing
in the signed image builds it. the tools, all required (`arsenal.lock` attests each one):
`arsenal/build-arsenal.sh` (the Go tools -- ffuf, httpx, nuclei, subfinder, dnsx,
gobuster, chisel, ligolo), `arsenal/build-arsenal-c.sh` (the static-musl C tools --
masscan, tcpdump, socat, nmap, hydra, john, and the rest -- plus `arsenal/build-terminfo.sh`,
the terminal entries testdisk, photorec and dvtm cannot start without), `arsenal/build-python.sh`
(carried python + sqlmap + impacket), `arsenal/build-ca.sh` and `arsenal/build-kiwix.sh`.
the knowledge, optional: `arsenal/build-wordlists.sh`,
`arsenal/build-docs.sh`, and `arsenal/build-games.sh` +
`arsenal/build-books.sh` + `arsenal/build-maps.sh` for the if library, the
reference shelf and the vector atlas onto the XOS-KNOW stick. each is pinned;
run whichever you carry. then
`arsenal/provision.sh /dev/sdX3` opens p3 and lays down `tools/` + the arsenal --
only what `arsenal.lock` attests ships, and a missing or drifted tool refuses the
whole run, naming the builder to re-run --
write-protect off (work mode) first, since p3 has to be writable. idempotent --
re-run to update.
