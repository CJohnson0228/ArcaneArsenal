pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

// The Receive preview (docs/DESIGN.md §7.5 rule 6): what's in a bundle, who made it, how it
// compares with what's here, what's missing, and the licence. Nothing changes until Import.
Flickable {
    id: root

    property url file
    readonly property var preview: file.toString().length > 0 ? Bundles.inspect(file) : ({})
    property string error

    signal imported(string kind, string itemId)
    signal cancelled()

    contentHeight: column.implicitHeight + 48
    clip: true

    readonly property var statusText: ({
        "new": qsTr("New: you don't have this yet."),
        "newer": qsTr("Update: newer than your copy."),
        "same": qsTr("You already have this exact version."),
        "older": qsTr("Older than your copy."),
        "different-author": qsTr("You have a different item with the same ID; this will be added alongside it."),
        "restore": qsTr("You deleted this before; importing restores it.")
    })

    ColumnLayout {
        id: column
        width: Math.min(root.width - 32, 640)
        x: (root.width - width) / 2
        y: 24
        spacing: 12

        Label { text: qsTr("Receive"); font.pixelSize: 28; color: Theme.text }

        Label {
            Layout.fillWidth: true
            visible: root.preview.ok === false
            wrapMode: Text.Wrap
            color: Theme.danger
            text: qsTr("This file can't be opened: %1").arg(root.preview.error ?? "")
        }

        Frame {
            Layout.fillWidth: true
            visible: root.preview.ok === true
            background: Rectangle { color: Theme.surface; border.color: Theme.border; radius: 8 }

            ColumnLayout {
                anchors.fill: parent
                spacing: 6
                Label {
                    text: root.preview.name ?? ""
                    font.pixelSize: 22
                    font.bold: true
                    color: Theme.accentBright
                }
                Label {
                    color: Theme.text
                    text: qsTr("%1 for %2 · revision %3")
                        .arg(root.preview.kindLabel ?? "")
                        .arg(Theme.game(root.preview.system ?? "").name)
                        .arg(root.preview.revision ?? "")
                }
                Label {
                    color: Theme.muted
                    text: qsTr("By %1 · licence: %2")
                        .arg(root.preview.ownedByMe ? qsTr("you") : (root.preview.author || qsTr("unknown")))
                        .arg(root.preview.license ?? "")
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.text
                    text: root.statusText[root.preview.status] ?? ""
                }
                Repeater {
                    model: root.preview.notes ?? []
                    delegate: Label {
                        required property string modelData
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        color: Theme.muted
                        text: "• " + modelData
                    }
                }
                Repeater {
                    model: root.preview.missing ?? []
                    delegate: Label {
                        required property var modelData
                        color: Theme.danger
                        text: qsTr("Missing: %1 (revision %2 or later)").arg(modelData.id).arg(modelData.minRevision)
                    }
                }
                Label {
                    Layout.fillWidth: true
                    visible: (root.preview.attribution ?? "").length > 0
                    wrapMode: Text.Wrap
                    color: Theme.muted
                    font.pixelSize: 12
                    text: root.preview.attribution ?? ""
                }
            }
        }

        Label {
            Layout.fillWidth: true
            visible: root.error.length > 0
            wrapMode: Text.Wrap
            color: Theme.danger
            text: root.error
        }

        RowLayout {
            Layout.alignment: Qt.AlignRight
            Button {
                text: qsTr("Cancel")
                flat: true
                onClicked: root.cancelled()
            }
            Button {
                text: qsTr("Import")
                highlighted: true
                enabled: root.preview.canImport === true
                onClicked: {
                    const result = Bundles.importFile(root.file)
                    if (result.ok)
                        root.imported(result.kind, result.id)
                    else
                        root.error = result.error
                }
            }
        }
    }
}
