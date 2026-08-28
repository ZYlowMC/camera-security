#include "FaceUnlockProvider.h"
#include "FaceUnlockCredential.h"
#include "FieldIds.h"
#include "PipeClient.h"
#include "Shared.h"

#include <objbase.h>
#include <shlwapi.h>
#include <new>

#pragma comment(lib, "shlwapi.lib")

extern LONG g_cRefDll;

FaceUnlockProvider::FaceUnlockProvider()
    : _cRef(1), _cpus(CPUS_INVALID), _pCredential(nullptr), _pCredProvEvents(nullptr),
      _upAdviseContext(0), _hPollThread(nullptr), _hStopEvent(nullptr), _fRecognized(false)
{
    InterlockedIncrement(&g_cRefDll);
    _hStopEvent = CreateEventW(nullptr, TRUE, FALSE, nullptr);
}

FaceUnlockProvider::~FaceUnlockProvider()
{
    UnAdvise();
    if (_pCredential)
    {
        _pCredential->Release();
    }
    if (_hStopEvent)
    {
        CloseHandle(_hStopEvent);
    }
    InterlockedDecrement(&g_cRefDll);
}

STDMETHODIMP FaceUnlockProvider::QueryInterface(REFIID riid, void** ppv)
{
    if (!ppv)
    {
        return E_POINTER;
    }
    if (riid == IID_IUnknown || riid == IID_ICredentialProvider)
    {
        *ppv = static_cast<ICredentialProvider*>(this);
        AddRef();
        return S_OK;
    }
    *ppv = nullptr;
    return E_NOINTERFACE;
}

STDMETHODIMP_(ULONG) FaceUnlockProvider::AddRef()
{
    return InterlockedIncrement(&_cRef);
}

STDMETHODIMP_(ULONG) FaceUnlockProvider::Release()
{
    LONG cRef = InterlockedDecrement(&_cRef);
    if (cRef == 0)
    {
        delete this;
    }
    return cRef;
}

STDMETHODIMP FaceUnlockProvider::SetUsageScenario(CREDENTIAL_PROVIDER_USAGE_SCENARIO cpus, DWORD)
{
    _cpus = cpus;
    switch (cpus)
    {
    case CPUS_LOGON:
    case CPUS_UNLOCK_WORKSTATION:
        if (!_pCredential)
        {
            _pCredential = new (std::nothrow) FaceUnlockCredential();
            if (!_pCredential)
            {
                return E_OUTOFMEMORY;
            }
        }
        return S_OK;
    default:
        // Not offered for CPUS_CREDUI or CPUS_CHANGE_PASSWORD.
        return E_NOTIMPL;
    }
}

STDMETHODIMP FaceUnlockProvider::SetSerialization(const CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION*)
{
    return E_NOTIMPL;
}

STDMETHODIMP FaceUnlockProvider::Advise(ICredentialProviderEvents* pcpe, UINT_PTR upAdviseContext)
{
    if (_pCredProvEvents)
    {
        _pCredProvEvents->Release();
    }
    _pCredProvEvents = pcpe;
    if (_pCredProvEvents)
    {
        _pCredProvEvents->AddRef();
    }
    _upAdviseContext = upAdviseContext;

    if (!_hPollThread)
    {
        ResetEvent(_hStopEvent);
        _hPollThread = CreateThread(nullptr, 0, PollThreadProc, this, 0, nullptr);
    }
    return S_OK;
}

STDMETHODIMP FaceUnlockProvider::UnAdvise()
{
    if (_hPollThread)
    {
        SetEvent(_hStopEvent);
        WaitForSingleObject(_hPollThread, 2000);
        CloseHandle(_hPollThread);
        _hPollThread = nullptr;
    }
    if (_pCredProvEvents)
    {
        _pCredProvEvents->Release();
        _pCredProvEvents = nullptr;
    }
    return S_OK;
}

STDMETHODIMP FaceUnlockProvider::GetFieldDescriptorCount(DWORD* pdwCount)
{
    *pdwCount = FI_NUM_FIELDS;
    return S_OK;
}

STDMETHODIMP FaceUnlockProvider::GetFieldDescriptorAt(DWORD dwIndex, CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR** ppcpfd)
{
    static const struct
    {
        CREDENTIAL_PROVIDER_FIELD_TYPE cpft;
        PCWSTR label;
    } fields[FI_NUM_FIELDS] = {
        { CPFT_TILE_IMAGE,    L"Tile Image" },
        { CPFT_LARGE_TEXT,    L"Face Recognition" },
        { CPFT_SMALL_TEXT,    L"Status" },
        { CPFT_SUBMIT_BUTTON, L"Submit" },
    };

    if (dwIndex >= FI_NUM_FIELDS || !ppcpfd)
    {
        return E_INVALIDARG;
    }

    CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR* pcpfd =
        static_cast<CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR*>(CoTaskMemAlloc(sizeof(CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR)));
    if (!pcpfd)
    {
        return E_OUTOFMEMORY;
    }

    pcpfd->dwFieldID = dwIndex;
    pcpfd->cpft = fields[dwIndex].cpft;
    pcpfd->guidFieldType = GUID_NULL;
    HRESULT hr = SHStrDupW(fields[dwIndex].label, &pcpfd->pszLabel);
    if (FAILED(hr))
    {
        CoTaskMemFree(pcpfd);
        return hr;
    }
    *ppcpfd = pcpfd;
    return S_OK;
}

STDMETHODIMP FaceUnlockProvider::GetCredentialCount(DWORD* pdwCount, DWORD* pdwDefault, BOOL* pbAutoLogonWithDefault)
{
    *pdwCount = _pCredential ? 1 : 0;
    *pdwDefault = 0;
    *pbAutoLogonWithDefault = _fRecognized ? TRUE : FALSE;
    return S_OK;
}

STDMETHODIMP FaceUnlockProvider::GetCredentialAt(DWORD dwIndex, ICredentialProviderCredential** ppcpc)
{
    if (dwIndex != 0 || !_pCredential || !ppcpc)
    {
        return E_INVALIDARG;
    }
    return _pCredential->QueryInterface(IID_ICredentialProviderCredential, reinterpret_cast<void**>(ppcpc));
}

DWORD WINAPI FaceUnlockProvider::PollThreadProc(LPVOID pv)
{
    static_cast<FaceUnlockProvider*>(pv)->PollLoop();
    return 0;
}

void FaceUnlockProvider::PollLoop()
{
    while (WaitForSingleObject(_hStopEvent, FaceUnlock::PollIntervalMs) == WAIT_TIMEOUT)
    {
        bool recognized = QueryFaceRecognized();
        if (recognized != _fRecognized)
        {
            _fRecognized = recognized;
            if (_pCredential)
            {
                _pCredential->UpdateStatus(recognized);
            }
            if (recognized && _pCredProvEvents)
            {
                _pCredProvEvents->CredentialsChanged(_upAdviseContext);
            }
        }
    }
}
