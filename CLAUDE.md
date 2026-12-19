# dotfiles — session notes

Operational knowledge for working on this repo. README.md is the setup guide
and `docs/` covers each subsystem (`automation`, `git`, `mail`, `maintenance`,
`security`, `shell`, `writing`) — this file is only what those don't say.

## The path is hard-coded and that is deliberate

Every symlink in the `Makefile`, plus `git/gitconfig`, `paths.env`, the launchd
plists, and the pandoc template, is rooted at `~/git/dotfiles`. Cloning
anywhere else breaks all of them, so every target that writes to the machine
depends on `require-location` and stops with an explanation instead. Don't
"fix" this by parameterizing the path — the plists and gitconfig can't read a
variable.

## Clone needs `--recurse-submodules`

`security/betterfox` is a submodule (upstream Betterfox). A plain clone leaves
it empty and `make firefox` produces a `user.js` missing the hardening base,
with no error. `git submodule update --init` after the fact.

## This repo is the authority on tool *presence*

`homebrew/brewfile` + `dots brew-check` is the single check for "is the tool
installed." Other repos deliberately defer to it — `~/git/website`'s
`doctor.sh` used to duplicate it and was changed to stop. When adding a
dependency to any project here, add it to the brewfile rather than adding
another presence check downstream.

## `make install` also installs scheduled jobs

It is not only symlinks — it loads the launchd plists (`brewupdate`,
`decksync`, `resticcheck`, `mailsync`). A job that "isn't running" on a new
machine usually means `make install` was skipped or run before the target
config existed.

`make harden` and `make touchid` are deliberately **not** part of `install`:
they need sudo and change system state beyond this repo. Same for `make macos`
and `make chsh`.

## The weekly brew job upgrades formulae only, deliberately

`bin/homebrewupdate.sh` runs `brew upgrade --formula`. The `--formula` is
load-bearing: a bare `brew upgrade` takes `installed_formula|installed_cask`,
so it also rewrites apps in `/Applications`, and a launchd agent cannot do
that. Two independent walls, both hit on 2026-09-21:

- **sudo.** A cask install ends in `sudo -E -- chgrp -hR admin <app>`, and
  there is no terminal under launchd to read a password from. The bitwarden
  upgrade failed *after* moving the new app into place and its rollback failed
  too, leaving `Bitwarden.app` group `staff` where every other app is `admin`.
- **App Management (TCC).** Modifying another app's bundle needs that grant,
  and the process asking is Homebrew's vendored ruby — so it surfaces as a
  `"ruby" was prevented from modifying apps on your Mac` notification with
  nothing actionable behind it.

Neither is worth defeating. The grant would be tied to the portable-ruby
binary, which `brew update` replaces on its own schedule (it did so in that
same run), revoking it again; and an askpass helper or NOPASSWD sudoers rule
would hand every background process on the Mac the ability to rewrite
`/Applications`.

But "cask" is not "app". `bin/caskclassify.py` splits the outdated ones by
**artifact**, not by name: a cask whose artifacts are all in a small allowlist
(`font`, `binary`, `manpage`, `*_completion`) writes nothing into
`/Applications` and needs no sudo, so the job upgrades it like a formula.
Anything with an `app`/`pkg`/plugin artifact — or any artifact kind not on the
list — is reported for you. `font-*` would have worked as a name rule today,
but it is a convention; the artifact list is the thing that actually decides.

SAFE is an allowlist **so an unrecognised artifact kind fails to `manual`**.
`tests/cask-check.sh` (`make cask-check`, and CI on both platforms) pins that:
it asserts a made-up artifact kind classifies `manual`, so turning the
allowlist into a denylist breaks the build rather than shipping the next new
artifact type unattended.

Most casks never reach any of this: brew skips `auto_updates true` and
`version :latest` casks, which keep themselves current. Of 30 installed, 22
were skipped, 5 fonts were `auto`, 3 apps were `manual`.

The Brewfile's 20 `mas` entries are the third update path, and the easiest to
forget: `brew upgrade` does not touch them, and macOS's own "Automatically
update apps" does not reliably either — it was **on**
(`com.apple.commerce AutoUpdate = 1`) while Litterbox sat four releases behind.
So the job reports them too. Not upgrades: `mas update` documents *"Requires
root privileges to update apps"*, which is the same wall as an app cask, so
attempting it unattended would just manufacture another half-applied upgrade.
`mas outdated` is read-only and works fine as you.

Everything that needs you — app casks and App Store apps alike — accumulates
into one `needs_hand` list and produces **one** notification with a total.
Adding a fourth source means appending to that list, not adding a notification.

The job also runs `brew bundle check` against `homebrew/brewfile` weekly. That
is the check that catches the *other* failure mode, the one `brew outdated`
structurally cannot see: a cask whose Caskroom record was purged by a failed
upgrade is not outdated, it is invisible — the app sits on disk working and
current while brew reports "Not installed" and never updates it again. Recover
one with `brew install --cask --adopt <token>`.

## fish functions are the user-facing surface

`shell/fish/functions/` is where the day-to-day commands live — `dots`, `site`
(a thin wrapper over `~/git/website`'s scripts that only removes the `cd`),
`gitstatus`, `pushrepos`, `cite`, `citecheck`, `linkcheck`.

**Prefer extending an existing function to adding a near-duplicate.** The
helpers `__help_requested`, `__require`, `__need_path`, and `__site_registry`
exist so every function handles `--help` and missing-dependency cases the same
way; a new function that skips them is inconsistent in a way lint won't catch.

Logic that needs real testing gets **extracted to `bin/` as Python** and called
from the fish wrapper — that is why `bin/citecheck.py` and `bin/zotcheck.py`
exist alongside `citecheck.fish` / `zotcheck.fish`. Quoting non-trivial logic
through a fish string is how those got hard to edit in the first place.

## Two repo-status tools, deliberately

`gitstatus` (fish function) is the fast, **offline**, git-only check — dirty
trees and ahead/behind across `~/git`. Unchanged; keep it that way.

`dots status` (`bin/projectstatus.py`) is the wider one: it adds CI state via
`gh` (network) and **pipeline staleness** — whether a repo that generates files
into another repo is ahead of what it generated. Only `~/git/cv` and
`~/git/syllabi` do that, and neither shows up as a dirty tree anywhere, because
the generated files are committed in the *website* repo. That is how the course
pages drifted a full academic year behind their syllabi with nothing reporting
it.

The staleness probes compare **content**, and both cheaper checks are wrong —
`make -q` compares mtimes (git does not preserve them) and treats every
`.PHONY` target as permanently stale, while comparing commit times fails on cv
because `make publish` pushes the website repo first and the source repo last,
so the source commit is always newer even right after a clean publish. The
reasoning is recorded in `bin/projectstatus.py`; read it before swapping in
something faster.

`dots status` uses `WEBSITE_REPO` by default. An explicit `--root` keeps both
probes inside that tree. A failed probe is distinct from stale content.

## Lint checks the repo, `make check` checks the machine

`make lint` fans out to `lint-shellcheck`, `lint-fish`, `lint-python`,
`lint-luacheck`, `lint-secrets`; `lint-plists` is separate because it needs
macOS. `make check` runs no lint: it is `doctor` + `macos-check` + `brew-check`
plus the drift checks that compare this repo against machine state
(`nvim-drift`, `mail-drift`, `agent-drift`; `brew-drift` is run by hand). Drift
is expected and informational — it is not a failure the way lint is.

`make help` is the target reference (rendered from the `## group |` tags);
docs point at it rather than re-listing targets, because the copies drifted.

`agent-drift` is the exception: a drifted LaunchAgent is not a difference of
opinion, it is the machine running code this repo no longer contains. Installing
an agent is a one-time copy, so editing a plist here reaches nothing until
`make <agent>` runs again — resticcheck spent a month invoking `archbackup
check` after that function became `arch backup`, waking the Mac every Sunday to
write a fish parse error into the backup-verification log while `doctor` stayed
green. Both it and `doctor`'s loaded-agent loop read the `AGENT_PLISTS` table,
so a fifth agent is one row, not two lists. It compares normalized JSON rather
than bytes, because two of the four plists differ from their installed copies in
comments alone.

## GPG renewal

See docs/gpg.md. Keep normal-keyring checks public-only in bin/gpgrenew.py.
Run `python3 -B tests/gpgrenew.py` on macOS with GnuPG 2.5 to exercise an
export and fresh restore with disposable keys. The test substitutes temporary
homes after testing path rejection and simulates both drives and resume.
It cannot verify real mounts, protected-key pinentry or card deployment.

## Website integration

Keep the Fish registry pointed at the website checkout's scripts/blog.
The Neovim publish mapping reads the "  -> content/..." line on success.
Preview takes a vault note, while serve uses the repository content tree.
The website owns its pinned Hugo and Python environment. Brew provides
the host tools and the existing pre-push hook still calls preflight.sh.
