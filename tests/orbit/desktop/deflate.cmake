# The Windows SDK doesn't ship zlib. Link it into the executable so the
# relocated application and the standalone transport test need no extra DLL.
option(ORBIT_BUNDLED_ZLIB "Build the pinned static zlib for HTTP deflate" ${WIN32})
if(ORBIT_BUNDLED_ZLIB)
    set(ZLIB_BUILD_TESTING OFF CACHE BOOL "" FORCE)
    set(ZLIB_BUILD_SHARED OFF CACHE BOOL "" FORCE)
    set(ZLIB_BUILD_STATIC ON CACHE BOOL "" FORCE)
    set(ZLIB_INSTALL OFF CACHE BOOL "" FORCE)
    FetchContent_Declare(zlib
        URL https://github.com/madler/zlib/releases/download/v1.4/zlib-1.4.tar.xz
            https://zlib.net/fossils/zlib-1.4.tar.xz
        URL_HASH SHA256=4f11c512053d7bab8d9e9b89bde3575add3e4c50a383b42ef6cb837035fc5a7c
        TLS_VERIFY TRUE)
    FetchContent_MakeAvailable(zlib)
    target_link_libraries(orbit_core PRIVATE ZLIB::ZLIBSTATIC)
    configure_file("${zlib_SOURCE_DIR}/LICENSE" "${CMAKE_BINARY_DIR}/assets/zlib-LICENSE" COPYONLY)
else()
    find_package(ZLIB REQUIRED)
    target_link_libraries(orbit_core PRIVATE ZLIB::ZLIB)
endif()
target_compile_definitions(orbit_core PRIVATE ORBIT_ZLIB)
