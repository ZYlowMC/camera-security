#pragma once
// Constants mirroring config.py's FACE_UNLOCK_* settings (Python source of truth
// there - keep these two in sync if you change the pipe name or credential path).

namespace FaceUnlock
{
    constexpr wchar_t PipeName[] = LR"(\\.\pipe\CameraSecurityFaceUnlock)";
    constexpr wchar_t CredentialPath[] = LR"(C:\ProgramData\CameraSecurity\unlock_credential.bin)";
    constexpr DWORD PipeConnectTimeoutMs = 500;
    constexpr DWORD PollIntervalMs = 750;
}
