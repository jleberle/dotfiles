function gpg-renew --description 'Check YubiKey expiry or renew in an isolated offline keyring'
    if __help_requested $argv
        python3 ~/git/dotfiles/bin/gpgrenew.py --help
        return $status
    end
    __require gpg-renew python3 gpg; or return 1
    python3 ~/git/dotfiles/bin/gpgrenew.py $argv
end
