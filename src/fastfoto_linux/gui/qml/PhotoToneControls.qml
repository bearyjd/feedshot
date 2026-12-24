import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2

ColumnLayout {
    id: root
    required property var editor

    component ToneControl: PhotoSlider {
        required property string field
        controlName: "photoTone" + field.charAt(0).toUpperCase() + field.slice(1)
        value: editor.color.tone[field]
        onMoved: value => editor.color.setTone(field, value)
    }

    ToneControl {
        editor: root.editor
        field: "brightness"
        label: qsTr("Brightness")
        from: -50
        to: 50
    }
    ToneControl {
        editor: root.editor
        field: "contrast"
        label: qsTr("Contrast")
        from: -50
        to: 50
    }
    ToneControl {
        editor: root.editor
        field: "saturation"
        label: qsTr("Saturation")
        from: -100
        to: 100
    }
    ToneControl {
        editor: root.editor
        field: "strength"
        label: qsTr("Adjustment strength")
        from: 0
        to: 100
    }
    QQC2.Label {
        Layout.fillWidth: true
        text: qsTr("Adjustment strength affects brightness, contrast and saturation; eye strength is separate.")
        textFormat: Text.PlainText
        wrapMode: Text.WordWrap
    }
    QQC2.Button {
        objectName: "photoResetTone"
        text: qsTr("Reset adjustments")
        Accessible.name: qsTr("Reset adjustments")
        enabled: root.editor.canEdit
        onClicked: root.editor.color.resetTone()
    }
}
