import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import org.kde.kirigami as Kirigami

QQC2.ScrollView {
    id: panel

    objectName: "photosForm"

    // What changes with every batch is always there; the rest opens in place with Change.
    property bool settingsShown: false
    signal primaryRequested()

    function focusName() {
        albumField.forceActiveFocus();
    }

    // The settings in one line, so that nobody opens them just to look.
    readonly property string settingsText: {
        const form = bridge.form;
        const backs = { "auto": qsTr("backs with writing"), "always": qsTr("all backs"), "never": qsTr("no backs") };
        const words = [qsTr("%1 dpi").arg(form.dpi), backs[form.backs] ?? ""];
        if (form.restore) words.push(qsTr("faded colour restored"));
        if (form.redeye) words.push(qsTr("red eyes removed"));
        return words.join(" · ");
    }

    // A setting that stops the scan shows itself.
    readonly property bool settingsWrong: error("output_folder") !== ""
    onSettingsWrongChanged: if (settingsWrong) settingsShown = true
    Component.onCompleted: if (settingsWrong) settingsShown = true

    // The settings can be changed again once the scan is over.
    readonly property bool editable: !bridge.busy

    // Enter in a field does what the large button at the bottom of the side panel does.
    function enter(event) {
        if ((event.key !== Qt.Key_Return && event.key !== Qt.Key_Enter) || event.isAutoRepeat) return;
        event.accepted = true;
        panel.primaryRequested();
    }

    function error(field) {
        const message = bridge.errors[field];
        return message === undefined ? "" : String(message);
    }

    contentWidth: availableWidth

    Kirigami.FormLayout {
        width: panel.availableWidth

        QQC2.TextField {
            id: albumField
            objectName: "albumField"
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("Album:")
            Layout.fillWidth: true
            text: bridge.form.album
            placeholderText: qsTr("Optional, becomes a folder")
            enabled: panel.editable
            Accessible.name: qsTr("Album")
            onTextEdited: bridge.setField("album", text)
            onEditingFinished: if (!bridge.busy) bridge.checkDisk()  // not when a scan that starts disables it
            Keys.onPressed: event => panel.enter(event)
        }

        ErrorLabel {
            objectName: "albumError"
            text: panel.error("album")
        }

        QQC2.Label {
            objectName: "destinationLabel"
            Layout.fillWidth: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.minimumWidth: 0
            visible: bridge.destination !== ""
            text: qsTr("Saved as %1").arg(bridge.destination)
            textFormat: Text.PlainText
            elide: Text.ElideMiddle
            color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
            font: Kirigami.Theme.smallFont
        }

        QQC2.TextField {
            objectName: "dateField"
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("Date:")
            Layout.fillWidth: true
            text: bridge.form.date
            placeholderText: qsTr("1975, 1975-06 or 1970/1979")
            enabled: panel.editable
            Accessible.name: qsTr("Date")
            onTextEdited: bridge.setField("date", text)
            Keys.onPressed: event => panel.enter(event)
        }

        ErrorLabel {
            objectName: "dateError"
            text: panel.error("date")
        }

        QQC2.TextField {
            objectName: "notesField"
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("Notes:")
            Layout.fillWidth: true
            text: bridge.form.notes
            placeholderText: qsTr("Stored in every photo")
            enabled: panel.editable
            Accessible.name: qsTr("Notes")
            onTextEdited: bridge.setField("notes", text)
            Keys.onPressed: event => panel.enter(event)
        }

        RowLayout {
            Layout.fillWidth: true

            QQC2.Label {
                objectName: "photoSettingsLabel"
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredWidth: Kirigami.Units.gridUnit * 9
                text: panel.settingsText
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }

            QQC2.Button {
                objectName: "photoChangeButton"
                text: panel.settingsShown ? qsTr("Done") : qsTr("Change…")
                Accessible.name: panel.settingsShown ? qsTr("Hide the settings") : qsTr("Change the settings")
                onClicked: panel.settingsShown = !panel.settingsShown
            }
        }

        RowLayout {
            visible: panel.settingsShown
            Kirigami.FormData.label: qsTr("Save photos in:")
            Layout.fillWidth: true

            QQC2.TextField {
                objectName: "folderField"
                Layout.fillWidth: true
                implicitWidth: Kirigami.Units.gridUnit * 10
                text: bridge.form.output_folder
                placeholderText: qsTr("Choose a folder")
                enabled: panel.editable
                Accessible.name: qsTr("Save photos in")
                onTextEdited: bridge.setField("output_folder", text)
                onEditingFinished: if (!bridge.busy) bridge.checkDisk()  // not when a scan that starts disables it
            }

            QQC2.Button {
                objectName: "chooseFolderButton"
                icon.name: "folder-open"
                text: qsTr("Choose…")
                enabled: panel.editable
                Accessible.name: qsTr("Choose…")
                onClicked: folderDialog.open()
            }
        }

        ErrorLabel {
            objectName: "folderError"
            visible: panel.settingsShown && (bridge.form.output_folder !== "" && text !== "")
            text: panel.error("output_folder")
        }

        Item {
            visible: panel.settingsShown
            Kirigami.FormData.isSection: true
            Kirigami.FormData.label: qsTr("Photos in the feeder")
        }

        QQC2.ComboBox {
            objectName: "feedBox"
            visible: panel.settingsShown
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("Loaded:")
            Layout.fillWidth: true
            model: [
                {
                    "text": qsTr("Face up (back first)"),
                    "value": "face-up"
                },
                {
                    "text": qsTr("Face down (front first)"),
                    "value": "face-down"
                }
            ]
            textRole: "text"
            valueRole: "value"
            currentIndex: Math.max(0, indexOfValue(bridge.form.loaded))
            enabled: panel.editable
            Accessible.name: qsTr("Loaded")
            onActivated: bridge.setField("loaded", currentValue)
        }

        QQC2.ComboBox {
            objectName: "backsBox"
            visible: panel.settingsShown
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("Keep backs:")
            Layout.fillWidth: true
            model: [
                {
                    "text": qsTr("Only with writing"),
                    "value": "auto"
                },
                {
                    "text": qsTr("All"),
                    "value": "always"
                },
                {
                    "text": qsTr("None"),
                    "value": "never"
                }
            ]
            textRole: "text"
            valueRole: "value"
            currentIndex: Math.max(0, indexOfValue(bridge.form.backs))
            enabled: panel.editable
            Accessible.name: qsTr("Keep backs")
            onActivated: bridge.setField("backs", currentValue)
        }

        QQC2.ComboBox {
            objectName: "dpiBox"
            visible: panel.settingsShown
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("Resolution:")
            Layout.fillWidth: true
            model: bridge.dpiChoices
            displayText: qsTr("%1 dpi").arg(currentText)
            currentIndex: Math.max(0, bridge.dpiChoices.indexOf(bridge.form.dpi))
            enabled: panel.editable
            Accessible.name: qsTr("Resolution")
            onActivated: bridge.setField("dpi", currentValue)
        }

        QQC2.ComboBox {
            objectName: "presetBox"
            visible: panel.settingsShown
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("File size:")
            Layout.fillWidth: true
            readonly property var presetChoices: [
                {
                    "text": qsTr("Standard"),
                    "value": ""
                },
                {
                    "text": qsTr("High quality"),
                    "value": "high-quality"
                },
                {
                    "text": qsTr("Small"),
                    "value": "small"
                },
                {
                    "text": qsTr("Lossless (PNG)"),
                    "value": "lossless"
                }
            ]
            model: presetChoices
            textRole: "text"
            valueRole: "value"
            currentIndex: Math.max(0, presetChoices.findIndex(choice => choice.value === bridge.form.preset))
            enabled: panel.editable
            Accessible.name: qsTr("File size")
            onActivated: bridge.setField("preset", currentValue)
        }

        QQC2.Label {
            objectName: "presetHint"
            visible: panel.settingsShown
            Layout.fillWidth: true
            text: qsTr("Small shrinks photos to 2048 pixels; Lossless saves large PNG files.")
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
        }

        Item {
            visible: panel.settingsShown
            Kirigami.FormData.isSection: true
            Kirigami.FormData.label: qsTr("Improve each photo")
        }

        FormCheckBox {
            objectName: "orientBox"
            visible: panel.settingsShown
            text: qsTr("Turn upright by faces")
            checked: bridge.form.orient
            enabled: panel.editable
            onToggled: bridge.setField("orient", checked)
        }

        FormCheckBox {
            objectName: "restoreBox"
            visible: panel.settingsShown
            text: qsTr("Restore faded colour")
            checked: bridge.form.restore
            enabled: panel.editable
            onToggled: bridge.setField("restore", checked)
        }

        FormCheckBox {
            objectName: "redeyeBox"
            visible: panel.settingsShown
            text: qsTr("Remove red eyes (experimental)")
            checked: bridge.form.redeye
            enabled: panel.editable
            onToggled: bridge.setField("redeye", checked)
        }

        QQC2.Label {
            objectName: "redeyeWarning"
            visible: panel.settingsShown
            Layout.fillWidth: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.minimumWidth: 0
            text: qsTr("Experimental: about 1 fix in 6 is visibly wrong, so it is off by default.")
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
            font: Kirigami.Theme.smallFont
        }

        FormCheckBox {
            objectName: "keepOriginalBox"
            visible: panel.settingsShown
            text: qsTr("Keep the plain original too")
            checked: bridge.form.keep_original
            enabled: panel.editable
            onToggled: bridge.setField("keep_original", checked)
        }
        QQC2.Label {
            visible: panel.settingsShown
            Layout.fillWidth: true
            text: qsTr("Keep the cropped, upright JPEG for later edits. This is not an untouched scanner master.")
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
        }
    }

    FolderDialog {
        id: folderDialog

        title: qsTr("Choose the folder for the photos")
        onAccepted: bridge.setOutputFolderUrl(selectedFolder)
    }
}
