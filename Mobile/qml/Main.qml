pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs
import QtQuick.Layouts
import ArcaneArsenal.Core

ApplicationWindow {
    id: window

    width: 400
    height: 800
    visible: true
    title: qsTr("Arcane Arsenal")
    color: Theme.background

    Material.theme: Material.Dark
    Material.accent: Theme.accent
    Material.background: Theme.background

    header: ToolBar {
        Material.background: Theme.surface
        RowLayout {
            anchors.fill: parent
            ToolButton {
                visible: stack.depth > 1
                text: "‹"
                font.pixelSize: 24
                onClicked: stack.pop()
            }
            Label {
                Layout.leftMargin: stack.depth > 1 ? 0 : 16
                text: stack.currentItem?.pageTitle ?? qsTr("Arcane Arsenal")
                font.pixelSize: 20
                color: Theme.accentBright
                elide: Text.ElideRight
                Layout.fillWidth: true
            }
            ToolButton {
                text: "⋮"
                font.pixelSize: 22
                onClicked: menu.open()
                Menu {
                    id: menu
                    y: parent.height
                    MenuItem { text: qsTr("Receive…"); onTriggered: openDialog.open() }
                    MenuItem { text: qsTr("Settings"); onTriggered: stack.push(settingsPage) }
                    MenuItem { text: qsTr("About & licences"); onTriggered: stack.push(licencesPage) }
                }
            }
        }
    }

    StackView {
        id: stack
        anchors.fill: parent
        initialItem: GameLauncher {
            readonly property string pageTitle: qsTr("Arcane Arsenal")
            onGameChosen: gameId => stack.push(listPage, { gameId: gameId })
        }
    }

    // Phones share through the system share sheet in M5; until then, files.
    FileDialog {
        id: openDialog
        title: qsTr("Receive")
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
                if (kind === "character")
                    stack.push(builderPage, { characterId: itemId })
            }
        }
    }

    Component {
        id: listPage
        Page {
            id: list

            required property string gameId
            readonly property string pageTitle: Theme.game(gameId).name
            property var characters: Library.characters(gameId)

            background: Rectangle { color: Theme.background }

            Connections {
                target: Library
                function onCharactersChanged() { list.characters = Library.characters(list.gameId) }
            }

            CharacterList {
                anchors.fill: parent
                characters: list.characters
                onSelected: record => stack.push(builderPage, { characterId: record.id })
            }

            RoundButton {
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.margins: 20
                width: 64
                height: 64
                text: "+"
                font.pixelSize: 28
                highlighted: true
                onClicked: stack.push(builderPage, { gameId: list.gameId })
            }
        }
    }

    Component {
        id: builderPage
        Page {
            id: builder

            property string characterId
            property string gameId: "dnd-5.2"
            readonly property string pageTitle: draft.name || qsTr("New character")

            background: Rectangle { color: Theme.background }

            Character { id: draft }

            Component.onCompleted: {
                if (characterId)
                    draft.loadFromRecord(Library.character(characterId))
                else
                    draft.reset(gameId)
            }

            ScrollView {
                id: scroll
                anchors.fill: parent
                padding: 16
                contentWidth: availableWidth

                CharacterBuilderForm {
                    id: form
                    width: scroll.availableWidth
                    character: draft
                    abilityColumns: 2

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
                        if (copy.id)
                            draft.loadFromRecord(copy)
                    }
                    onDeleteRequested: confirmDelete.open()
                }
            }

            FileDialog {
                id: saveDialog
                fileMode: FileDialog.SaveFile
                nameFilters: [qsTr("Arcane Arsenal files (*.aa)")]
                defaultSuffix: "aa"
                onAccepted: {
                    const result = Bundles.exportCharacter(draft.characterId, selectedFile)
                    form.statusIsError = !result.ok
                    form.status = result.ok ? qsTr("Saved to %1.").arg(result.path) : result.error
                }
            }

            Dialog {
                id: confirmDelete
                anchors.centerIn: parent
                modal: true
                title: qsTr("Delete %1?").arg(draft.name)
                standardButtons: Dialog.Cancel | Dialog.Ok
                onAccepted: {
                    Library.deleteCharacter(draft.characterId)
                    stack.pop()
                }
            }
        }
    }
}
