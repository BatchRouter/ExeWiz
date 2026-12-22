# Optional CMake project include for clean MSVC builds, before any targets exist.
# Only the comparison driver opts in. No dependency on an EWZ or a runner.
if(CMAKE_CXX_COMPILER_ID STREQUAL "MSVC")
    get_filename_component(orbit_root "${CMAKE_CURRENT_SOURCE_DIR}" DIRECTORY)
    file(TO_NATIVE_PATH "${orbit_root}" orbit_native_root)
    # Both the application and its fetched sources live beneath this directory.
    # Avoid absolute checkout paths in macros and unnamed namespace identities.
    add_compile_options("/d1trimfile:${orbit_native_root}" /Brepro)
    add_link_options(/Brepro /INCREMENTAL:NO /MAP)
    file(WRITE "${CMAKE_BINARY_DIR}/orbit-toolchain.txt"
        "${CMAKE_GENERATOR}\n${CMAKE_CXX_COMPILER_ID} ${CMAKE_CXX_COMPILER_VERSION}\n"
        "Windows SDK ${CMAKE_VS_WINDOWS_TARGET_PLATFORM_VERSION}\n"
        "compile /d1trimfile:<project> /Brepro\nlink /Brepro /INCREMENTAL:NO /MAP\n")
endif()
