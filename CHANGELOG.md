# Changelog

What changed, in broad strokes, newest first. Grouped by milestone rather than
by commit.

This file is deliberately shallow: it tells you *what* changed and *when*, not
why or how, and only the last few months keep their bullets. The reasoning lives in comments next to the code it explains, and
the working detail lives in [`docs/`](docs/). `git log` has everything else.

Anything needing action on a machine that is already set up is marked
**Action required**.

---

## 2026-12-10 — Leaner docs and fewer duplicate checks

- Target lists now live only in `make help`: the table in
  `docs/maintenance.md` and the README's day-one tables are gone (both had
  drifted). `make help` now lists `fonts`, which it used to hide.
- `make doctor` no longer re-checks tool presence (gitleaks/delta — that is
  `brew-check`'s job) or seeded mail files' existence (`mail-drift` reports it).
- `conf.d/options.fish` removed; its one setting (no greeting) moved to
  `config.fish`. The zsh-era "mirrors zsh/…" framing is gone throughout.
- `newdoc` renders `writing/pandoc/metadata.yaml.tmpl` as frontmatter instead
  of a hand-kept copy of it. The `mailsync` function now triggers the launchd
  job instead of running a second, unlogged sync.
- Older entries below were collapsed to their titles; `git log` has the detail.

## 2026-11-05 — pip packages are no longer tracked

- Removed `make pydeps`, `homebrew/requirements.txt`, the pip check in
  `make brew-check`, and the weekly job's pip reinstall. Their only package was
  PyYAML, for `~/git/website`'s writing log, which is now standard-library
  only. Nothing else under `~/git` imports it.
- The weekly job's "Hugo updated" notice now says to run `site doctor`. It used
  to name `site hugo-version` and `site csp`, neither of which exists any more.
- Optional, each machine: `python3 -m pip uninstall --break-system-packages pyyaml`
  removes the now-unused copy. Leaving it does no harm.

## 2026-10-27 — Python packages without a formula are tracked

- `homebrew/requirements.txt` lists pip packages the brewfile cannot carry
  (PyYAML, for `~/git/website`'s writing log). `make pydeps` installs them and
  `make apps` now runs it; `make brew-check` warns when `python3` cannot see
  one.
- `bin/homebrewupdate.sh` reinstalls them after its formula upgrade, because a
  `--user` install is per minor Python version — the 3.14 → 3.15 upgrade on
  2026-10-26 hid PyYAML from the new `python3`.
- **Action required (each machine).** `make pydeps` once. The weekly job runs
  the script from this checkout, so it picks up the new step on its own.

## 2026-09-22 — The weekly brew job stops trying to upgrade apps

- `bin/homebrewupdate.sh` runs `brew upgrade --formula`. A bare `brew upgrade`
  also upgrades casks, which a launchd agent cannot do: cask installs end in a
  `sudo chgrp` with no terminal to authenticate at, and modifying
  `/Applications` needs an App Management grant that Homebrew's vendored ruby
  does not have — the source of the `"ruby" was prevented from modifying apps
  on your Mac` notification.
- Casks are now listed in the log and notified about instead, to upgrade by
  hand. The old `brew upgrade --cask` step was already a no-op; the bare
  upgrade above it had claimed them first.
- **Action required (one-off).** That failed upgrade also purged brew's
  Caskroom record for bitwarden, so the app on disk is current and working
  while `brew info` says "Not installed" — nothing will ever update it again.
  Repair with `brew install --cask --adopt bitwarden`, which also re-runs the
  `chgrp` that left it group `staff` instead of `admin`.
- New `bin/caskclassify.py` splits outdated casks by artifact, so the ones that
  only drop fonts or a CLI symlink still upgrade unattended — five of the eight
  casks brew manages here are fonts. Only `app`/`pkg`/plugin casks are deferred
  to you. The allowlist is pinned by `make cask-check`, in CI on both
  platforms.
- The Brewfile's 20 `mas` entries are checked too — nothing updated them
  before. macOS's own "Automatically update apps" was switched on and still
  had Litterbox four releases behind. Reported, not upgraded: `mas update`
  needs root, the same wall as an app cask.
- Everything needing a hand, from any source, now produces one notification
  with a total instead of one per subsystem.
- The job now runs `brew bundle check` weekly, which is what catches a purged
  cask record — `brew outdated` structurally cannot, since a package brew has
  forgotten is never "outdated". It notifies separately and no longer lets
  "Brew update complete!" stand over an unresolved finding.

---

## 2026-09-13 — `mail-drift` stops punishing a second email address

- `mail_normalize` collapses a `;`/`,`-separated run of addresses to one, so
  listing your own second address in `other_email` is no longer permanent
  drift. It was, and the obvious way to silence it — deleting the line from
  the template — quietly removes the slot from every future machine.
- `~/.notmuch-config` now lists both non-primary addresses, so `notmuch reply`
  answers from the address the mail was actually sent to.

---

## 2026-09-12 — Resource pass: a dead backup check, and the prompt

- **Action required.** `make brewauto` and, if you use it, `make resticcheck`,
  to pick up the changed plists. `make install` covers `brewauto`; the other
  agents stay opt-in and must be re-run by hand. `make agent-drift` says which.
- The weekly restic integrity check had been dead since the 2026-08-12 rename
  below: the installed plist still invoked `archbackup check`. Reinstalled, and
  it passes again.
- New `make agent-drift`: compares the installed LaunchAgents against this
  repo's plists, which is the check whose absence hid the above. Part of
  `make check`.
- `brewupdate` and `resticcheck` now run as `ProcessType: Background`, so the
  unattended jobs no longer compete at full priority with foreground work.
- The fish prompt makes one `git` call per prompt instead of five: 46ms → 10ms.
- `mailsync.sh` no longer logs runs where nothing arrived; it counts them and
  writes the streak as one line. The 1 MB log cap had been discarding failure
  history to make room for "No new mail."
- New `brew` fish function: runs Homebrew under `umask 022`, so packages
  installed by hand stop landing in the Cellar as `drwx------`. `make apps` and
  `homebrewupdate.sh` already did this; the interactive path was the gap, and
  the source of all 32 drifted directories `make brew-check` was reporting.

---

## Before 2026-08-12 (titles only — see `git log`)

- 2026-08-12 — Merge the archival-scan functions into one dispatcher
- 2026-08-11 — Third audit pass: CI history, backups, the last of the Ruby
- 2026-08-11 — Second audit pass: Neovim, pandoc, mail
- 2026-08-11 — `umask 077` scoped to what it's good at
- 2026-08-11 — Naming conventions, written down
- 2026-08-10 — Uniform guards, fewer moving parts
- 2026-07-31 — GitHub is the sole public remote
- 2026-07-31 — Lint gaps, TPM removed
- 2026-07-08 — Reading workflow end to end; docs split out
- 2026-06-26 — CI permissions, dedup
- 2026-06-23–24 — CI on GitHub Actions
- 2026-06-22 — Full audit pass
- 2026-06-21 — Security hardening
- 2026-06-21 — Reading notes, `make update`, centralized paths
- 2026-06-16 — macOS Services
- 2026-06-15 — Zotero / Obsidian integration
- 2026-06-14 — Cross-machine sync
- 2026-06-11 — Academic writing pipeline
- 2026-06-10 — Future-proofing audit
- 2026-06-09 — Mail migration
- 2026-06-08 — NeoMutt, repo restructure, Betterfox, macOS defaults
- 2026-06-06 — Nord everywhere; SSH/GPG hardening
- 2026-06-01 — Audit fixes; MacTeX removed
- 2026-05-31 — Improvements & forward compatibility
- 2026-05-29–30 — Full rewrite: zsh → fish
