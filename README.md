# Dotfiles

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A macOS-focused, speed-oriented development and **prose-writing** environment.
Everything is symlinked from `~/git/dotfiles` via a `Makefile` — the real configs
live in this repo, and the places apps look for them (`~/.config/fish`,
`~/.gitconfig`, …) just point here — so a new machine comes up the same as the
old one. The editor (Neovim), terminal (Ghostty), multiplexer (tmux), shell
(fish), and color theme (**Nord**) are all wired to work together.

> **Platform:** macOS only, Apple Silicon (Homebrew at `/opt/homebrew`). It uses
> `pbcopy`/`pbpaste`, `launchd`, `osascript`, Automator services, and symlinks
> Ghostty into `~/Library/Application Support`.

**Note**: I had Claude write this up largely so I know where to look when
something breaks or I forget a command. If something doesn't make sense, it's
probably really internal to my system. Feel free to reach out, but all of this
is beyond my abilities to troubleshoot.

This page is the setup guide and the day-one commands. Everything deeper is in
[`docs/`](docs/) — see [the table below](#where-to-go-next).

---

## Setup

```sh
# 1. Install the Xcode command-line tools (gives you git)
xcode-select --install

# 2. Clone to the expected location (~/git/dotfiles is hard-coded in the Makefile)
git clone --recurse-submodules https://github.com/<you>/dotfiles.git ~/git/dotfiles
cd ~/git/dotfiles

# 3. Install Homebrew (if needed) and all apps, CLIs, fonts
make apps

# 4. Symlink all configs and install the scheduled jobs
make install

# 5. Apply macOS system defaults (keyboard repeat, Finder, Dock, screenshots)
make macos

# 6. Set fish as the login shell (sudo; open a new terminal afterwards)
make chsh

# 7. Write Firefox user.js (launch Firefox once first, so the profile exists)
make firefox
```

Then finish the per-app setup:

| App       | One-time step                                                                               |
|-----------|---------------------------------------------------------------------------------------------|
| Firefox   | Launch Firefox once to create the profile, then run `make firefox`                          |
| Fish      | Run `make chsh` (requires sudo); open a new terminal afterwards                             |
| Neovim    | Launch `nvim`; `lazy.nvim` bootstraps plugins and Tree-sitter parsers install automatically |
| NeoMutt   | Follow [docs/mail.md](docs/mail.md) (Bridge password, `~/.mbsyncrc`, Keychain, `make mailsync`) |
| macOS     | Log out and back in for keyboard repeat changes to take full effect                         |

For the publishing and research tools, open a new Fish shell and check
`paths.env` against the local website checkout and Zotero exports. Use
`set -Ux WRITING_LOG_MACHINE <short-name>` once per Mac, replacing the
placeholder with its existing observation filename without `.json`.
Run `scripts/blog setup` in the website checkout, then `site doctor`.
`dots brew-check` verifies the installed tools. For missing items, run
`brew bundle check --file="$HOME/git/dotfiles/homebrew/brewfile" --no-upgrade --verbose`.
`dots status ARGS=--no-ci` checks local Git and generated content offline.

Optional, deliberately not part of `make install` because they need `sudo` and
change system state: **`make harden`** (home directory to `0700`, firewall,
automatic security updates) and **`make touchid`** (Touch ID for `sudo`).

> **Why `~/git/dotfiles`?** Every symlink in the `Makefile` is rooted there, and
> so are `git/gitconfig`, `paths.env`, the launchd plists, and the pandoc
> template. Cloning anywhere else breaks them, so every target that writes to
> your machine stops with an explanation instead.

---

## Day one

These commands work from any directory in Fish.

| Command          | Shows                                                                          |
|------------------|--------------------------------------------------------------------------------|
| `dots help`      | Every `make` target, grouped (`dots <target>` runs one from anywhere)          |
| `dots check`     | Every read-only health check; each problem line ends with the command that fixes it |
| `dots lint`      | Repo static checks — run after editing anything here                           |
| `site`           | Every website command                                                          |
| `<command> --help` | Usage for any fish function (`citecheck`, `readnote`, `mdexport`, …)         |
| `,` in Neovim    | Leader-key menu; `,?` lists every mapping                                       |
| `<Tab>`          | Completions for `dots`, `site`, `arch`, `docx2md`, `mdexport`, `mdlinks`       |

To review generated content without publishing, use `make -C ~/git/cv preview`
and `~/git/syllabi/publish-web.py --dry-run`. The macOS `cv` alias pastes from
the clipboard.

The writing and research functions are catalogued in
[docs/writing.md](docs/writing.md#writing-functions-and-aliases-fish), the
general shell ones in [docs/shell.md](docs/shell.md#functions-shellfishfunctions).

---

## Where to go next

| Doc                                      | Covers                                                             |
|------------------------------------------|--------------------------------------------------------------------|
| [docs/writing.md](docs/writing.md)       | Pandoc pipeline, Vale, Neovim, the writing functions, and the reading workflow (Zotero ↔ Obsidian ↔ website) |
| [docs/shell.md](docs/shell.md)           | Ghostty, fish (behavior, keybindings, aliases, functions), tmux    |
| [docs/git.md](docs/git.md)               | Git config, signing, hooks, remotes/CI, Dependabot workflow        |
| [docs/mail.md](docs/mail.md)             | NeoMutt + Proton Bridge setup, keybindings, background sync        |
| [docs/automation.md](docs/automation.md) | `bin/` scripts, launchd agents, macOS Services                     |
| [docs/security.md](docs/security.md)     | SSH, [GPG renewal](docs/gpg.md), Firefox/Betterfox, Secretive, system hardening           |
| [docs/maintenance.md](docs/maintenance.md) | The health checks, the repo layout, where values live, dated checkpoints |

[CHANGELOG.md](CHANGELOG.md) has what changed and when.

---

## Credits

Many of these files have been refined over years from sources I've mostly
forgotten — if something here deserves attribution, let me know.

- `ipic` is originally by [Dr. Drang](https://github.com/drdrang/ipic).
- `mdlinks` descends from the `md - Links - Safari Tabs` and `md - Links -
  Firefox Tabs` services in [Brett Terpstra](https://brettterpstra.com)'s
  [Markdown Service
  Tools](https://brettterpstra.com/projects/markdown-service-tools/). It is
  rewritten here as a shell command rather than a macOS Service, but the
  URL-cleaning and short-reference-label scheme are his.
