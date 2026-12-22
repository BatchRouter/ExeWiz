include(FetchContent)
# Use the release archive, which includes the generated source and submodules.
function(orbit_add_tls target)
    set(ENABLE_TESTING OFF CACHE BOOL "" FORCE)
    set(ENABLE_PROGRAMS OFF CACHE BOOL "" FORCE)
    set(MBEDTLS_FATAL_WARNINGS OFF CACHE BOOL "" FORCE)
    set(CMAKE_POSITION_INDEPENDENT_CODE ON)
    set(CMAKE_C_VISIBILITY_PRESET hidden)
    FetchContent_Declare(orbit_mbedtls
        URL https://github.com/Mbed-TLS/mbedtls/releases/download/mbedtls-3.6.8/mbedtls-3.6.8.tar.bz2
        URL_HASH SHA256=bc54b818e87f49c0b3281dd85d24adaede0e63b4e822e3fbd49c005a38b9595b
        TLS_VERIFY TRUE)
    FetchContent_MakeAvailable(orbit_mbedtls)
    if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang" AND NOT MSVC)
        foreach(lib mbedcrypto mbedx509 mbedtls)
            target_compile_options(${lib} PRIVATE "-ffile-prefix-map=${orbit_mbedtls_SOURCE_DIR}=mbedtls")
        endforeach()
    endif()
    target_sources(${target} PRIVATE "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/tls.cpp")
    target_link_libraries(${target} PRIVATE mbedtls)
    target_compile_definitions(${target} PUBLIC ORBIT_TLS)
endfunction()
