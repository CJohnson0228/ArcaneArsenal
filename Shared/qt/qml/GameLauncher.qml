pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

// The first screen: pick a game. Each game is its own app inside Arcane Arsenal.
Flickable {
    id: root

    signal gameChosen(string gameId)

    contentHeight: column.implicitHeight + 48
    clip: true

    ColumnLayout {
        id: column
        width: Math.min(root.width - 32, 960)
        x: (root.width - width) / 2
        y: 24
        spacing: 16

        Label {
            text: qsTr("Choose a game")
            font.pixelSize: 28
            color: Theme.text
        }

        GridLayout {
            Layout.fillWidth: true
            columns: root.width > 720 ? 2 : 1
            columnSpacing: 16
            rowSpacing: 16

            Repeater {
                model: Theme.games

                delegate: ItemDelegate {
                    id: card

                    required property var modelData

                    Layout.fillWidth: true
                    Layout.preferredHeight: 170
                    enabled: modelData.available
                    onClicked: root.gameChosen(modelData.id)

                    background: Rectangle {
                        radius: 10
                        color: Theme.surface
                        border.color: card.hovered && card.enabled ? Theme.accent : Theme.border
                        border.width: 1
                    }

                    contentItem: ColumnLayout {
                        spacing: 6
                        Label {
                            text: card.modelData.name
                            font.pixelSize: 22
                            font.bold: true
                            color: card.enabled ? Theme.accentBright : Theme.muted
                        }
                        Label {
                            text: card.modelData.subtitle
                            color: Theme.muted
                        }
                        Label {
                            Layout.fillWidth: true
                            text: card.modelData.description
                            wrapMode: Text.Wrap
                            color: Theme.text
                            opacity: card.enabled ? 1 : 0.6
                        }
                        Item { Layout.fillHeight: true }
                        Label {
                            visible: !card.modelData.available
                            text: qsTr("Coming soon")
                            font.italic: true
                            color: Theme.muted
                        }
                    }
                }
            }
        }
    }
}
