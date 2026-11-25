pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

// Characters of one game, as Library records.
ListView {
    id: root

    required property var characters
    property string selectedId
    signal selected(var record)

    model: characters
    clip: true

    delegate: ItemDelegate {
        id: entry

        required property var modelData
        readonly property var build: modelData.build ?? {}
        readonly property bool mine: Library.isMine(modelData)

        width: root.width
        highlighted: modelData.id === root.selectedId
        onClicked: root.selected(entry.modelData)

        contentItem: ColumnLayout {
            spacing: 2
            RowLayout {
                Layout.fillWidth: true
                Label {
                    text: entry.modelData.name
                    font.bold: true
                    elide: Text.ElideRight
                    color: Theme.text
                    Layout.fillWidth: true
                }
                Label {
                    visible: !entry.mine
                    text: qsTr("from %1").arg(entry.modelData.owner_name || qsTr("someone"))
                    color: Theme.muted
                    font.pixelSize: 12
                }
            }
            Label {
                elide: Text.ElideRight
                Layout.fillWidth: true
                color: Theme.muted
                text: qsTr("Level %1 %2 %3")
                    .arg(entry.build.level ?? 1)
                    .arg(Rules.lookup("species", entry.build.speciesId ?? "").name ?? "")
                    .arg(Rules.lookup("classes", entry.build.classId ?? "").name ?? "")
            }
        }
    }

    Label {
        anchors.centerIn: parent
        visible: root.count === 0
        color: Theme.muted
        text: qsTr("No characters yet")
    }
}
