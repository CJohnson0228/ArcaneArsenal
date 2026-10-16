cmake_minimum_required(VERSION 3.22)

project(ArcaneArsenalMobile VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(Qt6 6.8 REQUIRED COMPONENTS Gui Quick QuickControls2)
qt_standard_project_setup(REQUIRES 6.8)

add_subdirectory(../Shared/qt ${CMAKE_CURRENT_BINARY_DIR}/ArcaneCore)

qt_add_executable(ArcaneArsenalMobile src/main.cpp)

qt_add_qml_module(ArcaneArsenalMobile
    URI ArcaneArsenal.Mobile
    VERSION 1.0
    QML_FILES
        qml/Main.qml
)

set_target_properties(ArcaneArsenalMobile PROPERTIES
    OUTPUT_NAME arcane-arsenal-mobile
    # Android
    QT_ANDROID_PACKAGE_NAME com.arcanearsenal.mobile
    QT_ANDROID_APP_NAME "Arcane Arsenal"
    # iOS
    MACOSX_BUNDLE TRUE
    MACOSX_BUNDLE_GUI_IDENTIFIER com.arcanearsenal.mobile
    MACOSX_BUNDLE_BUNDLE_NAME "Arcane Arsenal"
)

target_link_libraries(ArcaneArsenalMobile PRIVATE
    Qt6::Gui
    Qt6::Quick
    Qt6::QuickControls2
    ArcaneCore
    ArcaneCoreplugin
)

include(GNUInstallDirs)
install(TARGETS ArcaneArsenalMobile
    BUNDLE DESTINATION .
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
)
