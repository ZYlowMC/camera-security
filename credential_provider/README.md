# Face Unlock Credential Provider

A native Windows credential provider (COM DLL) that adds a "Face Recognition"
tile to the lock/logon screen. When `unlock_service.py` (see `../README.md`)
reports the administrator's face has been continuously recognized for
`config.FACE_UNLOCK_HOLD_SEC` seconds, this tile signs them in automatically -
no click needed.

This has to be native C++: credential providers are in-process COM DLLs loaded
directly by `LogonUI.exe`, and there's no supported way to write one in Python.

## How it fits together

```
unlock_service.py (SYSTEM service)          FaceUnlockCP.dll (loaded in LogonUI.exe)
  owns the camera while nobody's       --->    polls \\.\pipe\CameraSecurityFaceUnlock
  logged in, runs recognition,                 every ~750ms for a '1'/'0' byte
  serves a named pipe

enroll_unlock_credential.py                 CredentialStore.cpp
  DPAPI-encrypts your Windows          --->    DPAPI-decrypts it, packs it via
  password once, at setup                      CredPackAuthenticationBufferW,
                                                and hands it to Windows to sign you in
```

The DLL never talks to the Python service about credentials - it only asks
"recognized or not", and decrypts the stored password itself.

## Building

Needs the MSVC C++ Build Tools workload (not just the Windows SDK). From an
elevated PowerShell, one-time setup:

```powershell
winget install --id Microsoft.VisualStudio.2022.BuildTools --override "--wait --quiet --add Microsoft.VisualStudio.Workload.VCTools --add Microsoft.VisualStudio.Component.Windows11SDK.22621"
```

If Build Tools is already installed without the C++ workload:

```powershell
& "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\setup.exe" modify --installPath "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools" --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended --quiet --norestart --wait
```

Then build (regular, non-elevated PowerShell is fine):

```powershell
.\build.ps1
```

This produces `FaceUnlockCP.dll` in this folder. `CMakeLists.txt` is provided
as an alternative if you'd rather open the project in an IDE, but `build.ps1`
(plain cl.exe/link.exe) is the path actually tested here and needs nothing
beyond the C++ workload.

## Installing

From the project root, in order:

```powershell
python enroll_unlock_credential.py     # elevated - stores your password (DPAPI-encrypted)
credential_provider\build.ps1          # not elevated - compiles the DLL
install_face_unlock.ps1                # elevated - registers everything, starts the service
```

**Test on a spare local account or VM before your primary login** - see the
main README's "Testing safely" and "Recovering from a broken lock screen"
sections first.

## Uninstalling

```powershell
uninstall_face_unlock.ps1              # elevated
```

This works even if the DLL or service is broken - it removes the registry key
that enables the provider first, which alone stops it from appearing on the
lock screen.

## Source layout

- `Dll.cpp` - DllMain/DllGetClassObject/DllRegisterServer (standard COM entry points)
- `ClassFactory.cpp` - IClassFactory, hands out FaceUnlockProvider instances
- `FaceUnlockProvider.cpp` - ICredentialProvider; owns the polling thread and
  drives the auto-logon (`pbAutoLogonWithDefault`) once recognized
- `FaceUnlockCredential.cpp` - ICredentialProviderCredential; the visible tile
- `PipeClient.cpp` - reads the recognized/not-recognized byte from the service
- `CredentialStore.cpp` - DPAPI-decrypts and packs the stored credential
- `Guid.h` / `FieldIds.h` / `Shared.h` - shared constants
