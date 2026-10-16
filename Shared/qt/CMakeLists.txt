# ArcaneCore — C++ rules/model/Supabase layer plus shared QML components,
# exposed as the QML module `ArcaneArsenal.Core`. Consumed by Desktop and Mobile:
#
#   add_subdirectory(../Shared/qt ${CMAKE_CURRENT_BINARY_DIR}/ArcaneCore)
#   target_link_libraries(app PRIVATE ArcaneCore ArcaneCoreplugin)
#   // main.cpp: Q_IMPORT_QML_PLUGIN(ArcaneArsenal_CorePlugin)

find_package(Qt6 6.8 REQUIRED COMPONENTS Core Network Qml Quick QuickControls2)

set(ARCANE_SUPABASE_URL "http://127.0.0.1:54321" CACHE STRING
    "Supabase project URL (overridable at runtime via the ARCANE_SUPABASE_URL env var)")
set(ARCANE_SUPABASE_ANON_KEY "" CACHE STRING
    "Supabase anon/publishable key (overridable at runtime via the ARCANE_SUPABASE_ANON_KEY env var)")

qt_add_library(ArcaneCore STATIC)

qt_add_qml_module(ArcaneCore
    URI ArcaneArsenal.Core
    VERSION 1.0
    SOURCES
        src/character.h src/character.cpp
        src/rules.h src/rules.cpp
        src/supabaseclient.h src/supabaseclient.cpp
    QML_FILES
        qml/AbilityScoreEditor.qml
        qml/CharacterBuilderForm.qml
        qml/CharacterList.qml
        qml/RulesComboBox.qml
        qml/SignInForm.qml
)

qt_add_resources(ArcaneCore "srd_data"
    PREFIX "/arcane/data"
    BASE "../data/srd-5.2"
    FILES
        ../data/srd-5.2/classes.json
        ../data/srd-5.2/species.json
        ../data/srd-5.2/backgrounds.json
)

target_include_directories(ArcaneCore PUBLIC src)

target_compile_definitions(ArcaneCore PRIVATE
    ARCANE_SUPABASE_URL="${ARCANE_SUPABASE_URL}"
    ARCANE_SUPABASE_ANON_KEY="${ARCANE_SUPABASE_ANON_KEY}"
)

target_link_libraries(ArcaneCore PUBLIC
    Qt6::Core
    Qt6::Network
    Qt6::Qml
    Qt6::Quick
    Qt6::QuickControls2
)
