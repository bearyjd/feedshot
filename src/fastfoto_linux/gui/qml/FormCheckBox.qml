import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2

// A check box whose text wraps in a narrow window. The caller passes the translated text.
QQC2.CheckBox {
    id: control

    Layout.fillWidth: true
    Layout.minimumWidth: 0
    Accessible.name: text

    contentItem: QQC2.Label {
        leftPadding: control.indicator.width + control.spacing
        text: control.text
        textFormat: Text.PlainText
        wrapMode: Text.WordWrap
        verticalAlignment: Text.AlignVCenter
        opacity: control.enabled ? 1 : 0.5
    }
}
