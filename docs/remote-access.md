# remote access

off by default, switchable on only from the encrypted partition -- an attacker
holding the stick can't see it exists.

the model is dial-OUT. xos connects over wireguard to a machine you control --
its peer -- and the ssh server binds the wireguard address alone. xos never opens
a port on the network it's plugged into: a port scan from that LAN finds nothing.
you reach xos by sshing back down the tunnel.

no wifi driver ships -- a wifi chip needs a firmware blob, and a blob in the image
is a build failure. the host's own wired port works if it is intel (`e1000e`) or
realtek (`r8169`) -- the two onboard NICs that need no blob. anything else, use usb:
an android tether or a usb-ethernet dongle both enumerate as a wired NIC over xhci
and need no firmware. `udhcpc` runs on whatever link comes up, keeps the lease
renewed for as long as the stick is up, and says as little as a dhcp client can:
no hostname, no vendor string (busybox would otherwise announce `udhcp <version>`
in every request). what remains is the shape of the request itself -- a linux
client asking for an address -- which no dhcp client can hide.

enable it with two files at the root of p3 (mounts at `/tmp/home`); a complete
worked example, both sides, is step 8 of `docs/first-stick.md`:

    wg0.conf          your private key, the peer's public key + endpoint, Address =
    authorized_keys   the peer's public ssh key -- or bake it into the image
                      with XOS_SSH_KEY=peer.pub ./build.sh all

next unlock, init brings up `wg0`, generates the ssh host key on p3 if absent, and
starts dropbear bound to the tunnel. auth events land in `/tmp/ssh.log` (tmpfs,
gone at reboot). pubkey only -- password auth is compiled out, xos is single-user
root. an ssh login gets the console's shell -- vi mode, the prompt, history, the
verbs -- through `/etc/profile`.

wireguard roams, so a changed ip resumes rather than resets, and abduco keeps the
session alive: ssh back in, `abduco -a work`, into what was running.
`dropbearkey`, `dbclient` and `wg` ship for driving it by hand.
