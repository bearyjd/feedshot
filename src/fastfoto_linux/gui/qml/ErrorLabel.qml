import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

// An error message below the control it is about; hidden while there is none.
QQC2.Label {
    Layout.fillWidth: true
    visible: text !== ""
    textFormat: Text.PlainText
    wrapMode: Text.WordWrap
    color: Qt.tint(Kirigami.Theme.negativeTextColor, Qt.alpha(Kirigami.Theme.textColor, 0.3))
}
