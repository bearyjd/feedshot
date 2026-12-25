import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2

// A labelled whole-number slider of the photo editor; one drag is one undo step.
ColumnLayout {
    id: control

    required property var editor
    required property string controlName
    required property string label
    // Aliases, so that a caller's binding sits on the slider itself: every change of the editor
    // sets the handle again, also after an edit that was refused.
    property alias from: slider.from
    property alias to: slider.to
    property alias value: slider.value

    signal moved(int value)

    Layout.fillWidth: true
    spacing: 0

    QQC2.Label {
        objectName: control.controlName + "Label"
        text: control.label
        textFormat: Text.PlainText
    }
    QQC2.Slider {
        id: slider
        objectName: control.controlName
        Layout.fillWidth: true
        stepSize: 1
        snapMode: QQC2.Slider.SnapAlways
        enabled: control.editor.canEdit
        Accessible.name: control.label
        onPressedChanged: {
            if (pressed) control.editor.beginGesture();
            else control.editor.endGesture();
        }
        onMoved: control.moved(Math.round(value))
    }
}
