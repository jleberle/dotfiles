# YubiKey renewal on Ahsoka and Leia

**Renew in April 2028**, before May 20. Extend the existing three subkeys
to **2030-05-20**. Both Macs use the same YubiKey. Git selects the primary
fingerprint and GnuPG uses the card for signing. The primary has no expiry.
The two encrypted offline backups hold the full private key.

Run `gpg-renew status` for public dates without the card. It returns nonzero
within 60 days of expiry or on a failed check. `make doctor` reports this as
a warning. Neither runs on a schedule or tests the card. Start a fresh fish
session after updating dotfiles to drop any cached legacy functions.

| Role | Fingerprint |
| --- | --- |
| Primary | `17904CDD2FA1441662D0CCD1E0646B558C79DB58` |
| Signing | `736E4EB1083C5117184BB31EF8AF07A555B2115A` |
| Encryption | `BB03A1B6D4CD1ACEB78AFD8E939C807B2F17E066` |
| Authentication | `4BD1A80979C3EC04F2272B0D44ACC77D21D836DE` |
| Unused Leia auth, leave unchanged | `89B694522B71A50BA516AE07961C67C4533BAA7D` |

Keep the revoked signing and encryption secrets ending `236FF0491C8A490E`
and `BE77A602C798738D` for recovery. Never import `key.asc` into the normal
keyring. Never use a wildcard for [expiry changes](https://www.gnupg.org/documentation/manuals/gnupg/OpenPGP-Key-Management.html).

## Guided renewal

On the first Mac start in a fresh fish terminal with **both drives and the
YubiKey disconnected**. Have the drive passwords, original GPG passphrase,
YubiKey PIN and trusted SHA-256 records available offline. Use the normal
home directory only if it is local and unsynced. Confirm GnuPG 2.5.x and
`pinentry-tty` are installed before disconnecting from the network.

```fish
gpg-renew
```

1. Disconnect networking yourself. Follow the prompts to unlock **01 only**.
   Confirm the physical device and UUID. The wizard requires external,
   encrypted APFS volumes named GPG-BACKUP-01 and GPG-BACKUP-02, private
   directory permissions and 32 MiB free on each. It checks volume identity
   across remounts. You must confirm the original identity against your records.
2. Press Enter for the original source in 2028. Paste the five trusted hashes
   individually. In later cycles enter the last verified generation name
   (e.g. `renewal-2028`) and its three hashes. Never take the trusted values
   from the drive being checked. Enter secrets only at macOS or pinentry prompts.
3. Confirm **2030-05-20** for the 2028 renewal. The suggested date is May 20
   two years after the later of the current year and the last active expiry year.
   The wizard imports into an isolated drive directory, checks all seven secrets,
   extends the three active fingerprints, exports, verifies a fresh restore
   and tests signing and encryption. Save the displayed hashes independently
   before approving the new generation on 01.
4. Connect 02 when asked. Approve the copy, eject and physically unplug 02,
   then reconnect and unlock it for a second restore test. Keep 01 mounted
   until prompted. Previous generations stay in place. Temporary agents and
   directories are cleaned up automatically. Only `public.asc` and a private
   `report.txt` go into the printed `~/gpg-renewal-…` transfer folder.
5. Eject and disconnect both backups. Approve public import on this Mac.
   Insert the YubiKey when prompted, check serial and PIN/touch settings,
   then respond to the signing, encryption, SSH and Git tests.
6. Transfer the folder privately to the second Mac. Run
   `gpg-renew deploy /path/to/transfer-folder` there. Supply the expected
   date and public hash from the independent record. Keep the completed
   report with both Mac results and return the drives to separate safes.
   Update GitHub and other public copies manually, check a new pushed signed
   commit, and schedule the next renewal for April 2030.

### If interrupted

Stop on a mismatch. Preserve old backups and any incomplete generations.
If 01 has a complete new generation and you recorded its trusted hashes,
run `gpg-renew resume` with drives disconnected. It verifies that generation
without extending again and accepts an existing identical copy on 02.
Partial or conflicting copies require manual inspection. If only deployment
failed, rerun `gpg-renew deploy` with the saved folder on the affected Mac.

After a crash, inspect the exact printed temporary paths on the encrypted
volumes. Stop any leftover agents with `gpgconf --homedir PATH --kill all`
before removing only confirmed temporary directories. Never delete a
generation or reset the card to recover from a failed check.

## Manual fallback and reference

Use the following only when performing the steps individually. Skip this
section after a successful wizard run.

### Prepare backup 01 offline

Use the December 2026 recovery packet alongside this guide. Work one command
at a time in a fresh fish shell on a trusted Mac. **Stop on any failure or
mismatch.** Disconnect networking and the card, leave 02 disconnected, unlock
01 and manually confirm drive identity, encryption, free space and hashes
against your trusted record. The helper checks mount location and permissions,
which cannot prove drive identity or encryption. Use GnuPG 2.5.x and enter
passphrases only in pinentry.

```fish
set -gx GPG_TTY (tty)
umask 077
set B /Volumes/GPG-BACKUP-01
set P 17904CDD2FA1441662D0CCD1E0646B558C79DB58
set D 2030-05-20
diskutil info "$B"
gpg --version
cd "$B"
shasum -a 256 key.asc public.asc revoke.asc subkeys-ahsoka.gpg subkeys-leia.gpg
```

For later cycles use the latest verified generation as the source, check
its manifest and adjust the target date and generation name. Keep temporary
homes directly under the volume root. Confirm each mktemp path before use.

```fish
set H (mktemp -d "$B/renewal.XXXXXX")
chmod 700 "$H"
printf 'pinentry-program %s/bin/pinentry-tty\n' (brew --prefix) > "$H/gpg-agent.conf"
gpg --homedir "$H" --import "$B/key.asc"
gpg --homedir "$H" --list-options show-unusable-subkeys --list-secret-keys --with-subkey-fingerprint
```

Confirm a full `sec` and all six `ssb` secrets including both revoked ones.
The next command changes only this isolated copy. It checks the inventory,
calls `--quick-set-expire` with three explicit fingerprints and checks dates.

```fish
gpg-renew extend "$H" "$D"
gpg --homedir "$H" --list-options show-unusable-subkeys --list-keys --with-subkey-fingerprint "$P"
```

### Stage and test before copying

Review the dates above. Preserve both original device exports as historical
files. The renewed full `key.asc` becomes authoritative after both tests.

```fish
set N (mktemp -d "$B/exports.XXXXXX")
chmod 700 "$N"
cd "$N"
gpg --homedir "$H" --armor --output key.asc --export-secret-keys "$P"
gpg --homedir "$H" --armor --output public.asc --export "$P"
cp -p "$B/revoke.asc" revoke.asc
shasum -a 256 key.asc public.asc revoke.asc > SHA256SUMS
gpg --homedir "$H" --list-packets public.asc
```

Inspect for public packets only. For each restore test set `V` to the
verified volume and `R` to the export directory being tested.

```fish
set V "$B"
set R "$N"
set T (mktemp -d "$V/verify.XXXXXX")
chmod 700 "$T"
cp "$H/gpg-agent.conf" "$T/gpg-agent.conf"
gpg --homedir "$T" --import "$R/key.asc"
gpg-renew verify "$T" "$D"
gpg-connect-agent --homedir "$T" 'KEYINFO 31CB616BBF0A0F5D0A3C3DB53D0B0A6770050B57' /bye
gpgconf --homedir "$T" --kill all
echo "$T"
```

Require seven available secrets, expected dates, successful signature and
encryption round trip, and a KEYINFO record for auth. The helper tests
signing and encryption. Auth availability alone does not test SSH. Check the
printed path and remove only that temporary verify directory before repeating.

1. Create a **new** generation on 01. Stop if it exists. Repeat with `V`
   set to `/Volumes/GPG-BACKUP-02` only after unlocking and checking 02
   with `diskutil info`. Compare each manifest with the staged one.

   ```fish
   mkdir -m 700 "$V/renewal-2028"
   cd "$V/renewal-2028"
   cp -p "$N/key.asc" "$N/public.asc" "$N/revoke.asc" "$N/SHA256SUMS" .
   cmp SHA256SUMS "$N/SHA256SUMS"
   shasum -a 256 -c SHA256SUMS
   cd "$B"
   ```

2. Eject and independently unlock 02. Recheck identity and hashes. Set
   `V` to 02 and `R` to `"$V/renewal-2028"`. Repeat the restore test
   starting at `set T`. Preserve previous generations on both drives.
3. Transfer only the inspected `public.asc` to a local unsynced folder.
   Run `gpgconf --homedir "$H" --kill all`, then `cd ~`. Review
   `printf '%s\n' "$H" "$N"` and remove only those exact temporary
   directories. Keep both generation directories. Eject and disconnect
   both backups before reconnecting networking.

### Deploy on each Mac

Import only the verified public export with `gpg --import /path/to/public.asc`.
Insert the card, run `gpg --card-status`, `gpg-renew status` and
`gpg --list-secret-keys --with-subkey-fingerprint`. Expect serial 42150346,
forced signature PIN, touch enabled, the new dates, `sec#` and three active
`ssb>` entries. Leia's unused auth may show `ssb#`. No card reset, PIN
change or key transfer is needed.

In a fresh disposable directory on each Mac, run these checks and require
success at every step. Remove the test directory after inspection.

```fish
printf 'Renewal test\n' > test.txt
gpg --local-user 'F8AF07A555B2115A!' --detach-sign test.txt
gpg --verify test.txt.sig test.txt
gpg -r '939C807B2F17E066!' -o test.gpg -e test.txt
gpg -o plain.txt -d test.gpg
cmp test.txt plain.txt
gpg --export-ssh-key '44ACC77D21D836DE!' > auth.pub
env SSH_AUTH_SOCK=(gpgconf --list-dirs agent-ssh-socket) ssh-add -T auth.pub
git init
git commit -S --allow-empty -m 'Renewal test'
git verify-commit HEAD
```

If needed, launch the agent with `gpgconf --launch gpg-agent`, set
`GPG_TTY` as above, run `gpg-connect-agent updatestartuptty /bye` and
recheck card status. Check each provider's current procedure before updating
GitHub and other public copies. Verify a new pushed signed commit. Record
renewal and expiry dates, hashes, both restore results, both Mac results and
the authoritative generation in the recovery packet. Return drives to
separate safes and plan the next renewal for April 2030.
