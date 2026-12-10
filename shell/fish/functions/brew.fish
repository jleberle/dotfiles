function brew --description 'Run Homebrew with umask 022 so the Cellar stays world-readable'
    # Thin pass-through (no __help_requested, like gitup): `brew --help` should
    # reach brew. Exists because env.fish sets umask 077 and brew creates Cellar
    # dirs with the caller's umask — hand installs landed drwx------ and broke
    # other accounts. `make apps` and homebrewupdate.sh set 022 themselves.
    #
    # `command -q`, not `__require brew brew`: this function IS named brew, so
    # `type -q` could never fail.
    command -q brew; or begin
        echo "brew: not installed (see README bootstrap, or /opt/homebrew/bin/brew)" >&2
        return 127
    end

    # umask set in a child sh that execs brew, so a Ctrl-C can't leave this
    # shell's umask weakened; argv passthrough keeps spaces; exec keeps the tty.
    command sh -c 'umask 022; exec "$@"' sh (command -v brew) $argv
end
