<#
Removes face unlock: disables the credential provider, unregisters the DLL,
and stops/removes the background service. Safe to run even if something about
face unlock is broken - the first step (removing the provider registry key)
only needs reg.exe, not Python or a working service, so it's the one thing to
run first if you're troubleshooting a stuck lock screen from Safe Mode.

Run from an elevated ("Run as Administrator") PowerShell:
    powershell -ExecutionPolicy Bypass -File uninstall_face_unlock.ps1
#>
$ErrorActionPreference = "Continue"  # keep going even if one step fails/was already undone

$ClsidGuid = "{93741E16-FC38-44F0-B266-439053116A86}"
$ServiceName = "CameraSecurityUnlock"
$BaseDir = $PSScriptRoot
$DllPath = Join-Path $BaseDir "credential_provider\FaceUnlockCP.dll"

function Assert-Admin {
    $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $isAdmin) {
        throw "Run this from an elevated (Run as Administrator) PowerShell."
    }
}

Assert-Admin

Write-Host "1. Disabling the provider on the lock/logon screen..."
$providerKey = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\Credential Providers\$ClsidGuid"
if (Test-Path $providerKey) {
    Remove-Item -Path $providerKey -Force -Recurse
    Write-Host "   Removed $providerKey"
} else {
    Write-Host "   Already removed."
}

Write-Host "2. Stopping and removing the face recognition service..."
$svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
if ($svc) {
    if ($svc.Status -ne "Stopped") {
        Stop-Service -Name $ServiceName -Force -ErrorAction SilentlyContinue
    }
    sc.exe delete $ServiceName | Out-Null
    Write-Host "   Removed service $ServiceName"
} else {
    Write-Host "   Service not found (already removed)."
}

Write-Host "3. Unregistering the credential provider DLL..."
if (Test-Path $DllPath) {
    $regsvr = Start-Process -FilePath "regsvr32.exe" -ArgumentList "/s", "/u", "`"$DllPath`"" -Wait -PassThru
    Write-Host "   regsvr32 /u exit code: $($regsvr.ExitCode)"
} else {
    Write-Host "   DLL not found at $DllPath - skipping (registry cleanup in step 1 is what matters most)."
}

Write-Host "`nDone. Reboot normally - the stock password tile is unaffected." -ForegroundColor Green
Write-Host "The stored encrypted credential (ProgramData\CameraSecurity) was left in place;"
Write-Host "delete it manually if you don't plan to reinstall face unlock."
