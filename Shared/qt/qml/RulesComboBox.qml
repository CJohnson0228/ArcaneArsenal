import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Labelled picker over a Rules list (classes / species / backgrounds).
ColumnLayout {
    id: root

    property alias label: caption.text
    property alias model: combo.model
    property string selectedId
    signal picked(string id)

    spacing: 4

    Label { id: caption; opacity: 0.8 }

    ComboBox {
        id: combo
        Layout.fillWidth: true
        textRole: "name"
        valueRole: "id"
        displayText: currentIndex < 0 ? qsTr("Choose…") : currentText
        currentIndex: indexOfValue(root.selectedId)
        onActivated: root.picked(currentValue)
    }
}
