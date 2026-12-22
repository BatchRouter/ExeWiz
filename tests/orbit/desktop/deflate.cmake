# The Windows SDK doesn't ship zlib. Link it into the executable so the
# relocated application and the standalone transport test need no extra DLL.
option(ORBIT_BUNDLED_ZLIB "Build the pinned static zlib for HTTP deflate" ${WIN32})
if(ORBIT_BUNDLED_ZLIB)
    set(ZLIB_BUILD_TESTING OFF CACHE BOOL "" FORCE)
    set(ZLIB_BUILD_SHARED OFF CACHE BOOL "" FORCE)
    set(ZLIB_BUILD_STATIC ON CACHE BOOL "" FORCE)
    set(ZLIB_INSTALL OFF CACHE BOOL "" FORCE)
    FetchContent_Declare(zlib
        URL https://zlib.net/zlib-1.4.tar.gz https://zlib.net/fossils/zlib-1.4.tar.gz
        URL_HASH SHA256=02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584
        TLS_VERIFY TRUE)
    FetchContent_MakeAvailable(zlib)
    target_link_libraries(orbit_core PRIVATE ZLIB::ZLIBSTATIC)
    configure_file("${zlib_SOURCE_DIR}/LICENSE" "${CMAKE_BINARY_DIR}/assets/zlib-LICENSE" COPYONLY)
else()
    find_package(ZLIB REQUIRED)
    target_link_libraries(orbit_core PRIVATE ZLIB::ZLIB)
endif()
target_compile_definitions(orbit_core PRIVATE ORBIT_ZLIB)
