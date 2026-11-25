# Third-party code, pinned by tag and fetched at configure time. All MIT-licensed.
include(FetchContent)

FetchContent_Declare(nlohmann_json
    URL https://github.com/nlohmann/json/releases/download/v3.12.0/json.tar.xz
    DOWNLOAD_EXTRACT_TIMESTAMP ON
    EXCLUDE_FROM_ALL)

# SOURCE_SUBDIR points at a folder that doesn't exist, so MakeAvailable downloads the
# sources without adding the project's own CMake build.
FetchContent_Declare(miniz
    URL https://github.com/richgel999/miniz/archive/refs/tags/3.1.2.tar.gz
    DOWNLOAD_EXTRACT_TIMESTAMP ON
    SOURCE_SUBDIR arcane-sources-only)

FetchContent_Declare(picosha2
    URL https://github.com/okdshin/PicoSHA2/archive/refs/tags/v1.0.1.tar.gz
    DOWNLOAD_EXTRACT_TIMESTAMP ON
    SOURCE_SUBDIR arcane-sources-only)

set(JSON_BuildTests OFF CACHE INTERNAL "")
set(JSON_SystemInclude ON CACHE INTERNAL "")
FetchContent_MakeAvailable(nlohmann_json miniz picosha2)

# miniz is compiled from its sources directly, so its options (no stdio, no time) are under
# our control and the build is the same under Emscripten. cmake/miniz/miniz_export.h stands in
# for the header miniz's own CMake build would generate.
add_library(arcane_miniz STATIC
    ${miniz_SOURCE_DIR}/miniz.c
    ${miniz_SOURCE_DIR}/miniz_tdef.c
    ${miniz_SOURCE_DIR}/miniz_tinfl.c
    ${miniz_SOURCE_DIR}/miniz_zip.c
)
target_include_directories(arcane_miniz SYSTEM PUBLIC ${miniz_SOURCE_DIR} ${CMAKE_CURRENT_LIST_DIR}/miniz)
target_compile_definitions(arcane_miniz PUBLIC MINIZ_NO_STDIO MINIZ_NO_TIME MINIZ_NO_ZLIB_COMPATIBLE_NAMES)
set_target_properties(arcane_miniz PROPERTIES POSITION_INDEPENDENT_CODE ON C_VISIBILITY_PRESET hidden)

add_library(picosha2 INTERFACE)
target_include_directories(picosha2 SYSTEM INTERFACE ${picosha2_SOURCE_DIR})

if(ARCANE_CORE_TESTS)
    FetchContent_Declare(doctest
        URL https://github.com/doctest/doctest/archive/refs/tags/v2.5.3.tar.gz
        DOWNLOAD_EXTRACT_TIMESTAMP ON
        EXCLUDE_FROM_ALL)
    set(DOCTEST_WITH_TESTS OFF CACHE INTERNAL "")
    FetchContent_MakeAvailable(doctest)
endif()
