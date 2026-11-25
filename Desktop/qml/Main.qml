pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs
import QtQuick.Layouts
import ArcaneArsenal.Core

ApplicationWindow {
    id: window

    width: 1100
    height: 720
    minimumWidth: 720
    minimumHeight: 480
    visible: true
    title: qsTr("Arcane Arsenal")
    color: Theme.background

    Material.theme: Material.Dark
    Material.accent: Theme.accent
    Material.background: Theme.background

    // Used by the ARCANE_DEV_SHOTS screenshot run (see main.cpp).
    function devShow(page) {
        stack.pop(null)
        if (page === "workspace")
            stack.push(workspace, { gameId: "dnd-5.2" })
        else if (page === "settings")
            stack.push(settingsPage)
        else if (page === "licences")
            stack.push(licencesPage)
    }

    header: ToolBar {
        Material.background: Theme.surface
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 8
            anchors.rightMargin: 8

            ToolButton {
                visible: stack.depth > 1
                text: "‹"
                font.pixelSize: 22
                onClicked: stack.pop()
            }
            Label {
                text: stack.currentItem?.pageTitle ?? qsTr("Arcane Arsenal")
                font.pixelSize: 18
                font.bold: true
                color: Theme.accentBright
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            Label {
                visible: NetworkGate.offline
                text: qsTr("Offline")
                color: Theme.muted
            }
            ToolButton {
                text: qsTr("Receive…")
                onClicked: openDialog.open()
            }
            ToolButton {
                text: qsTr("Settings")
                onClicked: stack.push(settingsPage)
            }
            ToolButton {
                text: qsTr("About")
                onClicked: stack.push(licencesPage)
            }
        }
    }

    StackView {
        id: stack
        anchors.fill: parent
        initialItem: GameLauncher {
            readonly property string pageTitle: qsTr("Arcane Arsenal")
            onGameChosen: gameId => stack.push(workspace, { gameId: gameId })
        }
    }

    FileDialog {
        id: openDialog
        title: qsTr("Receive a character, pack or campaign")
        nameFilters: [qsTr("Arcane Arsenal files (*.aa)"), qsTr("All files (*)")]
        onAccepted: stack.push(receivePage, { file: selectedFile })
    }

    Component {
        id: settingsPage
        SettingsPage { readonly property string pageTitle: qsTr("Settings") }
    }

    Component {
        id: licencesPage
        LicencesPage { readonly property string pageTitle: qsTr("About & licences") }
    }

    Component {
        id: receivePage
        ReceivePage {
            readonly property string pageTitle: qsTr("Receive")
            onCancelled: stack.pop()
            onImported: (kind, itemId) => {
                stack.pop()
                if (kind === "character") {
                    const record = Library.character(itemId)
                    stack.push(workspace, { gameId: record.system, openId: itemId })
                }
            }
        }
    }

    // One game's characters and the builder, side by side.
    Component {
        id: workspace

        SplitView {
            id: split

            required property string gameId
            property string openId
            readonly property string pageTitle: Theme.game(gameId).name
            property var characters: Library.characters(gameId)

            function refresh() { characters = Library.characters(gameId) }
            function open(id) {
                const record = Library.character(id)
                if (record.id)
                    draft.loadFromRecord(record)
                form.status = ""
            }

            Component.onCompleted: {
                draft.reset(gameId)
                if (openId)
                    open(openId)
            }

            Character { id: draft }

            Connections {
                target: Library
                function onCharactersChanged() { split.refresh() }
            }

            ColumnLayout {
                SplitView.preferredWidth: 280
                SplitView.minimumWidth: 200
                spacing: 0

                Button {
                    Layout.fillWidth: true
                    Layout.margins: 8
                    text: qsTr("+ New character")
                    onClicked: { draft.reset(split.gameId); form.status = "" }
                }
                CharacterList {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    characters: split.characters
                    selectedId: draft.characterId
                    onSelected: record => split.open(record.id)
                }
            }

            ScrollView {
                id: scroll
                SplitView.fillWidth: true
                padding: 24
                contentWidth: availableWidth

                CharacterBuilderForm {
                    id: form
                    width: scroll.availableWidth
                    character: draft

                    onSaveRequested: {
                        const saved = Library.saveCharacter(draft.toRecord())
                        if (saved.id) {
                            draft.loadFromRecord(saved)
                            form.statusIsError = false
                            form.status = qsTr("Saved.")
                        } else {
                            form.statusIsError = true
                            form.status = Library.lastError
                        }
                    }
                    onExportRequested: {
                        saveDialog.selectedFile = saveDialog.currentFolder + "/" + Bundles.suggestedFileName(draft.characterId)
                        saveDialog.open()
                    }
                    onDuplicateRequested: {
                        const copy = Library.duplicateCharacter(draft.characterId)
                        if (copy.id) {
                            draft.loadFromRecord(copy)
                            form.statusIsError = false
                            form.status = qsTr("Copied. This one is yours to edit.")
                        }
                    }
                    onDeleteRequested: confirmDelete.open()
                }
            }

            FileDialog {
                id: saveDialog
                title: qsTr("Share character")
                fileMode: FileDialog.SaveFile
                nameFilters: [qsTr("Arcane Arsenal files (*.aa)")]
                defaultSuffix: "aa"
                onAccepted: {
                    const result = Bundles.exportCharacter(draft.characterId, selectedFile)
                    form.statusIsError = !result.ok
                    form.status = result.ok
                        ? qsTr("Saved to %1. Send this file to share the character.").arg(result.path)
                        : result.error
                }
            }

            Dialog {
                id: confirmDelete
                anchors.centerIn: parent
                modal: true
                title: qsTr("Delete %1?").arg(draft.name)
                standardButtons: Dialog.Cancel | Dialog.Ok
                Label { text: qsTr("It will be removed from this device.") }
                onAccepted: {
                    Library.deleteCharacter(draft.characterId)
                    draft.reset(split.gameId)
                }
            }
        }
    }
}
