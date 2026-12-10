function mailsync --description 'Sync mail now by triggering the mailsync launchd job'
    if __help_requested $argv
        echo "usage: mailsync   (no arguments)"
        return 0
    end

    # Kick the agent rather than running mbsync here: bin/mailsync.sh keeps the
    # log and the failure/recovery notification state, and a second, unlogged
    # code path would bypass both.
    set -l label org.jaredeberle.mailsync
    if not launchctl print gui/(id -u)/$label >/dev/null 2>&1
        echo "mailsync: $label is not loaded (run: dots mailsync)" >&2
        return 1
    end

    launchctl kickstart -k gui/(id -u)/$label
    and echo "mailsync: triggered — log at ~/.local/mail_sync_logs.txt"
end
