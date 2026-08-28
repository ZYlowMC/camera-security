#pragma once
#include <windows.h>
#include <credentialprovider.h>

// Reads the DPAPI-encrypted credential written by enroll_unlock_credential.py,
// decrypts it (CRYPTPROTECT_LOCAL_MACHINE - decryptable by SYSTEM/Administrators
// only), and packs it into *pcpcs ready to hand back from GetSerialization.
// Returns false if nothing is enrolled yet or decryption/packing fails.
bool LoadPackedCredential(CREDENTIAL_PROVIDER_CREDENTIAL_SERIALIZATION* pcpcs);
