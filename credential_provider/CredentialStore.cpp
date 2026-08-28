#include "CredentialStore.h"
#include "Shared.h"

#include <objbase.h>
#include <wincred.h>
#include <ntsecapi.h>
#include <cstring>
#include <vector>
#include <string>

#pragma comment(lib, "crypt32.lib")
#pragma comment(lib, "credui.lib")
#pragma comment(lib, "secur32.lib")

namespace
{

bool ReadFileBytes(const wchar_t* path, std::vector<BYTE>& out)
{
    HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
    if (h == INVALID_HANDLE_VALUE)
    {
        return false;
    }

    LARGE_INTEGER size;
    if (!GetFileSizeEx(h, &size) || size.QuadPart <= 0 || size.QuadPart > 64 * 1024)
    {
        CloseHandle(h);
        return false;
    }

    out.resize(static_cast<size_t>(size.QuadPart));
    DWORD bytesRead = 0;
    BOOL ok = ReadFile(h, out.data(), static_cast<DWORD>(out.size()), &bytesRead, nullptr);
    CloseHandle(h);
    return ok && bytesRead == out.size();
}

// Reads a length-prefixed field (uint32 LE byte count + UTF-16LE payload), as
// written by enroll_unlock_credential.py's _pack_field, advancing *pOffset past it.
bool ReadPackedField(const std::vector<BYTE>& data, size_t* pOffset, std::wstring* out)
{
    if (*pOffset + sizeof(UINT32) > data.size())
    {
        return false;
    }
    UINT32 byteLen;
    memcpy(&byteLen, data.data() + *pOffset, sizeof(UINT32));
    *pOffset += sizeof(UINT32);

    if (byteLen % sizeof(wchar_t) != 0 || *pOffset + byteLen > data.size())
    {
        return false;
    }
    out->assign(reinterpret_cast<const wchar_t*>(data.data() + *pOffset), byteLen / sizeof(wchar_t));
    *pOffset += byteLen;
    return true;
}

} // namespace

bool LoadPackedCredential(CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs)
{
    std::vector<BYTE> cipherBytes;
    if (!ReadFileBytes(FaceUnlock::CredentialPath, cipherBytes))
    {
        return false;
    }

    DATA_BLOB blobIn = { static_cast<DWORD>(cipherBytes.size()), cipherBytes.data() };
    DATA_BLOB blobOut = {};
    if (!CryptUnprotectData(&blobIn, nullptr, nullptr, nullptr, nullptr,
                             CRYPTPROTECT_LOCAL_MACHINE, &blobOut))
    {
        return false;
    }

    std::vector<BYTE> payload(blobOut.pbData, blobOut.pbData + blobOut.cbData);
    SecureZeroMemory(blobOut.pbData, blobOut.cbData);
    LocalFree(blobOut.pbData);

    std::wstring domain, username, password;
    size_t offset = 0;
    bool parsed = ReadPackedField(payload, &offset, &domain)
               && ReadPackedField(payload, &offset, &username)
               && ReadPackedField(payload, &offset, &password);
    SecureZeroMemory(payload.data(), payload.size());
    if (!parsed)
    {
        return false;
    }

    std::wstring domainUser = domain + L"\\" + username;

    DWORD cbPacked = 0;
    CredPackAuthenticationBufferW(0, const_cast<LPWSTR>(domainUser.c_str()),
                                   const_cast<LPWSTR>(password.c_str()), nullptr, &cbPacked);
    if (cbPacked == 0)
    {
        SecureZeroMemory(&password[0], password.size() * sizeof(wchar_t));
        return false;
    }

    BYTE* packed = static_cast<BYTE*>(CoTaskMemAlloc(cbPacked));
    if (!packed)
    {
        SecureZeroMemory(&password[0], password.size() * sizeof(wchar_t));
        return false;
    }

    BOOL packedOk = CredPackAuthenticationBufferW(0, const_cast<LPWSTR>(domainUser.c_str()),
                                                   const_cast<LPWSTR>(password.c_str()), packed, &cbPacked);
    SecureZeroMemory(&password[0], password.size() * sizeof(wchar_t));
    if (!packedOk)
    {
        CoTaskMemFree(packed);
        return false;
    }

    // "Negotiate" - hardcoded rather than relying on a macro name, since the
    // constant (variously NEGOSSP_NAME_A depending on SDK headers) isn't
    // reliably available outside DDK-flavored headers.
    static char negotiatePackageName[] = "Negotiate";
    LSA_HANDLE lsaHandle = nullptr;
    LSA_STRING negotiateName;
    negotiateName.Buffer = negotiatePackageName;
    negotiateName.Length = static_cast<USHORT>(strlen(negotiatePackageName));
    negotiateName.MaximumLength = negotiateName.Length + 1;

    ULONG authPackage = 0;
    bool lsaOk = LsaConnectUntrusted(&lsaHandle) == 0
              && LsaLookupAuthenticationPackage(lsaHandle, &negotiateName, &authPackage) == 0;
    if (lsaHandle)
    {
        LsaDeregisterLogonProcess(lsaHandle);
    }
    if (!lsaOk)
    {
        CoTaskMemFree(packed);
        return false;
    }

    pcpcs->ulAuthenticationPackage = authPackage;
    pcpcs->cbSerialization = cbPacked;
    pcpcs->rgbSerialization = packed;
    return true;
}
