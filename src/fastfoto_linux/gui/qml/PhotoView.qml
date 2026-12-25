import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

// The photo selected in the strip, large, with what can be done to it above it.
ColumnLayout {
    id: view

    objectName: "photoView"

    // The photo selected in the strip (a row of the photos model) and which row that is.
    property var item: ({})
    property int row: -1
    property bool showEnhanced: false
    readonly property bool any: !!item.title

    spacing: Kirigami.Units.smallSpacing

    Kirigami.Heading {
        objectName: "photosHeading"
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        level: 3
        text: bridge.photosHeading
        textFormat: Text.PlainText
        elide: Text.ElideRight

        QQC2.ToolTip.text: text
        QQC2.ToolTip.visible: tipHover.hovered && truncated
        QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
        HoverHandler { id: tipHover }
    }

    // The actions wrap onto further lines when the window is narrow.
    Flow {
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        spacing: Kirigami.Units.smallSpacing

        QQC2.Button {
            objectName: "editPhotoButton"
            visible: view.any
            text: qsTr("Edit photo")
            icon.name: "document-edit"
            enabled: !!view.item.canReviewRedEyes && !bridge.photoEdit.busy
            Accessible.name: qsTr("Edit photo")
            Accessible.description: (view.item.title ?? "") + ". " + (view.item.reviewRedEyesReason ?? "")
            onClicked: bridge.photoEdit.openPhoto(view.row)
        }

        QQC2.Switch {
            objectName: "enhancedSwitch"
            text: qsTr("Show enhanced copies")
            checked: view.showEnhanced
            Accessible.name: qsTr("Show enhanced copies")
            onToggled: view.showEnhanced = checked
        }

        QQC2.Button {
            objectName: "openFolderButton"
            text: qsTr("Open folder")
            icon.name: "document-open-folder"
            enabled: bridge.outputUrl !== ""
            Accessible.name: qsTr("Open folder")
            onClicked: Qt.openUrlExternally(bridge.outputUrl)
        }

        QQC2.Button {
            objectName: "openSavedPhotoEditButton"
            text: qsTr("Open saved photo edit")
            enabled: !bridge.busy && !bridge.photoEdit.active
            Accessible.name: qsTr("Open saved photo edit")
            onClicked: savedPhotoDialog.open()
        }
    }

    // Why this one cannot be edited, or was saved whole.
    QQC2.Label {
        objectName: "photoReason"
        Layout.fillWidth: true
        visible: text !== ""
        text: view.item.unprocessed ? qsTr("Not processed: %1").arg(view.item.reason) : (view.any ? (view.item.reviewRedEyesReason ?? "") : "")
        textFormat: Text.PlainText
        wrapMode: Text.WordWrap
    }

    Item {
        Layout.fillWidth: true
        Layout.fillHeight: true

        RowLayout {
            anchors.fill: parent
            visible: view.any
            spacing: Kirigami.Units.largeSpacing

            Image {
                objectName: "photoLargeImage"
                Layout.fillWidth: true
                Layout.fillHeight: true
                source: view.any ? (view.showEnhanced && view.item.hasEnhanced ? view.item.enhancedUrl : view.item.frontUrl) : ""
                sourceSize.width: 1600
                sourceSize.height: 1600
                asynchronous: true
                fillMode: Image.PreserveAspectFit
                Accessible.role: Accessible.Graphic
                Accessible.name: view.item.title ?? ""
            }

            ColumnLayout {
                Layout.preferredWidth: parent.width / 3
                Layout.maximumWidth: parent.width / 3
                Layout.fillHeight: true
                visible: !!view.item.hasBack

                Image {
                    objectName: "photoLargeBack"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    source: view.item.hasBack ? view.item.backUrl : ""
                    sourceSize.width: 1000
                    sourceSize.height: 1000
                    asynchronous: true
                    fillMode: Image.PreserveAspectFit
                }
                QQC2.Label {
                    Layout.alignment: Qt.AlignHCenter
                    text: qsTr("back")
                    textFormat: Text.PlainText
                    color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
                }
            }
        }

        Kirigami.PlaceholderMessage {
            objectName: "emptyPlaceholder"
            anchors.centerIn: parent
            width: parent.width - Kirigami.Units.gridUnit * 4
            visible: !view.any
            icon.name: "view-preview"
            text: qsTr("No photos yet")
            explanation: qsTr("Load photos in the feeder, check the settings and press Scan. Each photo appears here as it is saved.")
        }
    }

    FileDialog {
        id: savedPhotoDialog
        title: qsTr("Open saved photo edit")
        fileMode: FileDialog.OpenFile
        nameFilters: [qsTr("Photo edit recipes (*.json)")]
        onAccepted: bridge.photoEdit.openSavedEdit(selectedFile)
    }
}
