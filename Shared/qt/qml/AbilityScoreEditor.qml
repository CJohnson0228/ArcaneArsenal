pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

GridLayout {
    id: root

    required property Character character

    columns: 3
    columnSpacing: 8
    rowSpacing: 8

    Repeater {
        model: [
            { key: "strength", label: qsTr("Strength") },
            { key: "dexterity", label: qsTr("Dexterity") },
            { key: "constitution", label: qsTr("Constitution") },
            { key: "intelligence", label: qsTr("Intelligence") },
            { key: "wisdom", label: qsTr("Wisdom") },
            { key: "charisma", label: qsTr("Charisma") }
        ]

        delegate: Frame {
            id: cell

            required property var modelData

            Layout.fillWidth: true

            ColumnLayout {
                width: parent.width
                spacing: 4

                Label {
                    text: cell.modelData.label
                    font.bold: true
                    Layout.alignment: Qt.AlignHCenter
                }
                SpinBox {
                    id: spin
                    from: 1
                    to: 30
                    editable: true
                    value: root.character[cell.modelData.key]
                    onValueModified: root.character[cell.modelData.key] = value
                    Layout.alignment: Qt.AlignHCenter
                }
                Label {
                    text: Rules.formatModifier(spin.value)
                    font.pixelSize: 20
                    Layout.alignment: Qt.AlignHCenter
                }
            }
        }
    }
}
