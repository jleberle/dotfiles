# Maintenance: checks, health, and Makefile targets

When something feels off — a command missing, a config not applying, a fresh
machine acting differently — start here. Two commands cover most situations:

- **`make check`** — every read-only health check at once (symlinks, keys,
  macOS defaults, Homebrew packages, and nvim/mail/launchd-agent drift). Anything wrong prints a
  `WARNING: ... (run: make <target>)` line that names the fix.
- **`make lint`** — checks the repo's own files for mistakes (shell scripts,
  fish syntax, Python, Lua, and a scan for accidentally committed secrets). Run
  it after editing anything in the repo.

Beyond those two: **`make writing-check`** tests the writing helpers
(`citecheck`, `zotcheck`, `readnote`, `mdlinks`) against fixture data, and two
macOS-only checks — **`make lint-plists`** (validates the launchd/Automator
files) and **`make nvim-check`** (boots Neovim headless in a throwaway
environment) — normally run in CI, not by hand.

All of these work from any directory via `dots`, e.g. `dots check` (see
[Shell → Functions](shell.md#functions-shellfishfunctions)).

## Check system

### Symlinks, keys, and shell

```sh
make doctor
```

Checks every symlink created by `make install` — including whether each one
still *resolves*, since a link left pointing at an old checkout path is a
symlink that leads nowhere and used to pass this check — plus: SSH keys exist
(`secretive_github.pub`, `secretive_codeberg.pub` — ssh-config points at the
Secretive/Secure Enclave keys, not `id_*`), `~/.ssh`/`~/.gnupg` and the private keys are
owner-only (no group/other access), fish is set as the login shell, the
vale styles directory is populated, a GPG secret key is present, and any
installed launchd agents (mailsync, brewupdate, resticcheck,
decksync) are actually loaded — not just that their plist files exist.

If the resticcheck agent is installed, it also reports how long it has been
since the backup last *passed* an integrity check (not merely ran one — a check
that skips because the drive is unmounted exits 0). Warns above 35 days, or if
no successful check has ever been recorded. See
[Security → Backup integrity](security.md#optional-system-hardening-separate-targets).

### macOS defaults

```sh
make macos-check
```

Reads every key set by `make macos` and warns on any that are missing or set
to the wrong value. Run this after a macOS version upgrade to catch keys Apple
silently removed or changed.

### Brewfile packages

```sh
make brew-check
```

Runs `brew bundle check` to verify every package in the Brewfile is installed.
Fast way to spot drift after `brew cleanup` or a fresh clone. This also covers
the CLI tools the rest of the setup depends on — delta, vale, pandoc, tectonic,
lazygit, the LSP servers, and the formatters are all Brewfile entries, so the
Brewfile stays the single list to keep current.

### Brewfile drift (reverse direction)

```sh
make brew-drift
```

Lists formulae/casks that are **installed but not in the Brewfile** — the
reverse of `make brew-check`. Catches ad-hoc `brew install`s that would vanish
on the next machine. Informational only (a dry run); deliberately-untracked
items will also appear, so it never removes anything.

## Repository layout

| Path | What lives there |
|---|---|
| `Makefile`, `paths.env` | install/check targets; workflow locations (single source of truth) |
| `bin/` | scripts on `$PATH` — see [Automation](automation.md#bin) |
| `shell/` | fish, Ghostty, tmux, bat |
| `git/` | gitconfig, lazygit, and the hooks wired in via `core.hooksPath` |
| `security/` | ssh, gpg, Firefox (Betterfox submodule + `user-overrides.js`) |
| `writing/` | Neovim, Pandoc, Vale, NeoMutt |
| `homebrew/`, `backup/`, `keynote/` | Brewfile and the launchd plists |
| `macos/services/`, `fonts/` | Automator workflows; Source Serif 4 static instances |
| `tests/` | `writing-check.sh`, `cask-check.sh` |

## Changing values (where things live)

Most paths that appear in several places are defined once and read everywhere.
A few constants live in multiple config languages that can't share a variable,
so changing them means editing more than one file. The map:

| To change… | Edit |
|---|---|
| **Repo location** | `Makefile` (`DOTFILES`) and `paths.env` (`DOTFILES_DIR`) — plus one that can't use the var: `git/gitconfig` `hooksPath` |
| **Workflow paths** (Zotero library, notes, archives, website) | `paths.env` only |
| **GPG key** (fingerprint / key id) | `git/gitconfig` (`signingkey`), `security/gpg.conf` (`default-key`), `writing/neomutt/gpg.rc` (`pgp_default_key`), `shell/fish/functions/gpg-master-done.fish` (`fingerprint` + subkey ids) |
| **Name / email / GitHub user** | `git/gitconfig` |
| **A new machine** (beyond Leia/Ahsoka) | `gpg-master-done.fish` (`switch $machine`) |
| **Homebrew prefix** | hardcoded `/opt/homebrew` (Apple Silicon) in `Makefile`, `conf.d/env.fish`, `config.fish`, `bin/homebrewupdate.sh`, `bin/mailsync.sh` |

The Nord palette is likewise repeated across `fish_prompt`, the FZF options,
`lazygit.yml`, ghostty, and nvim — different formats with no shared source.

## Dated checkpoints

Most maintenance here is triggered by a change — a new machine, a rotated key, a
drifted package. This one is triggered by a date, so it needs writing down.

**2028-05-20 — the GPG subkeys expire.** Signing, encryption, and authentication
all expire together (the primary has no expiry). Renewing them needs the offline
master mounted, which makes it the natural moment to also reassess post-quantum
subkeys.

### Post-quantum subkeys are deferred on purpose

GnuPG can already add an ML-KEM encryption subkey — `gpg --quick-add-key
<fingerprint> kyber1024 encr`, which produces a `ky1024_bp384` composite — and
the format is standardized: RFC 9980, *Post-Quantum Cryptography in OpenPGP*,
Proposed Standard, June 2026. It is deliberately not added here:

- **There is nothing to protect.** The threat a PQ encryption subkey answers is
  harvest-now-decrypt-later against encrypted mail. No PGP mail is sent or
  received on this setup, so there is no traffic to harvest and nothing the
  subkey would protect retroactively.
- **It costs a master-key window.** Adding any subkey means `gpg-master-import`,
  the only routine operation that puts the primary key on a networked machine.
  That exposure is precisely what the offline-master design exists to avoid, and
  spending one of those windows on a subkey that encrypts nothing is a net loss.
- **It can break the one case that matters.** A stranger sending an unsolicited
  encrypted message is the realistic scenario here, and their client may not
  parse an ML-KEM subkey. The cv25519 subkey is what keeps that case working.
- **It does not touch signing.** This key's daily job is signing commits, and
  an encryption subkey does nothing for that. RFC 9980 defines ML-DSA and
  SLH-DSA signatures as well as ML-KEM, but GnuPG implements only the KEM half —
  `gpg --version` lists Kyber under `Pubkey:` and no post-quantum signature
  algorithm.

Revisit at the 2028 expiry, when the master is mounted anyway and client support
has had longer to land. Move earlier only if someone actually starts sending
encrypted mail. Whenever it does happen, the new subkey's fingerprint has to go
into `gpg-master-done.fish`, and `$usb/key.asc` has to be re-exported *before*
`gpg-master-done` runs — the wipe-and-reimport discards anything the USB copy
does not carry.

### Signing is the exposed half now, and a fix means a new primary

Everything above assumes the threat is a future quantum computer, which makes
encryption the urgent half and signing the patient one. The NSA advisory of
2026-12-01 (*Immediate Actions to Push Toward PQC*) unsettled that assumption.
Its inventory list flags EdDSA and every elliptic curve below P-384, and Filippo
Valsorda's reading (<https://words.filippo.io/nsa-advisory/>, 2026-12-02) is
that 256-bit curves — Ed25519, X25519, and P-256 alike — have likely been
weakened by a **classical** attack. That is inference, not something the
advisory states, and the accompanying joint statement says the advances "do not
present an immediate and widespread threat." But if it holds, the order flips:

- **Encryption is still a non-issue.** No PGP mail means nothing to harvest,
  so the deferral above stands.
- **Signing becomes the live risk.** Recovering an Ed25519 private key from the
  published public key would let someone forge verified commits *now*, not
  after a quantum computer exists.
- **Subkey rotation cannot fix it.** The primary is `ed25519 [C]`, and it
  certifies the subkeys. If Ed25519 falls, an attacker certifies a subkey of
  their own under it. The fix is a new primary — new fingerprint, new
  `signingkey` in `git/gitconfig`, re-registration on GitHub and Codeberg, a
  new WKD entry — not a 2028 renewal.

Deliberately not done yet. The only algorithms GnuPG can move to today are
RSA-3072/4096 and P-384, which the advisory and Filippo both treat as a stopgap,
so migrating now means doing the whole new-primary migration twice — once to
RSA, again to ML-DSA when GnuPG implements it. Switching git to SSH signing with
an `ssh-mldsa44-ed25519` key is not a way around this yet: as of 2026-12-09
GitHub accepts that type for neither authentication nor signing (see
[Security → SSH key custody](security.md#ssh-key-custody-secretive)). And a personal commit-signing key
is far down the list of targets for an attack that is almost certainly
expensive.

**Tripwire:** if the attack is published, or anyone demonstrates practical
Ed25519 key recovery or forgery, stop waiting. Generate an RSA-4096 primary with
an RSA signing subkey immediately rather than holding out for ML-DSA, and stop
treating the 2028 expiry as the deadline. Likewise, if GnuPG ships ML-DSA
signatures before 2028, that is the moment to migrate once, properly. The SSH
side of the same question is in [Security → SSH key custody](security.md#ssh-key-custody-secretive).

## Makefile targets

`make help` (or plain `make`, or `dots help` from anywhere) lists every target,
grouped, from the `## group | description` tags on the target lines — that list
is the reference, so it is not repeated here.

`harden` and `touchid` are **not** part of `make install` — they touch system
files under `sudo`, so run them deliberately. `resticcheck` is optional and only
useful once `arch backup` is configured (see [Security](security.md)).
