#include "FaceUnlockCredential.h"
#include "FieldIds.h"
#include "CredentialStore.h"
#include "PipeClient.h"
#include "Guid.h"

#include <objbase.h>
#include <shlwapi.h>
#include <new>

#pragma comment(lib, "shlwapi.lib")

extern LONG g_cRefDll;

namespace
{
// Solid-color 128x128 32bpp tile bitmap (matches the app's tray icon blue).
// LogonUI takes ownership of the returned HBITMAP once GetBitmapValue returns it.
HBITMAP CreateTileBitmap()
{
    const int size = 128;
    BITMAPINFO bmi = {};
    bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bmi.bmiHeader.biWidth = size;
    bmi.bmiHeader.biHeight = -size; // top-down
    bmi.bmiHeader.biPlanes = 1;
    bmi.bmiHeader.biBitCount = 32;
    bmi.bmiHeader.biCompression = BI_RGB;

    void* pBits = nullptr;
    HBITMAP hBmp = CreateDIBSection(nullptr, &bmi, DIB_RGB_COLORS, &pBits, nullptr, 0);
    if (hBmp && pBits)
    {
        DWORD* pixels = static_cast<DWORD*>(pBits);
        const DWORD color = 0x00DE8626; // 0x00BBGGRR - matches RGB(46,134,222)
        for (int i = 0; i < size * size; ++i)
        {
            pixels[i] = color;
        }
    }
    return hBmp;
}
} // namespace

FaceUnlockCredential::FaceUnlockCredential()
    : _cRef(1), _pCredProvCredentialEvents(nullptr), _pszStatusText(nullptr), _fRecognized(false)
{
    InterlockedIncrement(&g_cRefDll);
    InitializeCriticalSection(&_cs);
    SHStrDupW(L"Looking for your face...", &_pszStatusText);
}

FaceUnlockCredential::~FaceUnlockCredential()
{
    if (_pszStatusText)
    {
        CoTaskMemFree(_pszStatusText);
    }
    if (_pCredProvCredentialEvents)
    {
        _pCredProvCredentialEvents->Release();
    }
    DeleteCriticalSection(&_cs);
    InterlockedDecrement(&g_cRefDll);
}

STDMETHODIMP FaceUnlockCredential::QueryInterface(REFIID riid, void** ppv)
{
    if (!ppv)
    {
        return E_POINTER;
    }
    if (riid == IID_IUnknown || riid == IID_ICredentialProviderCredential)
    {
        *ppv = static_cast<ICredentialProviderCredential*>(this);
        AddRef();
        return S_OK;
    }
    *ppv = nullptr;
    return E_NOINTERFACE;
}

STDMETHODIMP_(ULONG) FaceUnlockCredential::AddRef()
{
    return InterlockedIncrement(&_cRef);
}

STDMETHODIMP_(ULONG) FaceUnlockCredential::Release()
{
    LONG cRef = InterlockedDecrement(&_cRef);
    if (cRef == 0)
    {
        delete this;
    }
    return cRef;
}

STDMETHODIMP FaceUnlockCredential::Advise(ICredentialProviderCredentialEvents* pcpce)
{
    if (_pCredProvCredentialEvents)
    {
        _pCredProvCredentialEvents->Release();
    }
    _pCredProvCredentialEvents = pcpce;
    if (_pCredProvCredentialEvents)
    {
        _pCredProvCredentialEvents->AddRef();
    }
    return S_OK;
}

STDMETHODIMP FaceUnlockCredential::UnAdvise()
{
    if (_pCredProvCredentialEvents)
    {
        _pCredProvCredentialEvents->Release();
        _pCredProvCredentialEvents = nullptr;
    }
    return S_OK;
}

STDMETHODIMP FaceUnlockCredential::SetSelected(BOOL* pbAutoLogon)
{
    *pbAutoLogon = _fRecognized ? TRUE : FALSE;
    return S_OK;
}

STDMETHODIMP FaceUnlockCredential::SetDeselected()
{
    return S_OK;
}

STDMETHODIMP FaceUnlockCredential::GetFieldState(DWORD dwFieldID,
    CREDENTIAL_PROVIDER_FIELD_STATE* pcpfs,
    CREDENTIAL_PROVIDER_FIELD_INTERACTIVE_STATE* pcpfis)
{
    if (dwFieldID >= FI_NUM_FIELDS)
    {
        return E_INVALIDARG;
    }

    *pcpfs = (dwFieldID == FI_SUBMIT_BUTTON) ? CPFS_DISPLAY_IN_SELECTED_TILE : CPFS_DISPLAY_IN_BOTH;
    *pcpfis = CPFIS_NONE;
    return S_OK;
}

STDMETHODIMP FaceUnlockCredential::GetStringValue(DWORD dwFieldID, PWSTR* ppsz)
{
    if (!ppsz)
    {
        return E_POINTER;
    }
    *ppsz = nullptr;

    switch (dwFieldID)
    {
    case FI_LABEL:
        return SHStrDupW(L"Face Recognition", ppsz);
    case FI_STATUS:
    {
        EnterCriticalSection(&_cs);
        HRESULT hr = SHStrDupW(_pszStatusText ? _pszStatusText : L"", ppsz);
        LeaveCriticalSection(&_cs);
        return hr;
    }
    default:
        return E_NOTIMPL;
    }
}

STDMETHODIMP FaceUnlockCredential::GetBitmapValue(DWORD dwFieldID, HBITMAP* phbmp)
{
    if (dwFieldID != FI_TILE_IMAGE || !phbmp)
    {
        return E_INVALIDARG;
    }
    *phbmp = CreateTileBitmap();
    return *phbmp ? S_OK : E_FAIL;
}

STDMETHODIMP FaceUnlockCredential::GetCheckboxValue(DWORD, BOOL*, PWSTR*)
{
    return E_NOTIMPL;
}

STDMETHODIMP FaceUnlockCredential::GetSubmitButtonValue(DWORD dwFieldID, DWORD* pdwAdjacentTo)
{
    if (dwFieldID != FI_SUBMIT_BUTTON || !pdwAdjacentTo)
    {
        return E_INVALIDARG;
    }
    *pdwAdjacentTo = FI_LABEL;
    return S_OK;
}

STDMETHODIMP FaceUnlockCredential::GetComboBoxValueCount(DWORD, DWORD*, DWORD*)
{
    return E_NOTIMPL;
}

STDMETHODIMP FaceUnlockCredential::GetComboBoxValueAt(DWORD, DWORD, PWSTR*)
{
    return E_NOTIMPL;
}

STDMETHODIMP FaceUnlockCredential::SetStringValue(DWORD, PCWSTR)
{
    return E_NOTIMPL;
}

STDMETHODIMP FaceUnlockCredential::SetCheckboxValue(DWORD, BOOL)
{
    return E_NOTIMPL;
}

STDMETHODIMP FaceUnlockCredential::SetComboBoxSelectedValue(DWORD, DWORD)
{
    return E_NOTIMPL;
}

STDMETHODIMP FaceUnlockCredential::CommandLinkClicked(DWORD)
{
    return E_NOTIMPL;
}

STDMETHODIMP FaceUnlockCredential::GetSerialization(
    CREDENTIAL_PROVIDER_GET_SERIALIZATION_RESPONSE* pcpgsr,
    CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs,
    PWSTR* ppszOptionalStatusText,
    CREDENTIAL_PROVIDER_STATUS_ICON* pcpsiOptionalStatusIcon)
{
    *ppszOptionalStatusText = nullptr;
    *pcpsiOptionalStatusIcon = CPSI_NONE;
    ZeroMemory(pcpcs, sizeof(*pcpcs));

    // Re-verify right before submitting - never trust an earlier snapshot alone.
    if (!QueryFaceRecognized())
    {
        *pcpgsr = CPGSR_NO_CREDENTIAL_NOT_FINISHED;
        return S_OK;
    }

    if (!LoadPackedCredential(pcpcs))
    {
        *pcpgsr = CPGSR_NO_CREDENTIAL_NOT_FINISHED;
        SHStrDupW(L"Face unlock isn't set up - run enroll_unlock_credential.py.", ppszOptionalStatusText);
        *pcpsiOptionalStatusIcon = CPSI_ERROR;
        return S_OK;
    }

    pcpcs->clsidCredentialProvider = CLSID_FaceUnlockProvider;
    *pcpgsr = CPGSR_RETURN_CREDENTIAL_FINISHED;
    return S_OK;
}

STDMETHODIMP FaceUnlockCredential::ReportResult(NTSTATUS ntsStatus, NTSTATUS,
    PWSTR* ppszOptionalStatusText, CREDENTIAL_PROVIDER_STATUS_ICON* pcpsiOptionalStatusIcon)
{
    *ppszOptionalStatusText = nullptr;
    *pcpsiOptionalStatusIcon = CPSI_NONE;
    if (ntsStatus != 0)
    {
        // Submitted credential was rejected (e.g. the stored password is stale
        // after a real password change) - fall back quietly to the password
        // tile rather than showing an error on every attempt.
        UpdateStatus(false);
    }
    return S_OK;
}

void FaceUnlockCredential::UpdateStatus(bool recognized)
{
    PWSTR pszNew = nullptr;
    SHStrDupW(recognized ? L"Recognized - signing in..." : L"Looking for your face...", &pszNew);

    EnterCriticalSection(&_cs);
    _fRecognized = recognized;
    if (_pszStatusText)
    {
        CoTaskMemFree(_pszStatusText);
    }
    _pszStatusText = pszNew;
    LeaveCriticalSection(&_cs);

    if (_pCredProvCredentialEvents && pszNew)
    {
        _pCredProvCredentialEvents->SetFieldString(this, FI_STATUS, pszNew);
    }
}
