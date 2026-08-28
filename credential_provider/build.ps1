<#
Builds FaceUnlockCP.dll directly with cl.exe/link.exe - no CMake/Ninja needed,
just the MSVC C++ Build Tools workload. Run from a normal (non-elevated)
PowerShell; building doesn't need admin rights, only installing does.

    powershell -ExecutionPolicy Bypass -File build.ps1
#>
$ErrorActionPreference = "Stop"

$vsWhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path $vsWhere)) {
    throw "Visual Studio Installer not found. Install VS Build Tools first (see README.md)."
}

$vsPath = & $vsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vsPath) {
    throw "MSVC C++ Build Tools (Microsoft.VisualStudio.Workload.VCTools) not found. Install it first (see README.md)."
}

$vcvars = Join-Path $vsPath "VC\Auxiliary\Build\vcvars64.bat"
if (-not (Test-Path $vcvars)) {
    throw "vcvars64.bat not found under $vsPath"
}

$here = $PSScriptRoot
$outDll = Join-Path $here "FaceUnlockCP.dll"
$sources = @(
    "Dll.cpp", "ClassFactory.cpp", "FaceUnlockProvider.cpp",
    "FaceUnlockCredential.cpp", "PipeClient.cpp", "CredentialStore.cpp"
) | ForEach-Object { Join-Path $here $_ }

$libs = "ole32.lib oleaut32.lib uuid.lib shlwapi.lib advapi32.lib crypt32.lib credui.lib secur32.lib gdi32.lib"
$sourceList = ($sources | ForEach-Object { "`"$_`"" }) -join " "

$batch = @"
call "$vcvars" >nul
cl.exe /nologo /EHsc /W3 /D UNICODE /D _UNICODE /std:c++17 /c $sourceList /Fo"$here\\"
if errorlevel 1 exit /b 1
link.exe /nologo /DLL /DEF:"$here\FaceUnlockCP.def" /OUT:"$outDll" "$here\*.obj" $libs
"@

$batchPath = Join-Path $env:TEMP "build_face_unlock_cp.bat"
Set-Content -Path $batchPath -Value $batch -Encoding ASCII

& cmd.exe /c $batchPath
if ($LASTEXITCODE -ne 0) {
    throw "Build failed (see compiler output above)."
}

Remove-Item (Join-Path $here "*.obj") -ErrorAction SilentlyContinue
Remove-Item $batchPath -ErrorAction SilentlyContinue

Write-Host "`nBuilt: $outDll" -ForegroundColor Green
