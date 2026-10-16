import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

// The core builder UI, shared by Desktop and Mobile. Hosts lay it out (side pane vs. stack page).
ColumnLayout {
    id: root

    required property Character character
    property alias abilityColumns: abilities.columns
    signal saveRequested()

    readonly property var selectedClass: Rules.lookup("classes", character.classId)

    spacing: 16

    TextField {
        Layout.fillWidth: true
        placeholderText: qsTr("Character name")
        font.pixelSize: 22
        text: root.character.name
        onTextEdited: root.character.name = text
    }

    GridLayout {
        Layout.fillWidth: true
        columns: root.width > 560 ? 3 : 1
        columnSpacing: 12
        rowSpacing: 12

        RulesComboBox {
            Layout.fillWidth: true
            label: qsTr("Class")
            model: Rules.classes
            selectedId: root.character.classId
            onPicked: id => root.character.classId = id
        }
        RulesComboBox {
            Layout.fillWidth: true
            label: qsTr("Species")
            model: Rules.species
            selectedId: root.character.speciesId
            onPicked: id => root.character.speciesId = id
        }
        RulesComboBox {
            Layout.fillWidth: true
            label: qsTr("Background")
            model: Rules.backgrounds
            selectedId: root.character.backgroundId
            onPicked: id => root.character.backgroundId = id
        }
    }

    RowLayout {
        spacing: 12

        Label { text: qsTr("Level") }
        SpinBox {
            from: 1
            to: 20
            value: root.character.level
            onValueModified: root.character.level = value
        }
        Label { text: qsTr("Proficiency +%1").arg(root.character.proficiencyBonus) }
        Label {
            visible: root.selectedClass.hitDie !== undefined
            text: qsTr("HP %1 (d%2)")
                .arg(Rules.maxHitPoints(root.character.classId, root.character.level, root.character.constitution))
                .arg(root.selectedClass.hitDie)
        }
    }

    Label {
        text: qsTr("Ability Scores")
        font.bold: true
        font.pixelSize: 16
    }

    AbilityScoreEditor {
        id: abilities
        Layout.fillWidth: true
        character: root.character
    }

    Button {
        Layout.alignment: Qt.AlignRight
        text: root.character.characterId ? qsTr("Save changes") : qsTr("Create character")
        highlighted: true
        enabled: root.character.name.length > 0 && !SupabaseClient.busy
        onClicked: root.saveRequested()
    }
}
