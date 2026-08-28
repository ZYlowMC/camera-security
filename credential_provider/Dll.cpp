#include <windows.h>
#include <shlwapi.h>
#include <wchar.h>
#include <new>

#include "Guid.h"
#include "ClassFactory.h"

#pragma comment(lib, "shlwapi.lib")

HINSTANCE g_hInst = nullptr;
LONG g_cRefDll = 0;

BOOL APIENTRY DllMain(HMODULE hModule, DWORD reason, LPVOID)
{
    if (reason == DLL_PROCESS_ATTACH)
    {
        g_hInst = hModule;
        DisableThreadLibraryCalls(hModule);
    }
    return TRUE;
}

STDAPI DllGetClassObject(REFCLSID rclsid, REFIID riid, void** ppv)
{
    if (rclsid != CLSID_FaceUnlockProvider)
    {
        return CLASS_E_CLASSNOTAVAILABLE;
    }

    ClassFactory* pFactory = new (std::nothrow) ClassFactory();
    if (!pFactory)
    {
        return E_OUTOFMEMORY;
    }
    HRESULT hr = pFactory->QueryInterface(riid, ppv);
    pFactory->Release();
    return hr;
}

STDAPI DllCanUnloadNow()
{
    return (g_cRefDll == 0) ? S_OK : S_FALSE;
}

// Registers only the CLSID\InprocServer32 entry (standard COM self-registration,
// what regsvr32 invokes). The separate "this is a credential provider" registry
// key under Authentication\Credential Providers is written/removed by
// install_face_unlock.ps1 / uninstall_face_unlock.ps1, not here - keeping the
// "enable this provider" step visible and reversible outside the DLL itself.
STDAPI DllRegisterServer()
{
    wchar_t path[MAX_PATH];
    if (!GetModuleFileNameW(g_hInst, path, ARRAYSIZE(path)))
    {
        return HRESULT_FROM_WIN32(GetLastError());
    }

    wchar_t clsidStr[64];
    StringFromGUID2(CLSID_FaceUnlockProvider, clsidStr, ARRAYSIZE(clsidStr));

    wchar_t keyPath[256];
    HKEY hKey;

    swprintf_s(keyPath, L"CLSID\\%s", clsidStr);
    if (RegCreateKeyExW(HKEY_CLASSES_ROOT, keyPath, 0, nullptr, 0, KEY_WRITE, nullptr, &hKey, nullptr) != ERROR_SUCCESS)
    {
        return E_ACCESSDENIED;
    }
    const wchar_t* displayName = L"Camera Security Face Unlock";
    RegSetValueExW(hKey, nullptr, 0, REG_SZ, reinterpret_cast<const BYTE*>(displayName),
                   static_cast<DWORD>((wcslen(displayName) + 1) * sizeof(wchar_t)));
    RegCloseKey(hKey);

    swprintf_s(keyPath, L"CLSID\\%s\\InprocServer32", clsidStr);
    if (RegCreateKeyExW(HKEY_CLASSES_ROOT, keyPath, 0, nullptr, 0, KEY_WRITE, nullptr, &hKey, nullptr) != ERROR_SUCCESS)
    {
        return E_ACCESSDENIED;
    }
    RegSetValueExW(hKey, nullptr, 0, REG_SZ, reinterpret_cast<const BYTE*>(path),
                   static_cast<DWORD>((wcslen(path) + 1) * sizeof(wchar_t)));
    const wchar_t* threadingModel = L"Apartment";
    RegSetValueExW(hKey, L"ThreadingModel", 0, REG_SZ, reinterpret_cast<const BYTE*>(threadingModel),
                   static_cast<DWORD>((wcslen(threadingModel) + 1) * sizeof(wchar_t)));
    RegCloseKey(hKey);

    return S_OK;
}

STDAPI DllUnregisterServer()
{
    wchar_t clsidStr[64];
    StringFromGUID2(CLSID_FaceUnlockProvider, clsidStr, ARRAYSIZE(clsidStr));

    wchar_t keyPath[256];
    swprintf_s(keyPath, L"CLSID\\%s", clsidStr);
    SHDeleteKeyW(HKEY_CLASSES_ROOT, keyPath);

    return S_OK;
}
