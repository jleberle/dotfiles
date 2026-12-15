"""Check local public expiry, extend an isolated backup, or test a restored copy.
See docs/gpg.md for manual safeguards and required preparation.
"""
from contextlib import contextmanager
import argparse
import hashlib
import plistlib
import re
import shutil
import sys
import datetime as dt
import os
from pathlib import Path
import subprocess
import tempfile

PRIMARY = "17904CDD2FA1441662D0CCD1E0646B558C79DB58"
SIGN = "736E4EB1083C5117184BB31EF8AF07A555B2115A"
ENCRYPT = "BB03A1B6D4CD1ACEB78AFD8E939C807B2F17E066"
AUTH = "4BD1A80979C3EC04F2272B0D44ACC77D21D836DE"  # Public subkey fingerprint. gitleaks:allow
LEIA = "89B694522B71A50BA516AE07961C67C4533BAA7D"
ACTIVE = (SIGN, ENCRYPT, AUTH)
REVOKED = {"236FF0491C8A490E", "BE77A602C798738D"}


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def inventory(listing, offline):
    keys = {}
    pending = None
    for line in listing.splitlines():
        fields = line.split(":")
        if fields[0] in ("sec", "ssb", "pub", "sub"):
            pending = fields
        elif fields[0] == "fpr" and pending:
            fp = fields[9]
            require(fp not in keys, "Duplicate fingerprint")
            if offline:
                require(pending[14] == "+", f"Missing local secret material for {fp}")
            expiry = dt.date.fromtimestamp(int(pending[6])) if pending[6] else None
            keys[fp] = (expiry, pending[1] == "r", pending[11], pending[6])
            pending = None
    require(PRIMARY in keys and keys[PRIMARY][:2] == (None, False),
            "Expected non-expiring, unrevoked primary")
    for fp, role in zip(ACTIVE, "sea"):
        require(fp in keys and keys[fp][0] and not keys[fp][1] and role in keys[fp][2],
                f"Unexpected or missing {role} subkey {fp}")
    if offline:
        others = keys.keys() - {PRIMARY, *ACTIVE, LEIA}
        require(LEIA in keys and not keys[LEIA][1] and len(others) == 2
                and {fp[-16:] for fp in others if keys[fp][1]} == REVOKED,
                "Expected Leia auth and both revoked recovery keys")
    return keys


def check_home(path, renew):
    home = Path(path).resolve(strict=True)
    drive = home.parent
    allowed = [Path("/Volumes/GPG-BACKUP-01")]
    if not renew:
        allowed.append(Path("/Volumes/GPG-BACKUP-02"))
    require(drive in allowed and drive.is_mount() and home.is_dir()
            and home.name.startswith("renewal." if renew else "verify.")
            and home.stat().st_mode & 0o777 == 0o700
            and home.stat().st_dev == drive.stat().st_dev,
            "Expected a private temporary home on the mounted backup")
    return home


def test_copy(gpg, home):
    with tempfile.TemporaryDirectory(dir=home) as folder:
        msg = Path(folder) / "test.txt"
        msg.write_bytes(b"GPG renewal test\n")
        gpg("--local-user", SIGN + "!", "--detach-sign", msg)
        gpg("--verify", str(msg) + ".sig", msg)
        encrypted = msg.with_suffix(".gpg")
        gpg("--trust-model", "always", "--recipient", ENCRYPT + "!",
            "--output", encrypted, "--encrypt", msg)
        require(gpg("--decrypt", encrypted) == msg.read_bytes(), "Round trip failed")


DRIVES = tuple(Path(f"/Volumes/GPG-BACKUP-0{i}") for i in (1, 2))
FILES = ("key.asc", "public.asc", "revoke.asc")
HISTORY = ("subkeys-ahsoka.gpg", "subkeys-leia.gpg")


def confirm(message):
    require(input(message + " Type yes to continue: ").strip() == "yes", "Stopped.")


def drive_id(root):
    require(root.is_mount() and root.resolve() == root, f"Expected mounted {root}")
    info = plistlib.loads(subprocess.check_output(["diskutil", "info", "-plist", root]))
    require(info.get("MountPoint") == str(root) and info.get("VolumeName") == root.name
            and info.get("Internal") is False and info.get("VolumeUUID"),
            "Expected an external backup volume")
    volumes = plistlib.loads(subprocess.check_output(["diskutil", "apfs", "list", "-plist"]))
    matches = [v for c in volumes["Containers"] for v in c["Volumes"]
               if v.get("DeviceIdentifier") == info["DeviceIdentifier"]]
    require(len(matches) == 1 and matches[0].get("FileVault") is True
            and not matches[0].get("Locked", False), "Cannot verify unlocked APFS encryption")
    require(shutil.disk_usage(root).free >= 32 * 1024**2, "Need 32 MiB free")
    return info["VolumeUUID"]


def mount(root):
    confirm(f"Connect and unlock {root.name}.")
    uuid = drive_id(root)
    confirm(f"Confirm the expected physical drive {root.name}, UUID {uuid}.")
    return uuid


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hashes(folder, names=FILES):
    result = {}
    for name in names:
        path = folder / name
        require(path.is_file() and not path.is_symlink(), f"Expected regular file {path}")
        result[name] = digest(path.read_bytes())
    return result


def trusted_source(root):
    name = input("Source generation (Enter for original files, otherwise renewal-YYYY): ").strip()
    require(not name or re.fullmatch(r"renewal-[0-9]{4}", name), "Invalid generation")
    source = root / name
    require(not source.is_symlink(), "Unexpected link")
    expected = hashes(source, FILES if name else FILES + HISTORY)
    for filename, value in expected.items():
        trusted = input(f"Paste trusted SHA-256 for {filename} from recovery record: ")
        require(trusted.strip().lower() == value, f"Checksum mismatch for {filename}")
    return source, expected


@contextmanager
def scratch(root, prefix):
    path = Path(tempfile.mkdtemp(dir=root, prefix=prefix))
    print("Temporary directory:", path, flush=True)
    identity = path.stat()
    require(identity.st_mode & 0o777 == 0o700, "Cannot enforce private permissions")
    try:
        yield path
    finally:
        require(not path.is_symlink() and os.path.samestat(identity, path.stat()),
                f"Temporary directory changed. Inspect {path}")
        if prefix != "exports.":
            subprocess.run(["gpgconf", "--homedir", path, "--kill", "all"], check=True)
        shutil.rmtree(path)


def command(home):
    def run(*args, data=None):
        return subprocess.check_output(["gpg", "--no-options", "--batch",
                                        "--no-auto-check-trustdb", "--homedir", home, *args],
                                       input=data)
    return run


def load_backup(home, source, expected):
    pin = shutil.which("pinentry-tty")
    require(pin and Path(pin).is_absolute(), "Install pinentry-tty")
    (home / "gpg-agent.conf").write_text(f"pinentry-program {pin}\nno-allow-loopback-pinentry\n")
    data = (source / "key.asc").read_bytes()
    require(digest(data) == expected["key.asc"], "Source changed")
    gpg = command(home)
    gpg("--import", data=data)
    return gpg


def read_keys(gpg, offline):
    listing = gpg("--with-colons", "--list-options", "show-unusable-subkeys",
                  "--list-secret-keys" if offline else "--list-keys", PRIMARY)
    return inventory(listing.decode(), offline)


def inspect_public(data, date):
    require(data.startswith(b"-----BEGIN PGP PUBLIC KEY BLOCK-----")
            and data.count(b"-----BEGIN") == 1, "Expected one armored public key")
    packets = subprocess.check_output(["gpg", "--no-options", "--no-autostart", "--batch",
                                       "--list-only", "--list-packets"], input=data,
                                      env=dict(os.environ, LC_ALL="C"))
    require(b":secret" not in packets and packets.count(b":public key packet:") == 1,
            "Unexpected or private packets")
    listing = subprocess.check_output(["gpg", "--no-options", "--no-autostart", "--batch",
                                       "--with-colons", "--show-keys"], input=data).decode()
    require([line.split(":")[0] for line in listing.splitlines()
             if line.startswith(("pub:", "sec:", "ssb:"))] == ["pub"], "Unexpected key packets")
    keys = inventory(listing, False)
    require(all(keys[fp][0] == date for fp in ACTIVE), "Public dates differ")


def restore(root, folder, expected, date):
    require(hashes(folder) == expected, "Backup checksum failure")
    with scratch(root, "verify.") as home:
        gpg = load_backup(home, folder, expected)
        process(gpg, home, False, date)
        require(gpg("--export", PRIMARY) == gpg("--dearmor", data=(folder / "public.asc").read_bytes()),
                "Restored public certificate differs")


def manifest(expected):
    return "".join(f"{value}  {name}\n" for name, value in expected.items())


def save(root, uuid, stage, generation, expected):
    confirm(f"Create {root / generation} without replacing existing files?")
    require(drive_id(root) == uuid, "Drive changed")
    folder = root / generation
    folder.mkdir(mode=0o700)
    for name in FILES:
        with (folder / name).open("xb") as out:
            out.write((stage / name).read_bytes())
    with (folder / "SHA256SUMS").open("x") as out:
        out.write(manifest(expected))
    require(hashes(folder) == expected and (folder / "SHA256SUMS").read_text() == manifest(expected),
            "Generation failed verification")


def finish(a, b, first, stage, generation, expected, date, public, resume=False):
    print("Keep these checksums for recovery before proceeding:\n" + manifest(expected))
    second = mount(b)
    require(second != first and drive_id(a) == first, "Expected two distinct volumes")
    if resume and (b / generation).exists():
        require(not (b / generation).is_symlink() and hashes(b / generation) == expected,
                "Existing generation on 02 differs. Preserve it for manual inspection.")
    else:
        save(b, second, stage, generation, expected)
    confirm("Eject and physically disconnect 02. Leave 01 mounted.")
    require(not b.exists(), "02 still mounted")
    require(mount(b) == second, "Different volume remounted")
    require(not (b / generation).is_symlink()
            and (b / generation / "SHA256SUMS").read_text() == manifest(expected), "Manifest changed")
    restore(b, b / generation, expected, date)
    folder = Path(tempfile.mkdtemp(prefix="gpg-renewal-", dir=Path.home()))
    (folder / "public.asc").write_bytes(public)
    report = (f"Verified {dt.date.today()} until {date}\nPrimary {PRIMARY}\n"
              f"{generation} on 01 ({first}) and 02 ({second})\n"
              "01 restore and copy hashes passed. 02 remounted restore passed.\n"
              + manifest(expected))
    (folder / "report.txt").write_text(report)
    print(report, "Transfer folder:", folder)
    return folder, date, expected["public.asc"]


def prepare(resume):
    a, b = DRIVES
    confirm("Disconnect networking, YubiKey and both backups. Have trusted hashes ready.")
    require(not a.exists() and not b.exists(), "Disconnect both backups first")
    first = mount(a)
    require(not b.exists(), "Leave 02 disconnected")
    source, trusted = trusted_source(a)
    if resume:
        require(source != a, "Resume requires a dated generation on 01")
        date = dt.date.fromisoformat(input("Expected renewed expiry YYYY-MM-DD: "))
        public = (source / "public.asc").read_bytes()
        inspect_public(public, date)
        require((source / "SHA256SUMS").read_text() == manifest(trusted), "Manifest mismatch")
        restore(a, source, trusted, date)
        return finish(a, b, first, source, source.name, trusted, date, public, True)
    generation = f"renewal-{dt.date.today().year}"
    require(not (a / generation).exists(), "Generation already exists. Inspect before proceeding.")
    with scratch(a, "exports.") as stage:
        with scratch(a, "renewal.") as home:
            gpg = load_backup(home, source, trusted)
            keys = read_keys(gpg, True)
            current = max(keys[fp][0] for fp in ACTIVE)
            default = dt.date(max(current.year, dt.date.today().year) + 2, 5, 20)
            date = dt.date.fromisoformat(input(f"New expiry YYYY-MM-DD [{default}]: ") or str(default))
            confirm(f"Extend signing, encryption and auth from {current} to {date}?")
            process(gpg, home, True, date)
            gpg("--armor", "--output", stage / "key.asc", "--export-secret-keys", PRIMARY)
            gpg("--armor", "--output", stage / "public.asc", "--export", PRIMARY)
            shutil.copyfile(source / "revoke.asc", stage / "revoke.asc")
            expected = hashes(stage)
            require(expected["revoke.asc"] == trusted["revoke.asc"], "Revocation file changed")
            public = (stage / "public.asc").read_bytes()
            inspect_public(public, date)
        restore(a, stage, expected, date)
        print("Record these trusted hashes before saving:\n" + manifest(expected))
        save(a, first, stage, generation, expected)
    return finish(a, b, first, a / generation, generation, expected, date, public)


def offline(resume=False):
    a, b = DRIVES
    result = prepare(resume)
    confirm("Eject and disconnect both backups before reconnecting networking.")
    require(not a.exists() and not b.exists(), "Backup still mounted")
    return result


def deploy(folder, date, checksum):
    require(all(not p.exists() for p in DRIVES), "Disconnect backups before deployment")
    public = (folder / "public.asc").read_bytes()
    require(digest(public) == checksum, "Public checksum mismatch")
    inspect_public(public, date)
    confirm(f"Import public update for {PRIMARY}, expiry {date}, on this Mac?")
    subprocess.run(["gpg", "--import"], input=public, check=True)
    confirm("Insert YubiKey 42150346. Prepare to enter PIN and touch for tests.")
    subprocess.run(["gpg", "--card-status"], check=True)
    confirm("Confirm serial 42150346, forced signature PIN and touch policy.")
    gpg = command(Path.home() / ".gnupg")
    listing = gpg("--with-colons", "--list-secret-keys", PRIMARY).decode()
    markers = {}
    for row in listing.splitlines():
        fields = row.split(":")
        if fields[0] in ("sec", "ssb"):
            marker = fields[14]
        elif fields[0] == "fpr":
            markers[fields[9]] = marker
    require(markers.get(PRIMARY) == "#" and all("42150346" in markers.get(fp, "") for fp in ACTIVE),
            "Expected offline primary and three card stubs on 42150346")
    keys = read_keys(gpg, False)
    require(all(keys[fp][0] == date for fp in ACTIVE), "Local expiry mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        test_copy(gpg, work)
        auth = work / "auth.pub"
        auth.write_bytes(gpg("--export-ssh-key", AUTH + "!"))
        sock = subprocess.check_output(["gpgconf", "--list-dirs", "agent-ssh-socket"], text=True).strip()
        subprocess.run(["ssh-add", "-T", auth], env=dict(os.environ, SSH_AUTH_SOCK=sock), check=True)
        for args in (["init"], ["commit", "-S", "--allow-empty", "-m", "Renewal test"],
                     ["verify-commit", "HEAD"]):
            subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=tmp, check=True,
                           env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    host = subprocess.check_output(["scutil", "--get", "LocalHostName"], text=True).strip()
    with os.fdopen(os.open(folder / "report.txt", os.O_WRONLY | os.O_CREAT | os.O_APPEND
                           | os.O_NOFOLLOW, 0o600), "a") as out:
        out.write(f"{host} {dt.date.today()} {checksum}: card, signing, encryption, SSH and Git passed\n")
    print("Passed. Keep report.txt. Repeat deploy on the other Mac, update public copies including"
          " GitHub, verify a pushed commit and schedule renewal before", date)


def main():
    parser = argparse.ArgumentParser(prog="gpg-renew", description="Run the interactive renewal wizard with no arguments. See docs/gpg.md.")
    modes = parser.add_subparsers(dest="mode")
    modes.add_parser("status", help="check public dates")
    modes.add_parser("resume", help="finish a verified generation from 01")
    deploy_cmd = modes.add_parser("deploy", help="install public.asc and test this Mac")
    deploy_cmd.add_argument("folder", type=Path)
    for mode, help_text in (("extend", "change only the prepared renewal home on 01"),
                            ("verify", "test a freshly restored verify home on either drive")):
        sub = modes.add_parser(mode, help=help_text)
        sub.add_argument("home")
        sub.add_argument("date", type=dt.date.fromisoformat, metavar="YYYY-MM-DD")
    args = parser.parse_args()
    if args.mode in (None, "deploy", "resume"):
        require(sys.stdin.isatty(), "Run interactively in Terminal")
        os.environ["GPG_TTY"] = os.ttyname(0)
        require(not os.getenv("GNUPGHOME"), "Unset GNUPGHOME before starting")
        if args.mode == "deploy":
            date = dt.date.fromisoformat(input("Expected expiry YYYY-MM-DD: "))
            deploy(args.folder, date, input("Trusted public.asc SHA-256: ").strip().lower())
        else:
            deploy(*offline(args.mode == "resume"))
        return
    renew = args.mode == "extend"
    home = check_home(args.home, renew) if args.mode in ("extend", "verify") else None
    cmd = ["gpg", "--no-options", "--batch", "--no-auto-check-trustdb"]
    if home:
        cmd.extend(["--homedir", home])
    else:
        cmd.append("--no-autostart")

    def gpg(*options):
        return subprocess.check_output([*cmd, *options])

    process(gpg, home, renew, getattr(args, "date", None))


def process(gpg, home, renew, date):
    keys = read_keys(gpg, bool(home))
    for fp in ACTIVE:
        print(fp, keys[fp][0], flush=True)
    if not home:
        days = (min(keys[fp][0] for fp in ACTIVE) - dt.date.today()).days
        require(days > 60, f"GPG renewal due ({days} days remaining). See docs/gpg.md")
        return
    if renew:
        require(date > max(dt.date.today(), *(keys[fp][0] for fp in ACTIVE)),
                "Date must extend all three subkeys")
        gpg("--quick-set-expire", PRIMARY, date.isoformat(), *ACTIVE)
        updated = read_keys(gpg, True)
        for fp in keys.keys() - set(ACTIVE):
            require(fp in updated and updated[fp][3] == keys[fp][3],
                    f"Unexpected change to {fp}")
        keys = updated
    require(all(keys[fp][0] == date for fp in ACTIVE), "Unexpected expiry")
    if not renew:
        test_copy(gpg, home)
    print(f"{'extend' if renew else 'verify'} passed for {date}")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, EOFError, KeyboardInterrupt, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Stopped: {exc or type(exc).__name__}. See docs/gpg.md for recovery.")
