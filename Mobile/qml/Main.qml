import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts
import ArcaneArsenal.Core

ApplicationWindow {
    id: window

    property var characters: []

    width: 400
    height: 800
    visible: true
    title: qsTr("Arcane Arsenal")

    Material.theme: Material.Dark
    Material.accent: Material.Amber

    Character { id: draft }

    Connections {
        target: SupabaseClient
        function onSessionChanged() {
            if (SupabaseClient.signedIn) {
                SupabaseClient.fetchCharacters()
                stack.replace(null, listPage)
            } else {
                window.characters = []
                draft.reset()
                stack.replace(null, signInPage)
            }
        }
        function onCharactersFetched(rows) { window.characters = rows }
        function onCharacterSaved(row) {
            draft.loadFromMap(row)
            SupabaseClient.fetchCharacters()
            stack.pop()
        }
    }

    StackView {
        id: stack
        anchors.fill: parent
        initialItem: signInPage
    }

    Component {
        id: signInPage
        Page {
            SignInForm {
                anchors.centerIn: parent
                width: parent.width - 48
            }
        }
    }

    Component {
        id: listPage
        Page {
            header: ToolBar {
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 16
                    Label {
                        text: qsTr("Characters")
                        font.pixelSize: 20
                        Layout.fillWidth: true
                    }
                    ToolButton {
                        text: qsTr("Sign out")
                        onClicked: SupabaseClient.signOut()
                    }
                }
            }

            CharacterList {
                anchors.fill: parent
                characters: window.characters
                onSelected: row => {
                    draft.loadFromMap(row)
                    stack.push(builderPage)
                }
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
                onClicked: {
                    draft.reset()
                    stack.push(builderPage)
                }
            }
        }
    }

    Component {
        id: builderPage
        Page {
            header: ToolBar {
                RowLayout {
                    anchors.fill: parent
                    ToolButton {
                        text: "‹"
                        font.pixelSize: 24
                        onClicked: stack.pop()
                    }
                    Label {
                        text: draft.name || qsTr("New character")
                        font.pixelSize: 20
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                }
            }

            ScrollView {
                id: scroll
                anchors.fill: parent
                padding: 16
                contentWidth: availableWidth

                CharacterBuilderForm {
                    width: scroll.availableWidth
                    character: draft
                    abilityColumns: 2
                    onSaveRequested: SupabaseClient.saveCharacter(draft.toMap())
                }
            }
        }
    }
}
