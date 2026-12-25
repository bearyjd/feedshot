import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

// The side panel while the pages are looked at: the name of each PDF, then, on request, how the
// page and the document are made. It is in the place of the scan form, so nothing else moves.
QQC2.ScrollView {
    id: panel

    objectName: "reviewPanel"

    // The page selected in the strip (a row of the review's model).
    property var item: ({})
    property bool optionsShown: false
    property int editingPart: 0
    property string editedName: ""
    property bool nameValid: true

    // Enter in a name: what the large button below does.
    signal primaryRequested()

    contentWidth: availableWidth

    function commitName(number, name) {
        editingPart = 0;
        nameValid = bridge.review.setPartName(number, name);
        return nameValid;
    }

    function commitPendingName() {
        return editingPart ? commitName(editingPart, editedName) : nameValid;
    }

    ColumnLayout {
        width: panel.availableWidth
        spacing: Kirigami.Units.smallSpacing

        Repeater {
            id: names
            objectName: "reviewPartNames"
            model: bridge.review.parts
            delegate: ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                QQC2.Label {
                    Layout.fillWidth: true
                    text: names.count > 1 ? qsTr("Name of PDF %1 (pages: %2):").arg(modelData.number).arg(modelData.pages) : qsTr("Name:")
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                }
                QQC2.TextField {
                    objectName: "reviewPartName"
                    Layout.fillWidth: true
                    text: modelData.name
                    placeholderText: qsTr("Document name")
                    Accessible.name: qsTr("Document name")
                    onActiveFocusChanged: {
                        if (activeFocus) {
                            panel.editingPart = modelData.number;
                            panel.editedName = text;
                        }
                    }
                    onTextEdited: panel.editedName = text
                    onEditingFinished: panel.commitName(modelData.number, text)
                    Keys.onPressed: event => {
                        if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && !event.isAutoRepeat) {
                            event.accepted = true;
                            panel.primaryRequested();
                        }
                    }
                }
            }
        }

        QQC2.Label {
            objectName: "reviewSummary"
            Layout.fillWidth: true
            text: bridge.review.summary
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
        }

        QQC2.Button {
            objectName: "reviewOptionsButton"
            Layout.fillWidth: true
            text: panel.optionsShown ? qsTr("Hide page settings") : qsTr("Page settings…")
            icon.name: panel.optionsShown ? "arrow-up" : "configure"
            Accessible.name: text
            onClicked: panel.optionsShown = !panel.optionsShown
        }

        ColumnLayout {
            objectName: "reviewOptions"
            Layout.fillWidth: true
            visible: panel.optionsShown
            spacing: Kirigami.Units.smallSpacing

            QQC2.Label {
                Layout.fillWidth: true
                text: panel.item.number ? qsTr("Page %1 output:").arg(panel.item.number) : qsTr("Page output:")
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }

            QQC2.ComboBox {
                objectName: "reviewColourBox"
                Layout.fillWidth: true
                enabled: !!panel.item.number
                readonly property var colourChoices: [
                    { "text": qsTr("Document setting"), "value": "" },
                    { "text": qsTr("Auto"), "value": "auto" },
                    { "text": qsTr("Colour"), "value": "colour" },
                    { "text": qsTr("Grey"), "value": "grey" },
                    { "text": qsTr("Black and white"), "value": "bw" }
                ]
                model: colourChoices
                textRole: "text"
                valueRole: "value"
                currentIndex: Math.max(0, colourChoices.findIndex(choice => choice.value === (panel.item.colourOverride ?? "")))
                Accessible.name: qsTr("Selected page output")
                onActivated: bridge.review.setColour(panel.item.number, currentValue)
            }

            QQC2.Label {
                objectName: "reviewColourExplanation"
                Layout.fillWidth: true
                text: panel.item.colourText ?? ""
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }

            QQC2.Label {
                Layout.fillWidth: true
                text: qsTr("Paper cleanup of this page:")
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }

            QQC2.ComboBox {
                objectName: "reviewCleanupBox"
                Layout.fillWidth: true
                enabled: !!panel.item.number
                readonly property var cleanupChoices: [
                    { "text": qsTr("Document setting"), "value": "" },
                    { "text": qsTr("Off"), "value": "off" },
                    { "text": qsTr("Light"), "value": "light" },
                    { "text": qsTr("Strong"), "value": "strong" }
                ]
                model: cleanupChoices
                textRole: "text"
                valueRole: "value"
                currentIndex: Math.max(0, cleanupChoices.findIndex(choice => choice.value === (panel.item.cleanupOverride ?? "")))
                Accessible.name: qsTr("Selected page paper cleanup")
                onActivated: bridge.review.setCleanup(panel.item.number, currentValue)
            }

            QQC2.Label {
                objectName: "reviewCleanupExplanation"
                Layout.fillWidth: true
                text: panel.item.cleanupText ?? ""
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }

            Kirigami.Separator {
                Layout.fillWidth: true
            }

            QQC2.Label {
                Layout.fillWidth: true
                text: qsTr("Paper cleanup of the document:")
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }

            QQC2.ComboBox {
                objectName: "reviewDocumentCleanupBox"
                Layout.fillWidth: true
                readonly property var cleanupChoices: [
                    { "text": qsTr("Off"), "value": "off" },
                    { "text": qsTr("Light"), "value": "light" },
                    { "text": qsTr("Strong"), "value": "strong" }
                ]
                model: cleanupChoices
                textRole: "text"
                valueRole: "value"
                currentIndex: Math.max(0, cleanupChoices.findIndex(choice => choice.value === (bridge.review.documentCleanup ?? "off")))
                Accessible.name: qsTr("Paper cleanup for the document")
                onActivated: bridge.review.setDocumentCleanup(currentValue)
            }

            FormCheckBox {
                objectName: "reviewDespeckleBox"
                text: qsTr("Remove specks for the document")
                checked: bridge.review.documentDespeckle ?? false
                onToggled: bridge.review.setDocumentDespeckle(checked)
            }

            QQC2.Label {
                objectName: "reviewDespeckleExplanation"
                Layout.fillWidth: true
                text: panel.item.despeckleText ?? ""
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }
        }
    }
}
