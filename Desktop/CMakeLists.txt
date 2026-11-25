cmake_minimum_required(VERSION 3.22)

project(ArcaneArsenalDesktop VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Everything ArcaneCore uses, found at this level so Qt can resolve its dependencies.
find_package(Qt6 6.8 REQUIRED COMPONENTS Gui Network Qml Quick QuickControls2 Sql)
qt_standard_project_setup(REQUIRES 6.8)

option(ARCANE_QT_TESTS "Build the ArcaneCore Qt tests" ON)
if(ARCANE_QT_TESTS)
    enable_testing()
endif()

# The binary dir matches the QML module path (ArcaneArsenal/Core) so qmllint can find it.
add_subdirectory(../Shared/qt ${CMAKE_CURRENT_BINARY_DIR}/ArcaneArsenal/Core)

qt_add_executable(ArcaneArsenalDesktop src/main.cpp)

qt_add_qml_module(ArcaneArsenalDesktop
    URI ArcaneArsenal.Desktop
    VERSION 1.0
    QML_FILES
        qml/Main.qml
)

set_target_properties(ArcaneArsenalDesktop PROPERTIES
    OUTPUT_NAME arcane-arsenal
    WIN32_EXECUTABLE TRUE
    MACOSX_BUNDLE TRUE
    MACOSX_BUNDLE_GUI_IDENTIFIER com.arcanearsenal.desktop
)

target_link_libraries(ArcaneArsenalDesktop PRIVATE
    Qt6::Gui
    Qt6::Quick
    Qt6::QuickControls2
    ArcaneCore
    ArcaneCoreplugin
)

include(GNUInstallDirs)
install(TARGETS ArcaneArsenalDesktop
    BUNDLE DESTINATION .
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
)
