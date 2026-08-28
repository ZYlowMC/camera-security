# Camera Security

Watches your webcam, recognizes enrolled family/friends, and logs who was seen and when.
Unrecognized faces trigger a Windows notification.

## Setup

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

The first launch downloads the InsightFace `buffalo_l` model (~300 MB) automatically —
it needs an internet connection once, then works fully offline.

## Using it

- The app opens with monitoring already running and shows the live feed with boxes
  around recognized (green) and unrecognized (red) faces.
- **Add Person** — enter a name, look at the camera, click *Capture Shot* 5 times
  (from slightly different angles), then *Save*.
- **Manage People** — view or delete enrolled people, and optionally make one person
  the **administrator**. While the administrator is in front of the camera, blocked
  apps are never force-closed for anyone and unknown-person alerts/photos are
  silenced — treat it as "an adult is supervising, stand down." Only one person can
  hold the role at a time; making someone else the administrator replaces the
  previous one. (PIN-protected, see below.)
- **Manage Permissions** — pick a person and block specific apps for them (e.g. Marcos
  can't run Minecraft). Click *Block an App...* to choose from currently running
  programs, no need to know the exact .exe name. While that person is recognized in
  front of the camera, anything on their blocklist gets force-closed within a couple
  of seconds, with a notification. It only restricts the person while the camera sees
  them — leaving unblocks them again. (PIN-protected, see below.)
- The first time you open **Manage People** or **Manage Permissions**, you'll be asked
  to set a PIN. After that, both require the PIN — so someone who's blocked can't just
  remove their own restriction. Change it anytime from *Manage Permissions → Change PIN*.
- **View Log** — opens an in-app table showing who used the computer and when, as
  continuous sessions ("Marcos, 09:12:03 → 09:47:51, duration 35m 48s") rather than
  one row per second. A session ends once that person hasn't been seen for
  `SESSION_TIMEOUT_SEC` (default 30s); briefly looking away won't split it into two.
  The dialog also shows who's in front of the camera right now. Each session also
  records which apps were in the foreground while that person was present ("Apps
  Used" column). There are two tabs:
  - **Known People** — sessions for enrolled people. Raw data lives in
    `data/logs/access_log.csv`.
  - **Unknown Visitors** — a separate log just for unrecognized people, with the
    apps used and a **View Photo** button per session. Raw data lives in
    `data/logs/unknown_log.csv`.
- **Unknown visitors** — the moment someone not enrolled is seen, a notification
  fires and a clear, close-up photo of their face is saved to
  `data/unknown_faces/` (upscaled if needed so it's never a tiny pixelated crop).
  That session's row in the Unknown Visitors log links to the photo alongside the
  apps used and how long they were in front of the camera.
- Closing the window minimizes it to the system tray (bottom-right taskbar icons) —
  it keeps running. Double-click the tray icon to reopen it, or right-click for
  Start/Stop/Quit.

## Run automatically at login

From an elevated ("Run as Administrator") terminal:

```powershell
python install_startup.py
```

This registers a Task Scheduler task that launches the app silently (no console
window), running elevated, whenever you log in — elevation is required for
BlockInput (mouse/keyboard lockout) and the forced shutdown to work; a plain
Startup-folder shortcut can't run elevated without a UAC prompt on every login.
To undo it:

```powershell
python install_startup.py --remove
```

## Face unlock (experimental)

Lets the administrator sign in automatically at the Windows lock/logon screen
once their face has been continuously recognized for `FACE_UNLOCK_HOLD_SEC`
(default 5s) - a "Face Recognition" tile appears alongside the normal password
tile and submits for you.

**What it covers:** a fresh boot, or after a full sign-out. `unlock_service.py`
(a background service, separate from the main app) only owns the camera while
nobody is signed into the console, so it never fights the main app for the
device - which also means a plain Win+L re-lock during an already-active
session is **not** covered yet; that still needs your password, since the main
app already holds the camera at that point.

This is real Windows systems-level integration (a native credential provider
DLL loaded into `LogonUI.exe`, the process that renders the lock screen) - see
`credential_provider/README.md` for how it works. Read that file's build
instructions and the recovery section below before installing.

### Setup

```powershell
python enroll_unlock_credential.py     # elevated - stores your Windows password (DPAPI-encrypted)
credential_provider\build.ps1          # compiles the credential provider DLL
install_face_unlock.ps1                # elevated - registers it and starts the service
```

### Testing safely

**Test on a spare local account or a VM first**, not your only working login.
A bug in a credential provider can affect the lock screen for every account on
the machine (a reliability risk, not a data one - see below), and the fix
needs a reboot into Safe Mode to clear. Making a Windows recovery USB ahead of
time is cheap insurance regardless.

Nothing about this can expose or "hack" other accounts' passwords - the
provider only ever stores and submits the one password you enroll yourself,
the same way a password manager's browser extension autofills a saved
password. The risk is purely availability: a crash in the DLL can jam
`LogonUI.exe`, the one process every account's lock screen goes through.

### Recovering from a broken lock screen

Windows does **not** load third-party credential providers in Safe Mode - only
the built-in password tile - so Safe Mode is always a working way back in,
untouched by anything here:

1. Force a hard shutdown (hold the power button) 2-3 times during boot until
   Windows drops into Automatic Repair.
2. `Troubleshoot -> Advanced options -> Startup Settings -> Restart`, then
   press `4` for Safe Mode.
3. Log in normally with your real password.
4. Run `uninstall_face_unlock.ps1` (or manually delete the registry key it
   removes - see that script).
5. Reboot normally.

Safe Mode itself changes nothing on its own; it's just a minimal boot used to
reach a normal password prompt. Nothing is lost by entering and leaving it.

### Uninstalling

```powershell
uninstall_face_unlock.ps1              # elevated
```

## Notes

- Face recognition runs on your GPU via DirectML (works with NVIDIA/AMD/Intel
  GPUs on Windows through the normal graphics driver — no CUDA toolkit install
  needed). If DirectML isn't available for some reason, it silently falls back
  to CPU. To force CPU-only, set `INFERENCE_CTX_ID = -1` in `config.py`.
- The camera feed and face recognition run on separate threads, so a slow
  recognition pass never freezes or stutters the live preview.
- Recognition targets 30 fps (actual rate depends on your GPU/CPU — see
  `DETECT_INTERVAL_SEC` in `config.py`).
- All per-frame image work (drawing detection boxes, color conversion, building
  the displayed image) happens on the background camera thread, not the GUI
  thread — so clicking buttons stays responsive even while the live preview is
  updating continuously.
- Opening/closing the camera (which can take a couple of seconds on Windows)
  never blocks the window either: **Start/Stop Monitoring** and **Add Person**
  show a brief "Stopping..." state instead of freezing while that happens in
  the background.
- Video quality auto-switches: 1280x720 while the window is open and not
  minimized, 320x240 while minimized or closed to the tray. Adjust
  `HQ_FRAME_WIDTH/HEIGHT` and `LQ_FRAME_WIDTH/HEIGHT` in `config.py` if you want
  different resolutions.
- Face data (`data/faces_db.pkl`) and the log file never leave your PC.
- If matches feel too strict/loose, adjust `MATCH_THRESHOLD` in `config.py`
  (higher = stricter).
