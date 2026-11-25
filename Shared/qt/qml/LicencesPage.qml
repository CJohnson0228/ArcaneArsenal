pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

// Attribution for built-in and installed content, and third-party software notices.
Flickable {
    id: root

    contentHeight: column.implicitHeight + 48
    clip: true

    readonly property var software: [
        { name: "Qt 6", licence: "LGPL-3.0", url: "https://www.qt.io/licensing/" },
        { name: "nlohmann/json", licence: "MIT", url: "https://github.com/nlohmann/json" },
        { name: "miniz", licence: "MIT", url: "https://github.com/richgel999/miniz" },
        { name: "PicoSHA2", licence: "MIT", url: "https://github.com/okdshin/PicoSHA2" },
        { name: "SQLite", licence: "Public domain", url: "https://sqlite.org/copyright.html" }
    ]

    ColumnLayout {
        id: column
        width: Math.min(root.width - 32, 720)
        x: (root.width - width) / 2
        y: 24
        spacing: 16

        Label { text: qsTr("About & licences"); font.pixelSize: 28; color: Theme.text }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: Theme.muted
            text: qsTr("Arcane Arsenal only includes openly licensed game content. Content you create or import belongs to its author.")
        }

        Label { text: qsTr("Game content"); font.pixelSize: 20; color: Theme.accentBright }
        Repeater {
            model: Library.packs()
            delegate: Frame {
                id: packCard
                required property var modelData
                Layout.fillWidth: true
                visible: packCard.modelData.attribution.length > 0 || packCard.modelData.builtin
                background: Rectangle { color: Theme.surface; border.color: Theme.border; radius: 8 }
                ColumnLayout {
                    anchors.fill: parent
                    Label {
                        text: "%1 · %2".arg(packCard.modelData.name).arg(packCard.modelData.license)
                        font.bold: true
                        color: Theme.text
                    }
                    Label {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        color: Theme.muted
                        text: packCard.modelData.attribution
                    }
                }
            }
        }

        Label { text: qsTr("Software"); font.pixelSize: 20; color: Theme.accentBright }
        Repeater {
            model: root.software
            delegate: Label {
                required property var modelData
                color: Theme.text
                text: "%1: %2 (%3)".arg(modelData.name).arg(modelData.licence).arg(modelData.url)
            }
        }
    }
}
