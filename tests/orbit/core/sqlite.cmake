include(FetchContent)
FetchContent_Declare(orbit_sqlite
    URL https://www.sqlite.org/2026/sqlite-amalgamation-3550000.zip
    URL_HASH SHA256=c3408626159420e3096ff78825648787eb92e3e1250ecbae1ea096cfeb1fd782
    TLS_VERIFY TRUE)
FetchContent_MakeAvailable(orbit_sqlite)
add_library(orbit_database STATIC "${orbit_sqlite_SOURCE_DIR}/sqlite3.c")
target_include_directories(orbit_database PUBLIC "${orbit_sqlite_SOURCE_DIR}")
target_compile_definitions(orbit_database PRIVATE SQLITE_OMIT_LOAD_EXTENSION SQLITE_THREADSAFE=1)
set_target_properties(orbit_database PROPERTIES POSITION_INDEPENDENT_CODE ON C_VISIBILITY_PRESET hidden)
