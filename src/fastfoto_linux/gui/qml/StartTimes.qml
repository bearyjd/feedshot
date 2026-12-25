import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

// How long the scanner took the last time, step by step: it shows which step is the slow one.
ColumnLayout {
    id: panel

    readonly property var times: bridge.startTimes
    readonly property bool measured: Object.values(times).some(text => text !== "")
    spacing: Kirigami.Units.smallSpacing

    function shown(seconds) {
        return seconds === "" ? qsTr("Not measured") : qsTr("%1 s").arg(seconds);
    }

    Kirigami.Heading {
        text: qsTr("How long the last start took")
        level: 2
        textFormat: Text.PlainText
    }
    QQC2.Label {
        objectName: "startTimesEmpty"
        Layout.fillWidth: true
        visible: !panel.measured
        text: qsTr("Nothing has been measured since Feedshot was opened.")
        textFormat: Text.PlainText
        wrapMode: Text.WordWrap
    }
    Kirigami.FormLayout {
        Layout.fillWidth: true
        visible: panel.measured

        QQC2.Label {
            objectName: "wakeTime"
            Kirigami.FormData.label: qsTr("Waking the scanner:")
            text: panel.shown(panel.times.wake)
            textFormat: Text.PlainText
        }
        QQC2.Label {
            objectName: "checkTime"
            Kirigami.FormData.label: qsTr("Checking that it answers:")
            text: panel.shown(panel.times.check)
            textFormat: Text.PlainText
        }
        QQC2.Label {
            objectName: "connectTime"
            Kirigami.FormData.label: qsTr("Connecting for the scan:")
            text: panel.shown(panel.times.connect)
            textFormat: Text.PlainText
        }
        QQC2.Label {
            objectName: "firstPageTime"
            Kirigami.FormData.label: qsTr("First page:")
            text: panel.shown(panel.times.firstPage)
            textFormat: Text.PlainText
        }
    }
}
