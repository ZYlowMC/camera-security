"""
enroll_unlock_credential.py - one-time setup step for face unlock.

Stores the Windows account password that the credential provider (see
credential_provider/) submits on your behalf once your face has been
recognized for config.FACE_UNLOCK_HOLD_SEC seconds at the lock/logon screen.

The password is encrypted with DPAPI using CRYPTPROTECT_LOCAL_MACHINE, which
derives its key from a machine secret that only SYSTEM and local Administrators
can read (stored under Windows' own protected key store) - not from your user
profile, since the credential provider that decrypts it runs as SYSTEM inside
LogonUI.exe *before* anyone is logged in. The encrypted file itself is also
locked down with icacls to SYSTEM + Administrators only, as defense in depth.

This does not touch your actual Windows account password - it only stores an
encrypted copy for the provider to submit, exactly as you'd hand a password
manager's browser extension your password to autofill it.

Run from an elevated ("Run as Administrator") terminal:
    python enroll_unlock_credential.py

To remove the stored credential (also done by uninstall_face_unlock.ps1):
    python enroll_unlock_credential.py --remove
"""
import ctypes
import getpass
import os
import struct
import subprocess
import sys

import win32crypt
import win32cryptcon

import config

SYSTEM_SID = "*S-1-5-18"
ADMINISTRATORS_SID = "*S-1-5-32-544"


def _require_admin():
    if not ctypes.windll.shell32.IsUserAnAdmin():
        print("This must be run from an elevated (\"Run as Administrator\") terminal.")
        sys.exit(1)


def _lock_down(path):
    """Restricts `path` (file or directory) to SYSTEM and local Administrators only,
    replacing any inherited permissions - so a regular user account can never read
    the encrypted credential file directly off disk."""
    subprocess.run(
        ["icacls", path, "/inheritance:r",
         "/grant:r", f"{SYSTEM_SID}:(OI)(CI)F", f"{ADMINISTRATORS_SID}:(OI)(CI)F"],
        check=True, capture_output=True,
    )


def _pack_field(s):
    """Length-prefixed (uint32 LE byte count + UTF-16LE text) encoding, read back
    by credential_provider/CredentialStore.cpp's ReadPackedField. Used instead of
    JSON so the C++ side doesn't need a JSON parser for a 3-field fixed format."""
    data = s.encode("utf-16-le")
    return struct.pack("<I", len(data)) + data


def store(domain, username, password):
    os.makedirs(config.FACE_UNLOCK_CRED_DIR, exist_ok=True)
    _lock_down(config.FACE_UNLOCK_CRED_DIR)

    payload = _pack_field(domain) + _pack_field(username) + _pack_field(password)
    blob = win32crypt.CryptProtectData(
        payload, "Camera Security face-unlock credential", None, None, None,
        win32cryptcon.CRYPTPROTECT_LOCAL_MACHINE,
    )
    with open(config.FACE_UNLOCK_CRED_PATH, "wb") as f:
        f.write(blob)
    _lock_down(config.FACE_UNLOCK_CRED_PATH)


def remove():
    if os.path.exists(config.FACE_UNLOCK_CRED_PATH):
        os.remove(config.FACE_UNLOCK_CRED_PATH)
        print(f"Removed: {config.FACE_UNLOCK_CRED_PATH}")
    else:
        print("Not found (already removed).")


def main():
    _require_admin()

    if "--remove" in sys.argv:
        remove()
        return

    print("This stores the Windows account password face unlock will type in for you.")
    print("It should be the account of whoever is set as the Camera Security administrator.\n")
    default_user = os.environ.get("USERNAME", "")
    username = input(f"Windows username [{default_user}]: ").strip() or default_user
    password = getpass.getpass("Windows password: ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        print("Passwords didn't match - nothing was saved.")
        sys.exit(1)

    store(".", username, password)
    print(f"\nSaved (encrypted) to {config.FACE_UNLOCK_CRED_PATH}.")
    print("Next: build/install the credential provider (see credential_provider/README.md).")


if __name__ == "__main__":
    main()
