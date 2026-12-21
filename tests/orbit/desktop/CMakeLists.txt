cmake_minimum_required(VERSION 3.22)
project(OrbitLab LANGUAGES C CXX)

include(FetchContent)
if(POLICY CMP0135)
    cmake_policy(SET CMP0135 NEW)
endif()
set(BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
FetchContent_Declare(raylib
    URL https://codeload.github.com/raysan5/raylib/tar.gz/refs/tags/6.2
    URL_HASH SHA256=df7a13129b1bec9e73a6962efff170beba310ee6eab8f94cd000b7316b4db5ee
    TLS_VERIFY TRUE
)
FetchContent_MakeAvailable(raylib)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
find_package(Threads REQUIRED)
add_library(orbit_core STATIC
    ../core/model.cpp ../core/suite.cpp ../core/logic.cpp
    ../core/network.cpp ../core/transport.cpp ../core/storage.cpp ../core/process.cpp)
target_link_libraries(orbit_core PUBLIC Threads::Threads)
find_package(ZLIB QUIET)
if(ZLIB_FOUND)
    target_link_libraries(orbit_core PRIVATE ZLIB::ZLIB)
    target_compile_definitions(orbit_core PRIVATE ORBIT_ZLIB)
endif()
if(WIN32)
    target_link_libraries(orbit_core PUBLIC ws2_32)
endif()
target_include_directories(orbit_core PUBLIC ../core)
target_compile_features(orbit_core PUBLIC cxx_std_17)

add_executable(orbit src/main.cpp src/graphics.cpp src/geometry.cpp src/report.cpp src/dashboard.cpp src/profile.cpp
    src/codec.cpp src/pipeline.cpp src/context.cpp)
target_include_directories(orbit PRIVATE "${raylib_SOURCE_DIR}/src/external/glfw/include" "${raylib_SOURCE_DIR}/src")
target_link_libraries(orbit PRIVATE orbit_core raylib)
if(MINGW)
    target_link_options(orbit PRIVATE -municode)
endif()
# Keep the executable and its resources together on multi-config generators too.
set_target_properties(orbit PROPERTIES RUNTIME_OUTPUT_DIRECTORY "$<1:${CMAKE_BINARY_DIR}>")
foreach(asset limit.txt planet.png orbit.vs orbit.fs)
    configure_file("assets/${asset}" "${CMAKE_BINARY_DIR}/assets/${asset}" COPYONLY)
endforeach()

include(CTest)
if(BUILD_TESTING)
    foreach(name test logic_test network_test storage_test transport_test suite_test)
        add_executable(orbit_${name} ../core/${name}.cpp)
        target_link_libraries(orbit_${name} PRIVATE orbit_core)
        target_compile_options(orbit_${name} PRIVATE "$<IF:$<CXX_COMPILER_ID:MSVC>,/UNDEBUG,-UNDEBUG>")
        add_test(NAME orbit_${name} COMMAND orbit_${name})
        set_tests_properties(orbit_${name} PROPERTIES TIMEOUT 90 SKIP_RETURN_CODE 3)
    endforeach()
endif()

option(ORBIT_GRAPHICS_TESTS "Run checks that open windows on a desktop display" OFF)
if(BUILD_TESTING)
    set(desktop_cases G06 G09)
    if(ORBIT_GRAPHICS_TESTS)
        list(APPEND desktop_cases G07 G10)
    endif()
    foreach(id IN LISTS desktop_cases)
        add_test(NAME orbit_${id} COMMAND orbit --suite full --case ${id}
            --report "${CMAKE_BINARY_DIR}/${id}.json")
        set_tests_properties(orbit_${id} PROPERTIES TIMEOUT 100)
    endforeach()
    set_tests_properties(orbit_G09 PROPERTIES SKIP_RETURN_CODE 3)
    if(ORBIT_GRAPHICS_TESTS)
        set_tests_properties(orbit_G07 orbit_G10 PROPERTIES SKIP_RETURN_CODE 3)
    endif()
endif()
