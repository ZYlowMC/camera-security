#include <windows.h>
#include "PipeClient.h"
#include "Shared.h"

bool QueryFaceRecognized()
{
    if (!WaitNamedPipeW(FaceUnlock::PipeName, FaceUnlock::PipeConnectTimeoutMs))
    {
        // Pipe doesn't exist yet (service starting up) or is busy - treat as
        // "not recognized" rather than blocking the lock screen.
        return false;
    }

    HANDLE hPipe = CreateFileW(
        FaceUnlock::PipeName, GENERIC_READ, 0, nullptr, OPEN_EXISTING, 0, nullptr);
    if (hPipe == INVALID_HANDLE_VALUE)
    {
        return false;
    }

    char status = 0;
    DWORD bytesRead = 0;
    BOOL ok = ReadFile(hPipe, &status, 1, &bytesRead, nullptr);
    CloseHandle(hPipe);

    return ok && bytesRead == 1 && status == '1';
}
