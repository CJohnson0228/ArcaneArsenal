# ArcaneCore: the Qt layer shared by Desktop and Mobile (library storage, network gate, bundles,
# the D&D rules data) plus shared QML, exposed as the QML module `ArcaneArsenal.Core`.
# It links the plain C++ core in Shared/engine. Consumers:
#
#   add_subdirectory(../Shared/qt ${CMAKE_CURRENT_BINARY_DIR}/ArcaneArsenal/Core)
#   target_link_libraries(app PRIVATE ArcaneCore ArcaneCoreplugin)
#   // main.cpp: Q_IMPORT_QML_PLUGIN(ArcaneArsenal_CorePlugin)

find_package(Qt6 6.8 REQUIRED COMPONENTS Core Network Qml Quick QuickControls2 Sql)

if(NOT TARGET arcane::core)
    add_subdirectory(../engine ${CMAKE_CURRENT_BINARY_DIR}/engine)
endif()

option(ARCANE_QT_TESTS "Build the ArcaneCore Qt tests" OFF)

qt_add_library(ArcaneCore STATIC)

# Must be set before qt_add_qml_module reads the file list.
set_source_files_properties(qml/Theme.qml PROPERTIES QT_QML_SINGLETON_TYPE TRUE)

qt_add_qml_module(ArcaneCore
    URI ArcaneArsenal.Core
    VERSION 1.0
    SOURCES
        src/bundles.h src/bundles.cpp
        src/character.h src/character.cpp
        src/library.h src/library.cpp
        src/networkgate.h src/networkgate.cpp
        src/rules.h src/rules.cpp
    QML_FILES
        qml/AbilityScoreEditor.qml
        qml/CharacterBuilderForm.qml
        qml/CharacterList.qml
        qml/GameLauncher.qml
        qml/LicencesPage.qml
        qml/ReceivePage.qml
        qml/RulesComboBox.qml
        qml/SettingsPage.qml
        qml/Theme.qml
)


qt_add_resources(ArcaneCore "builtin_packs"
    PREFIX "/arcane/data"
    BASE "../data"
    FILES ../data/builtin-packs.json
)

qt_add_resources(ArcaneCore "srd_data"
    PREFIX "/arcane/data"
    BASE "../data/srd-5.2"
    FILES
        ../data/srd-5.2/classes.json
        ../data/srd-5.2/species.json
        ../data/srd-5.2/backgrounds.json
)

file(GLOB ARCANE_MIGRATIONS CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/../storage/migrations/*.sql)
qt_add_resources(ArcaneCore "storage_migrations"
    PREFIX "/arcane/storage"
    BASE "../storage"
    FILES ${ARCANE_MIGRATIONS}
)

target_include_directories(ArcaneCore PUBLIC src)

target_link_libraries(ArcaneCore PUBLIC
    Qt6::Core
    Qt6::Network
    Qt6::Qml
    Qt6::Quick
    Qt6::QuickControls2
    Qt6::Sql
    arcane::core
)

if(ARCANE_QT_TESTS)
    add_subdirectory(tests)
endif()
