# Arcane Arsenal C++ core: the toolkit every game engine can use (formulas, dice, breakdowns),
# the platform pieces shared by every client (bundles, import analysis), and later one engine
# per game. No Qt dependency, so the same code builds natively (Desktop/Mobile, via
# Shared/qt) and to WebAssembly for the web app (ARCANE_WASM).
#
# Standalone:   cmake --preset debug && cmake --build --preset debug && ctest --preset debug
# From Qt:      add_subdirectory(../engine ...) then link arcane::core

cmake_minimum_required(VERSION 3.22)
project(ArcaneCoreEngine VERSION 0.1.0 LANGUAGES C CXX)

if(PROJECT_IS_TOP_LEVEL)
    set(CMAKE_CXX_STANDARD 20)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
endif()

option(ARCANE_CORE_TESTS "Build the core unit and fixture tests" ${PROJECT_IS_TOP_LEVEL})
option(ARCANE_WASM "Build the WebAssembly module for the web app (Emscripten only)" OFF)

include(cmake/dependencies.cmake)

add_library(arcane_core STATIC
    toolkit/src/rational.cpp
    toolkit/src/formula.cpp
    toolkit/src/dice.cpp
    platform/src/manifest.cpp
    platform/src/bundle.cpp
    platform/src/import.cpp
)
add_library(arcane::core ALIAS arcane_core)

target_include_directories(arcane_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/toolkit/include
    ${CMAKE_CURRENT_SOURCE_DIR}/platform/include
)
target_compile_features(arcane_core PUBLIC cxx_std_20)
target_link_libraries(arcane_core
    PUBLIC nlohmann_json::nlohmann_json
    PRIVATE arcane_miniz picosha2
)
set_target_properties(arcane_core PROPERTIES POSITION_INDEPENDENT_CODE ON)

if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options(arcane_core PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wshadow)
endif()

if(ARCANE_CORE_TESTS)
    enable_testing()
    add_subdirectory(tests)
endif()

if(ARCANE_WASM)
    add_subdirectory(wasm)
endif()
