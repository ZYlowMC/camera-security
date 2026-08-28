import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
FACES_DB_PATH = os.path.join(DATA_DIR, "faces_db.pkl")
PERMISSIONS_PATH = os.path.join(DATA_DIR, "permissions.pkl")
LOG_DIR = os.path.join(DATA_DIR, "logs")
LOG_PATH = os.path.join(LOG_DIR, "access_log.csv")
UNKNOWN_LOG_PATH = os.path.join(LOG_DIR, "unknown_log.csv")
UNKNOWN_PHOTOS_DIR = os.path.join(DATA_DIR, "unknown_faces")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(UNKNOWN_PHOTOS_DIR, exist_ok=True)

CAMERA_INDEX = 0

# Preview/capture resolution: high quality while the window is open and visible,
# lower quality while minimized/hidden to the tray to save CPU and reduce load.
HQ_FRAME_WIDTH = 1280
HQ_FRAME_HEIGHT = 720
LQ_FRAME_WIDTH = 320
LQ_FRAME_HEIGHT = 240
CAPTURE_FPS_CAP = 30            # caps the preview capture loop so it doesn't spin needlessly

DETECT_INTERVAL_SEC = 1.0 / 30  # target 30 fps recognition; actual rate is capped by your CPU's speed
MATCH_THRESHOLD = 0.45          # cosine similarity above this = same person

# Motion blur degrades face embeddings, which can make a genuine known person score
# below MATCH_THRESHOLD and get misread as "unknown" during quick head movement.
# Sharpness of each detected face crop is measured via Laplacian variance; crops
# scoring below this are skipped entirely for that frame (treated as no reliable
# read, not as evidence of an unknown person) rather than fed to matching. Lower
# this if genuinely blurry unknown visitors are being let through; raise it if
# quick head movement still trips false "unknown" reads.
BLUR_VARIANCE_THRESHOLD = 15
SESSION_TIMEOUT_SEC = 30        # if a person isn't seen for this long, their session is closed and logged

# If the camera sees no face at all (known, unknown, or too blurry to match) for this
# many seconds straight, mouse and keyboard input is blocked system-wide — so someone
# can't bypass detection by covering/blocking the camera and using the PC unmonitored.
# Anyone appearing in frame immediately restores input.
NO_ONE_LOCKOUT_SEC = 10

# An unrecognized face must appear in this many CONSECUTIVE recognition frames before
# it's treated as a genuine unknown visitor. Any matched/no-detection frame in between
# resets the count. Filters out momentary misreads — e.g. a motion-blurred frame from
# fast head movement failing to match — from instantly logging/alerting as unknown.
UNKNOWN_CONFIRM_FRAMES = 10

# If a confirmed unknown visitor is alone in front of the camera (no known person also
# present in the same frame) for this many seconds straight, the PC force-shuts-down.
# Any known person appearing alongside the unknown one resets this countdown to zero.
UNKNOWN_SHUTDOWN_SEC = 30

ENFORCEMENT_INTERVAL_SEC = 2.0  # how often to check for/close blocked apps for whoever is present

# main.py and watchdog.py each keep the other alive: main.py periodically checks that a
# watchdog.py process is running (relaunching it if not), and watchdog.py periodically
# checks that main.py is running (relaunching it if not). Killing one via Task Manager
# just gets it relaunched by the other within this many seconds.
WATCHDOG_CHECK_INTERVAL_SEC = 5

ENROLL_SHOTS_REQUIRED = 5       # number of webcam captures needed to enroll a new person
INSIGHTFACE_MODEL = "buffalo_l"

# Recognition runs on the GPU via DirectML (works with NVIDIA/AMD/Intel GPUs on
# Windows through the existing graphics driver, no separate CUDA toolkit needed).
# If DirectML isn't available for some reason, onnxruntime silently falls back
# to CPUExecutionProvider on its own.
INFERENCE_PROVIDERS = ["DmlExecutionProvider", "CPUExecutionProvider"]
INFERENCE_CTX_ID = 0            # >=0 lets InsightFace use the GPU provider above; -1 would force CPU-only

# --- Face unlock (auto sign-in at the Windows lock/logon screen) ---
# unlock_service.py (a SYSTEM service) owns the camera only while nobody is logged
# into the console (i.e. at boot, before the first sign-in, or after a full sign-out)
# so it never fights main.py for the camera during a normal logged-in session — it
# stays dormant if the console session is already active, even if that session is
# locked (Win+L). See unlock_service.py's module docstring for the full rationale.
FACE_UNLOCK_PIPE_NAME = r"\\.\pipe\CameraSecurityFaceUnlock"
# SDDL restricting the pipe to SYSTEM and local Administrators only — the credential
# provider (which queries this pipe) runs as SYSTEM inside LogonUI.exe, and nothing
# less privileged should be able to spoof "admin recognized" to unlock the PC.
FACE_UNLOCK_PIPE_SDDL = "D:(A;;GA;;;SY)(A;;GA;;;BA)"
FACE_UNLOCK_HOLD_SEC = 5.0          # admin must be continuously matched this long before auto-unlock fires
FACE_UNLOCK_POLL_SEC = 0.2          # how often unlock_service.py checks console session state / pulls a frame
FACE_UNLOCK_STATE_STALE_SEC = 3.0   # if the recognition loop hasn't updated state this recently, report
                                     # "not recognized" over the pipe rather than trusting a frozen last value
FACE_UNLOCK_CRED_DIR = r"C:\ProgramData\CameraSecurity"
FACE_UNLOCK_CRED_PATH = os.path.join(FACE_UNLOCK_CRED_DIR, "unlock_credential.bin")

# --- Door indicator (ESP32 green/red LED + buzzer over USB serial) ---
# The ESP32 grants (green) whenever any enrolled person is recognized, and denies
# (red + buzzer) whenever a confirmed unknown visitor is seen alone. See
# esp32_door_indicator/door_indicator.ino for the firmware side of this protocol.
DOOR_INDICATOR_PORT = "COM4"
DOOR_INDICATOR_BAUD = 115200
