pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

// Author name, dice default, and the network gate (docs/DESIGN.md §7.5).
Flickable {
    id: root

    contentHeight: column.implicitHeight + 48
    clip: true

    readonly property var featureInfo: ({
        catalog: { label: qsTr("Pack catalog"), help: qsTr("Download new content packs.") },
        hub: { label: qsTr("Community hub"), help: qsTr("Browse and share with other Arcane Arsenal users.") },
        lan: { label: qsTr("Table sharing (local Wi-Fi)"), help: qsTr("Exchange characters and campaigns with players nearby.") }
    })

    ColumnLayout {
        id: column
        width: Math.min(root.width - 32, 640)
        x: (root.width - width) / 2
        y: 24
        spacing: 20

        Label { text: qsTr("Settings"); font.pixelSize: 28; color: Theme.text }

        GroupBox {
            Layout.fillWidth: true
            title: qsTr("You")
            ColumnLayout {
                anchors.fill: parent
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.muted
                    text: qsTr("Your name is shown on characters and homebrew you share. There's no account: this device keeps a private author ID.")
                }
                TextField {
                    Layout.fillWidth: true
                    placeholderText: qsTr("Your name")
                    text: Library.authorName
                    maximumLength: 100
                    onEditingFinished: Library.authorName = text
                }
            }
        }

        GroupBox {
            Layout.fillWidth: true
            title: qsTr("Dice")
            ColumnLayout {
                anchors.fill: parent
                RadioButton {
                    id: appDice
                    text: qsTr("Roll in the app: click a roll to roll it")
                    checked: (Library.setting("dice", { mode: "app" }).mode ?? "app") === "app"
                    onToggled: if (checked) Library.setSetting("dice", { mode: "app" })
                }
                RadioButton {
                    text: qsTr("I roll real dice: let me type the results")
                    checked: !appDice.checked
                    onToggled: if (checked) Library.setSetting("dice", { mode: "manual" })
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.muted
                    text: qsTr("Either way, you can always do the other for a single roll.")
                }
            }
        }

        GroupBox {
            Layout.fillWidth: true
            title: qsTr("Internet")
            ColumnLayout {
                anchors.fill: parent
                spacing: 12
                Switch {
                    text: qsTr("Offline mode")
                    checked: NetworkGate.offline
                    onToggled: NetworkGate.offline = checked
                }
                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.muted
                    text: NetworkGate.offline
                        ? qsTr("Arcane Arsenal won't connect to anything. Everything you make stays on this device; share it by exporting files.")
                        : qsTr("Features below may connect only if you allow them. This version has no online features yet.")
                }
                Repeater {
                    model: NetworkGate.features
                    delegate: RowLayout {
                        id: row
                        required property string modelData
                        Layout.fillWidth: true
                        enabled: !NetworkGate.offline
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            Label { text: root.featureInfo[row.modelData].label; color: Theme.text }
                            Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                text: root.featureInfo[row.modelData].help
                                color: Theme.muted
                                font.pixelSize: 12
                            }
                        }
                        ComboBox {
                            model: [
                                { value: "ask", text: qsTr("Ask first") },
                                { value: "allow", text: qsTr("Allow") },
                                { value: "deny", text: qsTr("Never") }
                            ]
                            textRole: "text"
                            valueRole: "value"
                            Component.onCompleted: currentIndex = indexOfValue(NetworkGate.permission(row.modelData))
                            onActivated: NetworkGate.setPermission(row.modelData, currentValue)
                        }
                    }
                }
            }
        }

        Label {
            Layout.fillWidth: true
            wrapMode: Text.WrapAnywhere
            color: Theme.muted
            font.pixelSize: 11
            text: qsTr("Library: %1").arg(Library.databasePath)
        }
    }
}
