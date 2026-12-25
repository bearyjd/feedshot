import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import org.kde.kirigami as Kirigami

// The Documents settings: where the PDF goes, what it is called, how it is scanned. The folder
// is the one of Photos mode (the bridge keeps one value for both); the rest is Documents' own.
QQC2.ScrollView {
    id: panel

    objectName: "documentsForm"

    // What changes with every scan is always there; the rest opens in place with Change.
    property bool settingsShown: false
    signal primaryRequested()

    function focusName() {
        nameField.forceActiveFocus();
    }

    // The settings in one line, so that nobody opens them just to look.
    readonly property string settingsText: {
        const form = bridge.documents.form;
        const colours = { "auto": qsTr("Auto colour"), "colour": qsTr("Colour"), "grey": qsTr("Grey"), "bw": qsTr("Black and white") };
        const words = [colours[form.colour] ?? "", qsTr("%1 dpi").arg(form.dpi), form.both_sides ? qsTr("both sides") : qsTr("one side")];
        if (bridge.documents.searchableChecked) words.push(qsTr("searchable"));
        return words.join(" · ");
    }

    // A setting that stops the scan shows itself.
    readonly property bool settingsWrong: error("output_folder") !== "" || error("langs") !== ""
    onSettingsWrongChanged: if (settingsWrong) settingsShown = true
    Component.onCompleted: if (settingsWrong) settingsShown = true

    // The settings can be changed again once the scan is over.
    readonly property bool editable: !bridge.busy && !bridge.documents.languages.busy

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

    // Every text that wraps needs a preferred width. Without one FormLayout counts the whole
    // unwrapped line, falls back to one column and pushes the controls out of the pane, where they
    // are clipped.
    Kirigami.FormLayout {
        width: panel.availableWidth

        QQC2.TextField {
            id: nameField
            objectName: "docNameField"
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("Name:")
            Layout.fillWidth: true
            text: bridge.documents.form.name
            placeholderText: qsTr("Document")
            enabled: panel.editable
            Accessible.name: qsTr("Name")
            onTextEdited: bridge.setDocumentField("name", text)
            Keys.onPressed: event => panel.enter(event)
        }

        ErrorLabel {
            objectName: "docNameError"
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.minimumWidth: 0
            text: panel.error("name")
        }

        QQC2.Label {
            objectName: "docDestinationLabel"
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

        RowLayout {
            Layout.fillWidth: true

            QQC2.Label {
                objectName: "docSettingsLabel"
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredWidth: Kirigami.Units.gridUnit * 9
                text: panel.settingsText
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }

            QQC2.Button {
                objectName: "docChangeButton"
                text: panel.settingsShown ? qsTr("Done") : qsTr("Change…")
                Accessible.name: panel.settingsShown ? qsTr("Hide the settings") : qsTr("Change the settings")
                onClicked: panel.settingsShown = !panel.settingsShown
            }
        }

        FormCheckBox {
            objectName: "docAutoSaveBox"
            visible: panel.settingsShown
            text: qsTr("Save by itself when no page needs checking")
            checked: bridge.documents.form.auto_save ?? true
            enabled: panel.editable
            onToggled: bridge.setDocumentField("auto_save", checked)
        }

        RowLayout {
            visible: panel.settingsShown
            Kirigami.FormData.label: qsTr("Save documents in:")
            Layout.fillWidth: true

            QQC2.TextField {
                objectName: "docFolderField"
                Layout.fillWidth: true
                implicitWidth: Kirigami.Units.gridUnit * 10
                text: bridge.form.output_folder
                placeholderText: qsTr("Choose a folder")
                enabled: panel.editable
                Accessible.name: qsTr("Save documents in")
                onTextEdited: bridge.setField("output_folder", text)
                onEditingFinished: if (!bridge.busy) bridge.checkDisk()  // not when a scan that starts disables it
            }

            QQC2.Button {
                objectName: "docChooseFolderButton"
                icon.name: "folder-open"
                text: qsTr("Choose…")
                enabled: panel.editable
                Accessible.name: qsTr("Choose…")
                onClicked: folderDialog.open()
            }
        }

        ErrorLabel {
            objectName: "docFolderError"
            visible: panel.settingsShown && (bridge.form.output_folder !== "" && text !== "")
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.minimumWidth: 0
            text: panel.error("output_folder")
        }

        Item {
            visible: panel.settingsShown
            Kirigami.FormData.isSection: true
            Kirigami.FormData.label: qsTr("Scanning")
        }

        QQC2.ComboBox {
            objectName: "docColourBox"
            visible: panel.settingsShown
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("Colour:")
            Layout.fillWidth: true
            readonly property var colourChoices: [
                {
                    "text": qsTr("Auto"),
                    "value": "auto"
                },
                {
                    "text": qsTr("Colour"),
                    "value": "colour"
                },
                {
                    "text": qsTr("Grey"),
                    "value": "grey"
                },
                {
                    "text": qsTr("Black and white"),
                    "value": "bw"
                }
            ]
            model: colourChoices
            textRole: "text"
            valueRole: "value"
            currentIndex: Math.max(0, colourChoices.findIndex(choice => choice.value === bridge.documents.form.colour))
            enabled: panel.editable
            Accessible.name: qsTr("Colour")
            onActivated: bridge.setDocumentField("colour", currentValue)
        }

        QQC2.ComboBox {
            objectName: "docCleanupBox"
            visible: panel.settingsShown
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("Paper cleanup:")
            Layout.fillWidth: true
            readonly property var cleanupChoices: [
                {
                    "text": qsTr("Off"),
                    "value": "off"
                },
                {
                    "text": qsTr("Light"),
                    "value": "light"
                },
                {
                    "text": qsTr("Strong"),
                    "value": "strong"
                }
            ]
            model: cleanupChoices
            textRole: "text"
            valueRole: "value"
            currentIndex: Math.max(0, cleanupChoices.findIndex(choice => choice.value === bridge.documents.form.cleanup))
            enabled: panel.editable
            Accessible.name: qsTr("Paper cleanup")
            onActivated: bridge.setDocumentField("cleanup", currentValue)
        }

        QQC2.Label {
            objectName: "docCleanupHint"
            visible: panel.settingsShown
            Layout.fillWidth: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.minimumWidth: 0
            text: qsTr("Off by default. Light and Strong lighten paper tone of grey and colour pages; black-and-white pages are not changed by paper cleanup. Check it in the preview.")
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
        }

        QQC2.ComboBox {
            objectName: "docPresetBox"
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
                    "text": qsTr("Lossless"),
                    "value": "lossless"
                }
            ]
            model: presetChoices
            textRole: "text"
            valueRole: "value"
            currentIndex: Math.max(0, presetChoices.findIndex(choice => choice.value === bridge.documents.form.preset))
            enabled: panel.editable
            Accessible.name: qsTr("File size")
            onActivated: bridge.setDocumentField("preset", currentValue)
        }

        QQC2.Label {
            objectName: "docPresetHint"
            visible: panel.settingsShown
            Layout.fillWidth: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.minimumWidth: 0
            text: qsTr("Small stores pages at 200 dpi at most; Lossless makes a large PDF.")
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            font: Kirigami.Theme.smallFont
        }

        FormCheckBox {
            objectName: "docDespeckleBox"
            visible: panel.settingsShown
            text: qsTr("Remove specks (black and white pages)")
            checked: bridge.documents.form.despeckle ?? false
            enabled: panel.editable
            onToggled: bridge.setDocumentField("despeckle", checked)
        }

        QQC2.Label {
            objectName: "docDespeckleHint"
            visible: panel.settingsShown
            Layout.fillWidth: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.minimumWidth: 0
            text: qsTr("Remove specks deletes tiny isolated dots from black-and-white pages; dots near text are kept.")
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
        }

        FormCheckBox {
            objectName: "docDeskewBox"
            visible: panel.settingsShown
            text: qsTr("Straighten tilted pages")
            checked: bridge.documents.form.deskew ?? false
            enabled: panel.editable
            onToggled: bridge.setDocumentField("deskew", checked)
        }

        QQC2.Label {
            objectName: "docDeskewHint"
            visible: panel.settingsShown
            Layout.fillWidth: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.minimumWidth: 0
            text: qsTr("Measures each new scan's page tilt (0.3 to 10 degrees) and straightens it; you can undo it per page in the review. Pages opened again are never measured.")
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
        }

        QQC2.ComboBox {
            objectName: "docDpiBox"
            visible: panel.settingsShown
            implicitWidth: Kirigami.Units.gridUnit * 16
            Kirigami.FormData.label: qsTr("Resolution:")
            Layout.fillWidth: true
            model: bridge.documents.dpiChoices
            displayText: qsTr("%1 dpi").arg(currentText)
            currentIndex: Math.max(0, bridge.documents.dpiChoices.indexOf(bridge.documents.form.dpi))
            enabled: panel.editable
            Accessible.name: qsTr("Resolution")
            onActivated: bridge.setDocumentField("dpi", currentValue)
        }

        FormCheckBox {
            objectName: "docBothSidesBox"
            visible: panel.settingsShown
            text: qsTr("Both sides (drop blank pages)")
            checked: bridge.documents.form.both_sides
            enabled: panel.editable
            onToggled: bridge.setDocumentField("both_sides", checked)
        }

        // A detail of "Both sides": set in and smaller, so that it is not read as a second main choice.
        RowLayout {
            visible: panel.settingsShown
            Item {
                implicitWidth: Kirigami.Units.gridUnit
            }

            FormCheckBox {
                objectName: "docKeepBlankBox"
                text: qsTr("Keep blank pages")
                checked: bridge.documents.form.keep_blank
                enabled: panel.editable
                onToggled: bridge.setDocumentField("keep_blank", checked)
            }
        }

        Item {
            visible: panel.settingsShown
            Kirigami.FormData.isSection: true
            Kirigami.FormData.label: qsTr("Searchable text")
        }

        FormCheckBox {
            objectName: "docSearchableBox"
            visible: panel.settingsShown
            text: qsTr("Searchable text")
            checked: bridge.documents.searchableChecked
            enabled: panel.editable && bridge.documents.ocrAvailable
            onToggled: bridge.setDocumentField("searchable", checked)
        }

        QQC2.Label {
            objectName: "docOcrHint"
            visible: panel.settingsShown && (bridge.documents.ocrHint !== "")
            Layout.fillWidth: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.minimumWidth: 0
            text: bridge.documents.ocrHint
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
            font: Kirigami.Theme.smallFont
        }

        OcrLanguagePicker {
            visible: panel.settingsShown
            Kirigami.FormData.label: qsTr("Text languages:")
            Layout.fillWidth: true
            editable: panel.editable
        }

        ErrorLabel {
            objectName: "docLangsError"
            visible: panel.settingsShown
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.minimumWidth: 0
            text: panel.error("langs")
        }
    }

    FolderDialog {
        id: folderDialog

        title: qsTr("Choose the folder for the documents")
        onAccepted: bridge.setOutputFolderUrl(selectedFolder)
    }
}
