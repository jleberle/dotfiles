"""Exercise renewal with disposable keys. No backup drive or card required."""
import datetime as dt
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("renew", Path(__file__).resolve().parents[1] / "bin/gpgrenew.py")
renew = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renew)


def exercise(home, restored):
    def gpg(*args):
        return subprocess.check_output(["gpg", "--homedir", home, "--batch",
                                        "--pinentry-mode", "loopback", "--passphrase", "", *args])

    def fingerprints():
        return [line.split(":")[9] for line in gpg("--with-colons", "--list-keys")
                .decode().splitlines() if line.startswith("fpr:")]

    gpg("--quick-gen-key", "Renewal test <test@example.invalid>", "ed25519", "cert", "0")
    renew.PRIMARY, = fingerprints()
    for role in ("sign", "encr", "auth", "auth", "sign", "encr"):
        gpg("--quick-add-key", renew.PRIMARY, "cv25519" if role == "encr" else "ed25519", role, "1y")
    _, renew.SIGN, renew.ENCRYPT, renew.AUTH, renew.LEIA, old_s, old_e = fingerprints()
    renew.ACTIVE = (renew.SIGN, renew.ENCRYPT, renew.AUTH)
    renew.REVOKED = {old_s[-16:], old_e[-16:]}
    subprocess.run(["gpg", "--homedir", home, "--batch", "--command-fd", "0",
                    "--edit-key", renew.PRIMARY], check=True,
                   input=b"key 5\nkey 6\nrevkey\ny\n0\n\ny\nsave\n")
    target = str(dt.date.today() + dt.timedelta(days=800))
    for mode, directory in (("extend", home), ("verify", restored)):
        if mode == "verify":
            export = gpg("--armor", "--export-secret-keys", renew.PRIMARY)
            subprocess.run(["gpg", "--homedir", restored, "--batch", "--import"],
                           input=export, check=True)
        with patch.object(renew, "check_home", return_value=directory):
            with patch.object(sys, "argv", ["test", mode, str(directory), target]):
                renew.main()


    a, b = (home.parent / name for name in ("01", "02"))
    def mount(root):
        saved = home.parent / ("done" + root.name)
        if saved.exists():
            saved.rename(root)
            return root.name
        root.mkdir(exist_ok=True)
        if root == a:
            for name in renew.FILES + renew.HISTORY:
                (root / name).write_bytes(b"fixture")
            (a / "key.asc").write_bytes(gpg("--armor", "--export-secret-keys", renew.PRIMARY))
        elif (home.parent / "unmounted").exists():
            root.rmdir()
            (home.parent / "unmounted").rename(b)
        return root.name

    def confirm(prompt):
        if prompt.startswith("Eject and physically"):
            b.rename(home.parent / "unmounted")
        if prompt.startswith("Eject and disconnect"):
            for root in (a, b):
                root.rename(home.parent / ("done" + root.name))

    def answer(prompt):
        if prompt.startswith("Paste"):
            return renew.digest((a / prompt.split()[4]).read_bytes())
        return ""

    with patch.object(renew, "DRIVES", (a, b)), patch.object(renew, "mount", mount), \
            patch.object(renew, "drive_id", lambda root: root.name), \
            patch.object(renew, "confirm", confirm), patch("builtins.input", answer), \
            patch.dict(renew.os.environ, HOME=str(home.parent), GNUPGHOME=str(home)):
        transfer, date, checksum = renew.offline()
        assert set(p.name for p in transfer.iterdir()) == {"public.asc", "report.txt"}
        assert renew.digest((transfer / "public.asc").read_bytes()) == checksum
        first, second = [home.parent / ("done" + root.name) for root in (a, b)]
        generation = f"renewal-{dt.date.today().year}"
        expected = renew.hashes(first / generation)
        assert renew.hashes(second / generation) == expected
        assert set(p.name for p in second.iterdir()) == {generation}
        assert len(list(first.iterdir())) == 6
        with patch("builtins.input", side_effect=[generation, *expected.values(), str(date)]):
            _, resumed_date, resumed_hash = renew.offline(True)
            assert (resumed_date, resumed_hash) == (date, checksum)
        try:
            renew.save(first, first.name, first, generation, expected)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Replaced generation")
        (second / generation / "public.asc").write_bytes(b"broken")
        try:
            renew.restore(second, second / generation, expected, date)
        except SystemExit as exc:
            assert "checksum" in str(exc)
        else:
            raise AssertionError("Missed corruption")


with tempfile.TemporaryDirectory(dir="/private/tmp") as folder:
    homes = [Path(folder) / name for name in ("source", "restore")]
    for directory in homes:
        directory.mkdir(mode=0o700)
    try:
        for path in (Path.home() / ".gnupg", *homes):
            try:
                renew.check_home(path, True)
            except SystemExit:
                continue
            raise AssertionError("Unexpectedly accepted non-backup home")
        exercise(*homes)
    finally:
        for directory in homes:
            subprocess.run(["gpgconf", "--homedir", directory, "--kill", "all"], check=True)
