add_executable(arcane_core_tests
    main.cpp
    rational_test.cpp
    formula_test.cpp
    dice_test.cpp
    bundle_test.cpp
    import_test.cpp
    fixtures_test.cpp
)
# bundle_test builds raw zips by hand to test files our writer would never produce.
target_link_libraries(arcane_core_tests PRIVATE arcane::core arcane_miniz doctest::doctest)
target_compile_definitions(arcane_core_tests PRIVATE
    ARCANE_FIXTURES_DIR="${CMAKE_CURRENT_SOURCE_DIR}/../../fixtures")
add_test(NAME arcane_core_tests COMMAND arcane_core_tests)
