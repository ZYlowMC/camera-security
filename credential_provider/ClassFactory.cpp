#include "ClassFactory.h"
#include "FaceUnlockProvider.h"

#include <new>

extern LONG g_cRefDll;

ClassFactory::ClassFactory() : _cRef(1)
{
    InterlockedIncrement(&g_cRefDll);
}

ClassFactory::~ClassFactory()
{
    InterlockedDecrement(&g_cRefDll);
}

STDMETHODIMP ClassFactory::QueryInterface(REFIID riid, void** ppv)
{
    if (!ppv)
    {
        return E_POINTER;
    }
    if (riid == IID_IUnknown || riid == IID_IClassFactory)
    {
        *ppv = static_cast<IClassFactory*>(this);
        AddRef();
        return S_OK;
    }
    *ppv = nullptr;
    return E_NOINTERFACE;
}

STDMETHODIMP_(ULONG) ClassFactory::AddRef()
{
    return InterlockedIncrement(&_cRef);
}

STDMETHODIMP_(ULONG) ClassFactory::Release()
{
    LONG cRef = InterlockedDecrement(&_cRef);
    if (cRef == 0)
    {
        delete this;
    }
    return cRef;
}

STDMETHODIMP ClassFactory::CreateInstance(IUnknown* pUnkOuter, REFIID riid, void** ppv)
{
    if (!ppv)
    {
        return E_POINTER;
    }
    *ppv = nullptr;
    if (pUnkOuter)
    {
        return CLASS_E_NOAGGREGATION;
    }

    FaceUnlockProvider* pProvider = new (std::nothrow) FaceUnlockProvider();
    if (!pProvider)
    {
        return E_OUTOFMEMORY;
    }
    HRESULT hr = pProvider->QueryInterface(riid, ppv);
    pProvider->Release();
    return hr;
}

STDMETHODIMP ClassFactory::LockServer(BOOL fLock)
{
    if (fLock)
    {
        InterlockedIncrement(&g_cRefDll);
    }
    else
    {
        InterlockedDecrement(&g_cRefDll);
    }
    return S_OK;
}
