#pragma once
#include <windows.h>
#include <credentialprovider.h>

class FaceUnlockCredential;

// Owns the single FaceUnlockCredential tile and a background thread that polls
// unlock_service.py's named pipe. When recognition flips from not-recognized to
// recognized, it calls ICredentialProviderEvents::CredentialsChanged, which
// makes LogonUI re-call GetCredentialCount - at that point
// *pbAutoLogonWithDefault is TRUE, so Windows calls GetSerialization on our
// credential with no user interaction at all.
class FaceUnlockProvider : public ICredentialProvider
{
public:
    FaceUnlockProvider();

    // IUnknown
    STDMETHODIMP QueryInterface(REFIID riid, void** ppv);
    STDMETHODIMP_(ULONG) AddRef();
    STDMETHODIMP_(ULONG) Release();

    // ICredentialProvider
    STDMETHODIMP SetUsageScenario(CREDENTIAL_PROVIDER_USAGE_SCENARIO cpus, DWORD dwFlags);
    STDMETHODIMP SetSerialization(const CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs);
    STDMETHODIMP Advise(ICredentialProviderEvents* pcpe, UINT_PTR upAdviseContext);
    STDMETHODIMP UnAdvise();
    STDMETHODIMP GetFieldDescriptorCount(DWORD* pdwCount);
    STDMETHODIMP GetFieldDescriptorAt(DWORD dwIndex, CREDENTIAL_PROVIDER_FIELD_DESCRIPTOR** ppcpfd);
    STDMETHODIMP GetCredentialCount(DWORD* pdwCount, DWORD* pdwDefault, BOOL* pbAutoLogonWithDefault);
    STDMETHODIMP GetCredentialAt(DWORD dwIndex, ICredentialProviderCredential** ppcpc);

private:
    ~FaceUnlockProvider();

    static DWORD WINAPI PollThreadProc(LPVOID pv);
    void PollLoop();

    LONG _cRef;
    CREDENTIAL_PROVIDER_USAGE_SCENARIO _cpus;
    FaceUnlockCredential* _pCredential;
    ICredentialProviderEvents* _pCredProvEvents;
    UINT_PTR _upAdviseContext;
    HANDLE _hPollThread;
    HANDLE _hStopEvent;
    volatile bool _fRecognized;
};
