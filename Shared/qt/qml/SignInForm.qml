import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ArcaneArsenal.Core

ColumnLayout {
    id: root

    spacing: 12

    Label {
        text: qsTr("Arcane Arsenal")
        font.pixelSize: 30
        Layout.alignment: Qt.AlignHCenter
    }

    TextField {
        id: email
        Layout.fillWidth: true
        placeholderText: qsTr("Email")
        inputMethodHints: Qt.ImhEmailCharactersOnly | Qt.ImhNoAutoUppercase
    }

    TextField {
        id: password
        Layout.fillWidth: true
        placeholderText: qsTr("Password")
        echoMode: TextInput.Password
        onAccepted: signInButton.clicked()
    }

    RowLayout {
        Layout.fillWidth: true

        Button {
            id: signInButton
            Layout.fillWidth: true
            text: qsTr("Sign in")
            highlighted: true
            enabled: !SupabaseClient.busy && email.text.length > 0 && password.text.length > 0
            onClicked: SupabaseClient.signIn(email.text, password.text)
        }
        Button {
            Layout.fillWidth: true
            text: qsTr("Create account")
            flat: true
            enabled: signInButton.enabled
            onClicked: SupabaseClient.signUp(email.text, password.text)
        }
    }

    Label {
        id: message
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        visible: text.length > 0
    }

    Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        visible: !SupabaseClient.configured
        color: "orange"
        text: qsTr("Supabase key not set. Configure ARCANE_SUPABASE_ANON_KEY (see README).")
    }

    Connections {
        target: SupabaseClient
        function onErrorOccurred(text) { message.color = "firebrick"; message.text = text }
        function onInfoMessage(text) { message.color = message.palette.windowText; message.text = text }
        function onSessionChanged() { message.text = "" }
    }
}
