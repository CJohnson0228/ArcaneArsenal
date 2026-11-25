import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

// The provisional builder (replaced by the full builder in M2), shared by Desktop and Mobile.
ColumnLayout {
    id: root

    required property Character character
    property alias abilityColumns: abilities.columns
    property string status
    property bool statusIsError: false

    signal saveRequested()
    signal exportRequested()
    signal duplicateRequested()
    signal deleteRequested()

    readonly property var selectedClass: Rules.lookup("classes", character.classId)
    readonly property bool editable: !character.readOnly
    readonly property bool saved: character.characterId.length > 0

    spacing: 16

    Frame {
        Layout.fillWidth: true
        visible: root.character.readOnly
        background: Rectangle { color: Theme.surface; border.color: Theme.accent; radius: 8 }
        RowLayout {
            anchors.fill: parent
            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.text
                text: qsTr("Made by %1. This copy is read-only; it updates when you import a newer version.")
                    .arg(root.character.ownerName || qsTr("someone else"))
            }
            Button {
                text: qsTr("Make my own copy")
                onClicked: root.duplicateRequested()
            }
        }
    }

    TextField {
        Layout.fillWidth: true
        placeholderText: qsTr("Character name")
        font.pixelSize: 22
        readOnly: !root.editable
        text: root.character.name
        onTextEdited: root.character.name = text
    }

    GridLayout {
        Layout.fillWidth: true
        columns: root.width > 560 ? 3 : 1
        columnSpacing: 12
        rowSpacing: 12
        enabled: root.editable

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
        enabled: root.editable

        Label { text: qsTr("Level"); color: Theme.text }
        SpinBox {
            from: 1
            to: 20
            value: root.character.level
            onValueModified: root.character.level = value
        }
        Label {
            color: Theme.text
            text: qsTr("Proficiency +%1").arg(root.character.proficiencyBonus)
        }
        Label {
            color: Theme.text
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
        color: Theme.text
    }

    AbilityScoreEditor {
        id: abilities
        Layout.fillWidth: true
        enabled: root.editable
        character: root.character
    }

    Label {
        Layout.fillWidth: true
        visible: root.status.length > 0
        text: root.status
        wrapMode: Text.Wrap
        color: root.statusIsError ? Theme.danger : Theme.muted
    }

    Flow {
        Layout.fillWidth: true
        spacing: 8
        layoutDirection: Qt.RightToLeft

        Button {
            visible: root.editable
            text: root.saved ? qsTr("Save changes") : qsTr("Create character")
            highlighted: true
            enabled: root.character.name.trim().length > 0 && (root.character.dirty || !root.saved)
            onClicked: root.saveRequested()
        }
        Button {
            visible: root.saved
            text: qsTr("Share…")
            enabled: !root.character.dirty
            ToolTip.visible: hovered && root.character.dirty
            ToolTip.text: qsTr("Save your changes first")
            onClicked: root.exportRequested()
        }
        Button {
            visible: root.saved && root.editable
            text: qsTr("Duplicate")
            flat: true
            onClicked: root.duplicateRequested()
        }
        Button {
            visible: root.saved
            text: qsTr("Delete")
            flat: true
            onClicked: root.deleteRequested()
        }
    }
}
