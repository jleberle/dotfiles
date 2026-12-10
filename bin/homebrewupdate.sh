#!/bin/bash

# Homebrew installs software meant to be world-readable; a by-hand run from
# fish would otherwise inherit env.fish's umask 077.
umask 022

LOG="$HOME/.local/brew_update_logs.txt"
TMPFILE=$(mktemp)
trap 'rm -f "$TMPFILE"' EXIT

# Failed steps, tracked per step (a `set -e` block on the left of `||` runs
# with errexit suppressed, so it never aborted and always reported success).
# Continuing after a failure is deliberate: a broken cask should not stop cleanup.
failed=0

# Real problems that are not update failures (e.g. Brewfile integrity), kept
# apart so the summary and notification name the right thing.
issues=0

# Everything only you can finish (app casks, App Store apps), collected so one
# run produces ONE notification with a total. Lines are pre-indented for the log.
needs_hand=""

# Run one labelled step; on failure, say so in the log and count it.
step() {
    local label="$1"
    shift
    echo "$label"
    # Capture the status into a variable rather than reading $? after `if !`,
    # where the negation has already rewritten it to 0.
    local status=0
    "$@" || status=$?
    if [[ $status -ne 0 ]]; then
        echo "*** FAILED: $* (exit $status)"
        failed=$((failed + 1))
    fi
    echo ""
}

{
    set -uo pipefail

    # Apple Silicon Homebrew; fall back to PATH so the "brew not found" guard fires.
    if [[ -x /opt/homebrew/bin/brew ]]; then BREW=/opt/homebrew/bin/brew
    else BREW=$(command -v brew || true)
    fi

    TIMESTAMP=$(date "+%Y-%m-%d @ %H:%M:%S")
    echo ""
    echo "Executed \"homebrewupdate.sh\" at $TIMESTAMP"
    echo ""

    if [[ -z $BREW ]]; then
        echo "*** FAILED: brew not found"
        failed=1
    else
        step "Updating Homebrew..."            "$BREW" update
        step "Checking for outdated packages..." "$BREW" outdated

        # Capture Hugo version before upgrade
        HUGO="$(dirname "$BREW")/hugo"
        HUGO_BEFORE=$("$HUGO" version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1 || echo "")

        # --formula, NOT a bare `brew upgrade`: casks that install apps need sudo
        # and macOS App Management, neither available to a launchd agent, and a
        # failed one leaves a half-applied upgrade (Bitwarden, 2026-09-21).
        # Full reasoning: CLAUDE.md, "The weekly brew job upgrades formulae only".
        step "Upgrading outdated packages..."  "$BREW" upgrade --formula

        # Notify if Hugo was upgraded: local Hugo now differs from the version
        # the website deploys with (~/git/website/.hugo-version, mirrored in
        # Cloudflare's HUGO_VERSION). `site doctor` and `site check` both flag
        # the mismatch; ~/git/website/docs/maintenance.md has the upgrade steps.
        HUGO_AFTER=$("$HUGO" version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1 || echo "")
        if [[ -n "$HUGO_BEFORE" && -n "$HUGO_AFTER" && "$HUGO_BEFORE" != "$HUGO_AFTER" ]]; then
            FOLLOWUP="site doctor, then ~/git/website/docs/maintenance.md (After Upgrading Hugo)"
            echo "Hugo updated: $HUGO_BEFORE → $HUGO_AFTER"
            echo "  → run: $FOLLOWUP"
            osascript -e "display notification \"Hugo $HUGO_BEFORE → $HUGO_AFTER. Run: site doctor\" with title \"Homebrew Update\" sound name \"Glass\""
            echo ""
        fi

        # Casks split by ARTIFACT (bin/caskclassify.py, an allowlist): font/binary-
        # only casks upgrade here like formulae; anything with an app, pkg, or
        # unknown artifact is reported. `auto_updates`/`:latest` casks never
        # appear — brew skips them.
        echo "Checking for outdated casks..."
        CASKS=$("$BREW" outdated --cask --quiet 2>/dev/null || true)
        if [[ -z "$CASKS" ]]; then
            echo "  none."
            echo ""
        else
            CLASSIFY="$(dirname "$0")/caskclassify.py"
            if [[ -x "$CLASSIFY" ]]; then
                # shellcheck disable=SC2086
                # Word splitting is the point: $CASKS is a newline-separated
                # list of cask tokens, which never contain whitespace.
                CLASS=$("$CLASSIFY" $CASKS 2>/dev/null || true)
            else
                echo "*** caskclassify.py missing — treating every cask as manual"
                CLASS=$(while IFS= read -r c; do printf 'manual\t%s\tunclassified\n' "$c"; done <<<"$CASKS")
                failed=$((failed + 1))
            fi

            AUTO=$(awk -F'\t' '$1=="auto"   {print $2}' <<<"$CLASS")
            MANUAL=$(awk -F'\t' '$1=="manual" {printf "%s (%s)\n", $2, $3}' <<<"$CLASS")

            if [[ -n "$AUTO" ]]; then
                # shellcheck disable=SC2086
                step "Upgrading font/CLI casks..." "$BREW" upgrade --cask $AUTO
            fi

            if [[ -n "$MANUAL" ]]; then
                while IFS= read -r c; do
                    needs_hand+="  cask      $c"$'\n'
                done <<<"$MANUAL"
            fi
        fi

        # Mac App Store apps are reported, not upgraded: `mas update` needs root,
        # the same wall as an app cask, and macOS's own auto-update proved
        # unreliable. `mas outdated` is read-only.
        MAS="$(dirname "$BREW")/mas"
        echo "Checking for outdated App Store apps..."
        if [[ ! -x "$MAS" ]]; then
            echo "  skipped: mas not installed (it is in the Brewfile; run: make apps)"
        else
            MAS_OUT=$("$MAS" outdated 2>/dev/null || true)
            if [[ -z "$MAS_OUT" ]]; then
                echo "  none."
            else
                while IFS= read -r a; do
                    # `mas outdated` right-aligns the app id, so strip the
                    # leading padding before it goes in the shared list.
                    a="${a#"${a%%[![:space:]]*}"}"
                    [[ -n "$a" ]] || continue
                    needs_hand+="  app store $a"$'\n'
                done <<<"$MAS_OUT"
                echo "  $(grep -c . <<<"$MAS_OUT") outdated — listed below."
            fi
        fi
        echo ""

        # --prune=all drops old Cellar versions now rather than after 120 days;
        # the lost downgrade window is covered by the weekly restic backup.
        step "Cleaning up..."                  "$BREW" cleanup --prune=all

        # `brew outdated` cannot see a package whose Caskroom record was purged by
        # a failed upgrade (app on disk, brew says "Not installed", never updated
        # again); `brew bundle check` can. Counts as an issue, not a failure.
        BREWFILE="$(dirname "$0")/../homebrew/brewfile"
        echo "Verifying Brewfile packages are still installed..."
        if [[ ! -f "$BREWFILE" ]]; then
            echo "  skipped: no Brewfile at $BREWFILE"
        elif BUNDLE_OUT=$("$BREW" bundle check --file="$BREWFILE" --no-upgrade --verbose 2>&1); then
            echo "  all present."
        else
            while IFS= read -r line; do echo "  $line"; done <<<"$BUNDLE_OUT"
            echo "  → a package went missing, or a cask upgrade failed halfway and"
            echo "    purged brew's record of it. Re-adopt an app that is still on"
            echo "    disk with: brew install --cask --adopt <token>"
            osascript -e "display notification \"A Brewfile package is missing or its brew record is broken. See the log.\" with title \"Homebrew Update\" sound name \"Basso\"" >/dev/null 2>&1 || true
            issues=$((issues + 1))
        fi
        echo ""

        # One report, one notification, however many subsystems contributed.
        if [[ -n "$needs_hand" ]]; then
            N=$(grep -c . <<<"$needs_hand")
            echo "Needs you — these installs are privileged and cannot run unattended:"
            printf '%s' "$needs_hand"
            echo "  → casks:     brew upgrade --cask"
            echo "  → App Store: sudo mas upgrade   (or App Store.app → Updates)"
            osascript -e "display notification \"$N update(s) need you: see ~/.local/brew_update_logs.txt\" with title \"Homebrew Update\" sound name \"Glass\"" >/dev/null 2>&1 || true
            echo ""
        fi
    fi

    if [[ $failed -eq 0 && $issues -eq 0 ]]; then
        echo "Brew update complete!"
    elif [[ $failed -eq 0 ]]; then
        echo "Brew update complete, but $issues package integrity issue(s) found — see above."
    else
        echo "*** homebrewupdate.sh: $failed step(s) FAILED — see the *** lines above."
        echo "*** Re-run by hand to watch it live: ~/git/dotfiles/bin/homebrewupdate.sh"
    fi
    echo ""
    echo "------------------------------------------------------------------------------"

} >> "$TMPFILE" 2>&1

rc=$failed

# Prepend this run's output to the top of the log so newest is always first
mkdir -p "$(dirname "$LOG")"
if [ -s "$TMPFILE" ]; then
    if [ -f "$LOG" ]; then
        cat "$TMPFILE" "$LOG" > "${LOG}.new" && mv "${LOG}.new" "$LOG"
    else
        cp "$TMPFILE" "$LOG"
    fi
fi

# Cap the log at 1 MB. `head`, not `tail`: it is newest-first.
if [ -f "$LOG" ] && [ "$(wc -c < "$LOG")" -gt 1048576 ]; then
    {
        head -c 524288 "$LOG"
        echo ""
        echo "--- older entries dropped: homebrewupdate.sh caps this log at 1 MB ---"
    } > "${LOG}.tmp" && mv "${LOG}.tmp" "$LOG"
fi

# Without this, a broken weekly update's only signal is silence.
if [ "$rc" -ne 0 ]; then
    osascript -e 'display notification "Update failed — see ~/.local/brew_update_logs.txt (newest run first)." with title "Homebrew Update FAILED" sound name "Basso"' >/dev/null 2>&1 || true
fi

exit "$rc"
