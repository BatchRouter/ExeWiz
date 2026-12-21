cmake_minimum_required(VERSION 3.22.1)
project(orbit LANGUAGES CXX)
set(CORE "${CMAKE_CURRENT_SOURCE_DIR}/../../../../../core")
add_library(orbit SHARED app.cpp graphics.cpp
    "${CORE}/model.cpp" "${CORE}/logic.cpp" "${CORE}/network.cpp" "${CORE}/transport.cpp"
    "${CORE}/suite.cpp" "${CORE}/storage.cpp" "${CORE}/process.cpp")
target_include_directories(orbit PRIVATE "${CORE}")
target_compile_features(orbit PRIVATE cxx_std_17)
target_compile_options(orbit PRIVATE -Wall -Wextra -ffp-contract=off)
target_link_options(orbit PRIVATE "-Wl,-z,max-page-size=16384")
target_compile_definitions(orbit PRIVATE ORBIT_ZLIB)
target_link_libraries(orbit PRIVATE android log GLESv3 z)
