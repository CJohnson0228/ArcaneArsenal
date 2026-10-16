import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

ApplicationWindow {
    id: window

    property var characters: []

    width: 1100
    height: 720
    minimumWidth: 720
    minimumHeight: 480
    visible: true
    title: qsTr("Arcane Arsenal")

    Character { id: draft }

    Connections {
        target: SupabaseClient
        function onSessionChanged() {
            if (SupabaseClient.signedIn) {
                SupabaseClient.fetchCharacters()
            } else {
                window.characters = []
                draft.reset()
            }
        }
        function onCharactersFetched(rows) { window.characters = rows }
        function onCharacterSaved(row) {
            draft.loadFromMap(row)
            SupabaseClient.fetchCharacters()
        }
        function onErrorOccurred(message) { statusLabel.text = message }
    }

    header: ToolBar {
        visible: SupabaseClient.signedIn
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            Label {
                text: qsTr("Arcane Arsenal")
                font.bold: true
                Layout.fillWidth: true
            }
            Label { text: SupabaseClient.userEmail; opacity: 0.7 }
            ToolButton {
                text: qsTr("Sign out")
                onClicked: SupabaseClient.signOut()
            }
        }
    }

    footer: Label {
        id: statusLabel
        visible: text.length > 0 && SupabaseClient.signedIn
        padding: 6
        color: "firebrick"
    }

    StackLayout {
        anchors.fill: parent
        currentIndex: SupabaseClient.signedIn ? 1 : 0

        Item {
            SignInForm {
                anchors.centerIn: parent
                width: Math.min(parent.width - 48, 380)
            }
        }

        SplitView {
            ColumnLayout {
                SplitView.preferredWidth: 280
                SplitView.minimumWidth: 200
                spacing: 0

                Button {
                    Layout.fillWidth: true
                    Layout.margins: 8
                    text: qsTr("+ New character")
                    onClicked: draft.reset()
                }
                CharacterList {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    characters: window.characters
                    onSelected: row => draft.loadFromMap(row)
                }
            }

            ScrollView {
                id: scroll
                SplitView.fillWidth: true
                padding: 24
                contentWidth: availableWidth

                CharacterBuilderForm {
                    width: scroll.availableWidth
                    character: draft
                    onSaveRequested: {
                        statusLabel.text = ""
                        SupabaseClient.saveCharacter(draft.toMap())
                    }
                }
            }
        }
    }
}
