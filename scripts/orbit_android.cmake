# Keep assertions and line information without embedding the random checkout name.
if(NOT CMAKE_CXX_COMPILER_ID MATCHES "Clang")
    message(FATAL_ERROR "The Android comparison requires NDK Clang")
endif()
get_filename_component(orbit_source_root "${CMAKE_CURRENT_SOURCE_DIR}/../../../../.." ABSOLUTE)
add_compile_options("-ffile-prefix-map=${orbit_source_root}=." "-fdebug-compilation-dir=.")
