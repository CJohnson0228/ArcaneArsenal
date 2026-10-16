pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

// List of character rows as returned by SupabaseClient.charactersFetched.
ListView {
    id: root

    required property var characters
    signal selected(var row)

    model: characters
    clip: true

    delegate: ItemDelegate {
        id: entry

        required property var modelData

        width: root.width
        onClicked: root.selected(entry.modelData)

        contentItem: ColumnLayout {
            spacing: 2
            Label {
                text: entry.modelData.name
                font.bold: true
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            Label {
                opacity: 0.7
                elide: Text.ElideRight
                Layout.fillWidth: true
                text: qsTr("Level %1 %2 %3")
                    .arg(entry.modelData.level)
                    .arg(Rules.lookup("species", entry.modelData.species_id).name ?? "")
                    .arg(Rules.lookup("classes", entry.modelData.class_id).name ?? "")
            }
        }
    }

    Label {
        anchors.centerIn: parent
        visible: root.count === 0
        opacity: 0.6
        text: qsTr("No characters yet")
    }
}
