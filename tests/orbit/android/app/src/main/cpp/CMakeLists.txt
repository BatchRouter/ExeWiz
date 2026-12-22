cmake_minimum_required(VERSION 3.22.1)
project(orbit LANGUAGES C CXX)
set(CORE "${CMAKE_CURRENT_SOURCE_DIR}/../../../../../core")
include("${CORE}/sqlite.cmake")
add_subdirectory("${CORE}/abi" abi)
add_library(orbit SHARED app.cpp graphics.cpp
    "${CORE}/model.cpp" "${CORE}/logic.cpp" "${CORE}/network.cpp" "${CORE}/transport.cpp"
    "${CORE}/database.cpp" "${CORE}/suite.cpp" "${CORE}/storage.cpp" "${CORE}/process.cpp" "${CORE}/mailbox.cpp")
target_include_directories(orbit PRIVATE "${CORE}")
target_compile_features(orbit PRIVATE cxx_std_17)
target_compile_options(orbit PRIVATE -Wall -Wextra -ffp-contract=off)
target_link_options(orbit PRIVATE "-Wl,-z,max-page-size=16384")
target_compile_definitions(orbit PRIVATE ORBIT_ZLIB)
target_link_libraries(orbit PRIVATE android log GLESv3 z orbit_database orbit_probe)
include("${CORE}/tls.cmake")
orbit_add_tls(orbit)
target_compile_definitions(orbit PRIVATE "$<$<CONFIG:Debug>:ORBIT_EMULATOR_HTTPS>")
target_sources(orbit PRIVATE "$<$<CONFIG:Debug>:${CMAKE_CURRENT_SOURCE_DIR}/../../debug/cpp/https.cpp>")

# Preserve straight RGBA including hidden RGB at alpha zero for the PNG test.
include(FetchContent)
FetchContent_Declare(lodepng
    URL https://codeload.github.com/lvandeve/lodepng/tar.gz/95678a980e3f3d5633fa4a58a8d3e7b3854d64ee
    URL_HASH SHA256=3a02f2598876d9e668f3db08dd053eb7f98a1811d72fb9aac39537079d423d33
    TLS_VERIFY TRUE)
FetchContent_MakeAvailable(lodepng)
target_sources(orbit PRIVATE png.cpp drawing.cpp "${lodepng_SOURCE_DIR}/lodepng.cpp")
target_include_directories(orbit PRIVATE "${lodepng_SOURCE_DIR}")
target_compile_definitions(orbit PRIVATE LODEPNG_NO_COMPILE_DISK)

# Use the same decoder revisions that ship with the desktop raylib build.
set(image_headers "${CMAKE_CURRENT_BINARY_DIR}/image-headers")
file(MAKE_DIRECTORY "${image_headers}")
function(orbit_image_header name hash)
    file(DOWNLOAD
        "https://raw.githubusercontent.com/raysan5/raylib/refs/tags/6.2/src/external/${name}"
        "${image_headers}/${name}" EXPECTED_HASH "SHA256=${hash}" TLS_VERIFY ON TIMEOUT 90)
endfunction()
orbit_image_header(stb_image.h 594c2fe35d49488b4382dbfaec8f98366defca819d916ac95becf3e75f4200b3)
orbit_image_header(qoi.h 7de6fca1a285b1c20d38f2723dec8b774eb9f144edb9710800a95feeea09375a)
target_sources(orbit PRIVATE images.cpp "${CORE}/image_info.cpp" "${CORE}/image_cases.cpp")
target_include_directories(orbit SYSTEM PRIVATE "${image_headers}")
