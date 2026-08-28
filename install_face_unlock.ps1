<#
Installs face unlock: registers the credential provider DLL, enables it as a
lock/logon screen tile, and installs+starts the background recognition service.

Run from an elevated ("Run as Administrator") PowerShell, after:
  1. python enroll_unlock_credential.py   (stores your Windows password, DPAPI-encrypted)
  2. credential_provider\build.ps1        (compiles FaceUnlockCP.dll)

    powershell -ExecutionPolicy Bypass -File install_face_unlock.ps1

To undo everything, see uninstall_face_unlock.ps1 - keep it handy (and read
README.md's Safe Mode recovery steps) before installing, in case anything
about the credential provider misbehaves once it's live on the lock screen.
#>
$ErrorActionPreference = "Stop"

$ClsidGuid = "{93741E16-FC38-44F0-B266-439053116A86}"
$ProviderName = "Camera Security Face Unlock"
$ServiceName = "CameraSecurityUnlock"
$BaseDir = $PSScriptRoot
$DllPath = Join-Path $BaseDir "credential_provider\FaceUnlockCP.dll"
$PythonExe = Join-Path $BaseDir "venv\Scripts\python.exe"
$ServiceScript = Join-Path $BaseDir "unlock_service.py"

function Assert-Admin {
    $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $isAdmin) {
        throw "Run this from an elevated (Run as Administrator) PowerShell."
    }
}

Assert-Admin

if (-not (Test-Path $DllPath)) {
    throw "Not found: $DllPath`nBuild it first: credential_provider\build.ps1"
}
if (-not (Test-Path (Join-Path $env:ProgramData "CameraSecurity\unlock_credential.bin"))) {
    throw "No credential enrolled yet. Run first: python enroll_unlock_credential.py"
}
if (-not (Test-Path $PythonExe)) {
    throw "Not found: $PythonExe`nSet up the venv first (see README.md Setup)."
}

Write-Host "Registering credential provider DLL..."
$regsvr = Start-Process -FilePath "regsvr32.exe" -ArgumentList "/s", "`"$DllPath`"" -Wait -PassThru
if ($regsvr.ExitCode -ne 0) {
    throw "regsvr32 failed with exit code $($regsvr.ExitCode)"
}

Write-Host "Enabling the provider on the lock/logon screen..."
$providerKey = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\Credential Providers\$ClsidGuid"
New-Item -Path $providerKey -Force | Out-Null
Set-Item -Path $providerKey -Value $ProviderName

Write-Host "Installing the face recognition service..."
& $PythonExe $ServiceScript --startup auto install
if ($LASTEXITCODE -ne 0) {
    throw "Service install failed."
}

# Auto-restart the service if it ever crashes, so a transient camera/model error
# doesn't permanently disable face unlock until next reboot.
sc.exe failure $ServiceName reset= 86400 actions= restart/5000/restart/5000/restart/5000 | Out-Null

Write-Host "Starting the service..."
& $PythonExe $ServiceScript start
if ($LASTEXITCODE -ne 0) {
    throw "Service start failed. Check Event Viewer > Windows Logs > Application for details."
}

Write-Host "`nDone. Face unlock is now active." -ForegroundColor Green
Write-Host "First boot after this may take a few extra seconds while the recognition"
Write-Host "model loads under the service's own profile (one-time, needs internet)."
Write-Host "`nIf anything goes wrong at the lock screen, see README.md's Safe Mode"
Write-Host "recovery steps, or run uninstall_face_unlock.ps1 from an admin session."
