find_package(Qt6 REQUIRED COMPONENTS Test)

qt_add_executable(tst_library tst_library.cpp)
target_link_libraries(tst_library PRIVATE ArcaneCore Qt6::Test)
add_test(NAME tst_library COMMAND tst_library)
set_tests_properties(tst_library PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")

# Only Shared/qt/src/networkgate.* may open network connections (docs/DESIGN.md §7.5).
add_test(NAME network_gate_check
    COMMAND ${CMAKE_CURRENT_SOURCE_DIR}/../../../tools/check-network-gate.sh
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/../../..)
