# secure boot and the chain

    firmware (secure boot, your enrolled keys)
      verifies -> signed UKI  (kernel + cmdline in one signed PE)
                    carries -> verity root hash + the root's PARTUUID
                                 covers -> every block of a read-only squashfs

one key at the top, complete coverage at the bottom.

a signature says who signed an image, never when -- so an old release stays
bootable forever unless something says otherwise. `revoked` is that something: the
authenticode digest of every image that must never boot again. `revoke` reads the
digest sbsign actually signed out of the one field that holds it and demands its own
match, so an image can't revoke itself by planting a digest in its own unsigned space.

`./build.sh dbx` writes it two ways -- the qemu varstore for the self-test, and
`/xos-keys/dbx.auth` on the stick, the form real firmware takes. enroll it in setup
mode with the keys, **before** `PK.der` (enrolling PK turns enforcement on); firmware
then refuses the old image exactly where it refuses an unsigned one. adding a
revocation to a machine already enforcing means re-entering setup mode -- the shipped
`dbx.auth` carries no KEK signature, and user mode accepts only signed updates.
entries are permanent.

## your keys

`./build.sh all` generates a platform key (PK), key-exchange key (KEK) and
signing key (db) under `keys/`; the public halves land on the stick under
`/xos-keys/`. the private halves are encrypted with a passphrase it asks for, and
every later build asks again. `keys/` is gitignored.

1. in firmware setup, clear the existing keys / enter setup mode
2. enroll `db.der`, `KEK.der` and (if present) `dbx.auth`, then `PK.der` last --
   enrolling the PK exits setup mode and turns enforcement on

no shim and no MOK: you hold the only key, on purpose.

**danger.** replacing the platform key removes the vendor chain. any other OS on
that machine that relied on the factory keys -- Windows especially -- stops booting
until you restore them, and a few laptops have bricked on non-factory PKs. only do
this on hardware you own and can reflash.
