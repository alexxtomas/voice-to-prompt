"""Build a development launcher or install a signed per-user copy."""
import argparse
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile

from PySide6.QtWidgets import QApplication

from voice_to_prompt.ui import icon


NAME = "Voice to Prompt"
BUNDLE_ID = "com.alexxtomas.voice-to-prompt"


def installed_identity(destination):
    if not destination.exists() and not destination.is_symlink():
        return None, None
    if destination.is_symlink() or plistlib.loads(
        (destination / "Contents/Info.plist").read_bytes()
    ).get("CFBundleIdentifier") != BUNDLE_ID:
        sys.exit(f"An unrelated app or link already exists at {destination}.")
    details = subprocess.check_output(
        ["/usr/bin/codesign", "-d", "--verbose=2", "-r-", destination],
        text=True, stderr=subprocess.STDOUT,
    )
    if "Signature=adhoc" in details.splitlines():
        return None, None
    team = re.search(r"^TeamIdentifier=([A-Z0-9]{10})$", details, re.M)
    requirement = re.search(r"^designated => (.+)$", details, re.M)
    if not team or not requirement:
        sys.exit("Cannot identify the installed signature. The existing app was left in place.")
    return team[1], requirement[1]


def developer_id(team):
    # Select a currently valid certificate for the team, including after renewal.
    identities = subprocess.check_output(
        ["/usr/bin/security", "find-identity", "-v", "-p", "codesigning"], text=True
    )
    for fingerprint, candidate in re.findall(
        r'\b([A-Fa-f0-9]{40}) "Developer ID Application: .+ \(([A-Z0-9]{10})\)"', identities
    ):
        if candidate == team:
            return fingerprint
    sys.exit(f"No valid Developer ID Application identity for team {team}. "
             "Check the login keychain. The existing app was left in place.")


def build(install):
    if sys.platform != "darwin":
        sys.exit("Run this on an Apple silicon Mac.")
    root = Path(__file__).resolve().parents[1]
    library = Path(sys.base_prefix) / "lib/libpython3.12.dylib"
    if not library.exists():
        sys.exit("Use a uv-managed Python 3.12 installation.")
    target = Path.home() / "Applications" if install else root
    target.mkdir(parents=True, exist_ok=True)
    destination = target / f"{NAME}.app"
    replace_app(destination, root, library, install)
    if install:
        register = Path("/System/Library/Frameworks/CoreServices.framework/Frameworks/"
                        "LaunchServices.framework/Support/lsregister")
        if register.exists():
            subprocess.run([register, "-f", destination], check=False)
        subprocess.run(["mdimport", str(destination)], check=False)
    print(f"Open {destination} to start dictating.")


def replace_app(destination, root, library, install):
    previous_team, requirement = installed_identity(destination)
    team = os.environ.get("VTP_SIGNING_TEAM", previous_team) if install else None
    if previous_team and team != previous_team:
        sys.exit("Refusing to change the installed app's signing team.")
    signing = ["--timestamp", "--sign", developer_id(team)] if team else ["--sign", "-"]
    if install and not team:
        print("Using an ad hoc signature. Updates may require new permissions. "
              "See docs/maintenance.md for Developer ID signing.")
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        bundle = Path(tmp) / destination.name
        assemble(bundle, root, library, install)
        if subprocess.run(["/usr/bin/codesign", "--force", *signing, bundle]).returncode:
            sys.exit("Signing failed. Run the installer from a logged-in Mac session with "
                     "keychain access. The existing app was left in place.")
        if team and installed_identity(bundle)[0] != team:
            sys.exit("The new signature does not match the requested Team ID.")
        # Check the same requirement macOS uses to recognize a previously authorized app.
        verify = ["/usr/bin/codesign", "--verify", "--strict"]
        if requirement:
            verify.append(f"-R={requirement}")
        subprocess.run([*verify, bundle], check=True)
        if destination.exists():
            backup = Path(tmp) / "previous"
            destination.rename(backup)
            try:
                bundle.rename(destination)
            except OSError:
                backup.rename(destination)
                raise
        else:
            bundle.rename(destination)


def assemble(bundle, project, library, install):
    name = NAME
    contents = bundle / "Contents"
    resources = contents / "Resources"
    resources.mkdir(parents=True, exist_ok=True)
    (contents / "MacOS").mkdir(exist_ok=True)
    if install:
        shutil.copytree(project / "voice_to_prompt", resources / "voice_to_prompt",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
    settings = {
        "CFBundleName": name,
        "CFBundleDisplayName": name,
        "CFBundleExecutable": name,
        "CFBundlePackageType": "APPL",
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleIconFile": "Voice.icns",
        "CFBundleVersion": "3",
        "CFBundleShortVersionString": "0.1.0",
        "LSMinimumSystemVersion": "14.0",
        "NSMicrophoneUsageDescription": "Record speech for on-device dictation.",
    }
    (contents / "Info.plist").write_bytes(plistlib.dumps(settings))
    subprocess.run([
        "cc", project / "scripts/launcher.c", "-o", contents / "MacOS" / name,
        *(["-DBUNDLED", "-framework", "CoreFoundation"] if install else [f"-DPROJECT={json.dumps(str(project))}"]),
        f"-DPYTHON={json.dumps(sys.executable)}",
        f"-DPYTHON_LIBRARY={json.dumps(str(library))}",
    ], check=True)
    app = QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "Voice.iconset"
        folder.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale, suffix in [(1, ""), (2, "@2x")]:
                pic = icon("logo", "white", size * scale // 2)
                if not pic.save(str(folder / f"icon_{size}x{size}{suffix}.png")):
                    raise RuntimeError("Could not save icon")
        subprocess.run(["iconutil", "-c", "icns", folder, "-o", resources / "Voice.icns"], check=True)
    app.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true", help="Copy app code into ~/Applications.")
    build(parser.parse_args().install)
