# WebAssembly build of the core for the web app. Produces arcane_core.mjs + arcane_core.wasm
# (an ES module factory). Web/scripts/build-wasm.mjs builds this preset and copies the output
# into Web/src/wasm/generated.
if(NOT EMSCRIPTEN)
    message(FATAL_ERROR "ARCANE_WASM needs the Emscripten toolchain (cmake --preset wasm)")
endif()

add_executable(arcane_core_wasm bindings.cpp)
target_link_libraries(arcane_core_wasm PRIVATE arcane::core)
set_target_properties(arcane_core_wasm PROPERTIES OUTPUT_NAME arcane_core SUFFIX ".mjs")

# Native wasm exceptions: the core reports errors by throwing.
target_compile_options(arcane_core_wasm PRIVATE -fwasm-exceptions)
target_compile_options(arcane_core PRIVATE -fwasm-exceptions)
target_compile_options(arcane_miniz PRIVATE -fwasm-exceptions)
target_link_options(arcane_core_wasm PRIVATE
    -fwasm-exceptions
    -lembind
    -sMODULARIZE=1
    -sEXPORT_ES6=1
    -sEXPORT_NAME=createArcaneCore
    -sENVIRONMENT=web,worker,node
    -sALLOW_MEMORY_GROWTH=1
    -sFILESYSTEM=0
    -sINCOMING_MODULE_JS_API=locateFile,wasmBinary
    # No eval/new Function: the web app's Content-Security-Policy forbids them.
    -sDYNAMIC_EXECUTION=0
)
