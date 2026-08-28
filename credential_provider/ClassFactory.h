#pragma once
#include <unknwn.h>

class ClassFactory : public IClassFactory
{
public:
    ClassFactory();

    STDMETHODIMP QueryInterface(REFIID riid, void** ppv);
    STDMETHODIMP_(ULONG) AddRef();
    STDMETHODIMP_(ULONG) Release();

    STDMETHODIMP CreateInstance(IUnknown* pUnkOuter, REFIID riid, void** ppv);
    STDMETHODIMP LockServer(BOOL fLock);

private:
    ~ClassFactory();

    LONG _cRef;
};
