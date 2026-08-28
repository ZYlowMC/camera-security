cmake_minimum_required(VERSION 3.20)
project(FaceUnlockCredentialProvider LANGUAGES CXX)

add_library(FaceUnlockCP SHARED
    Dll.cpp
    ClassFactory.cpp
    FaceUnlockProvider.cpp
    FaceUnlockCredential.cpp
    PipeClient.cpp
    CredentialStore.cpp
    FaceUnlockCP.def
)

target_compile_definitions(FaceUnlockCP PRIVATE UNICODE _UNICODE)
target_compile_features(FaceUnlockCP PRIVATE cxx_std_17)

target_link_libraries(FaceUnlockCP PRIVATE
    ole32
    oleaut32
    uuid
    shlwapi
    advapi32
    crypt32
    credui
    secur32
    gdi32
)

set_target_properties(FaceUnlockCP PROPERTIES
    OUTPUT_NAME "FaceUnlockCP"
    SUFFIX ".dll"
)
