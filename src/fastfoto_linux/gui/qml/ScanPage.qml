import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

// The one screen of the app, from the scan to the saved file. Its parts keep their places in every
// step: a strip of pages or photos on the left, the selected one large in the middle, and the side
// panel on the right, whose large button at the bottom always does the next step.
Kirigami.Page {
    id: page

    objectName: "scanPage"
    title: documents ? qsTr("Scan documents") : qsTr("Scan photos")
    padding: Kirigami.Units.largeSpacing
    globalToolBarStyle: Kirigami.ApplicationHeaderStyle.None
    signal settingsRequested()

    // The large view keeps most of a small window: the columns beside it get narrower.
    readonly property bool narrow: width < Kirigami.Units.gridUnit * 52
    readonly property bool documents: bridge.mode === "documents"
    readonly property bool reviewing: bridge.review.active
    readonly property bool finished: bridge.state === "done"
    readonly property bool running: bridge.running
    readonly property var selectedPage: reviewStrip.selectedItem

    function messageType(kind) {
        switch (kind) {
        case "positive":
            return Kirigami.MessageType.Positive;
        case "warning":
            return Kirigami.MessageType.Warning;
        default:
            return Kirigami.MessageType.Information;
        }
    }

    // What the large button does now, for Enter in a name or in the strip.
    function primary() {
        if (reviewing) saveReview();
        else if (bridge.canScan) bridge.startScan();
    }

    function saveReview() {
        if (commitPendingName() && bridge.review.canSave) bridge.review.save();
    }

    function backReview() {
        if (commitPendingName()) bridge.review.back();
    }

    function commitPendingName() {
        return !reviewing || reviewPanel.commitPendingName();
    }

    // The keyboard goes where the next step is: the pages when they need a look, else the button.
    // It never leaves a field that is being typed in, or the pages that are being looked at.
    function placeFocus() {
        const typing = page.Window.activeFocusItem?.cursorPosition !== undefined;
        if (reviewing) reviewStrip.focusPages();
        else if (finished && scanButton.enabled && !reviewStrip.hasFocus && !typing) scanButton.forceActiveFocus();
    }
    onReviewingChanged: Qt.callLater(placeFocus)
    onFinishedChanged: Qt.callLater(placeFocus)
    // A scan needs the settings no more: folded away, they leave room for its files.
    onRunningChanged: if (running) {
        documentForm.settingsShown = false;
        photoForm.settingsShown = false;
    }
    Component.onCompleted: documents ? documentForm.focusName() : photoForm.focusName()

    Shortcut {
        sequence: "Ctrl+S"
        enabled: page.reviewing && bridge.review.canSave
        onActivated: page.saveReview()
    }

    FolderDialog {
        id: pastScanDialog
        objectName: "pastScanDialog"
        title: qsTr("Open a past scan")
        currentFolder: bridge.review.rawRootUrl
        onAccepted: bridge.review.openFolder(selectedFolder)
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Kirigami.Units.largeSpacing

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            ModeSwitch {}

            Item {
                Layout.fillWidth: true
            }

            Kirigami.Chip {
                objectName: "scannerChip"
                Accessible.description: bridge.scannerText
                text: bridge.state === "checking" ? qsTr("Looking for the scanner…") : (bridge.scannerOk ? qsTr("Scanner found") : qsTr("No scanner"))
                icon.name: bridge.scannerOk ? "emblem-ok-symbolic" : "dialog-warning-symbolic"
                closable: false
                checkable: false
                enabled: true
            }

            QQC2.ToolButton {
                objectName: "checkAgainButton"
                text: qsTr("Check again")
                icon.name: "view-refresh"
                display: bridge.scannerOk ? QQC2.AbstractButton.IconOnly : QQC2.AbstractButton.TextBesideIcon
                enabled: bridge.canCheck
                Accessible.name: qsTr("Check again")
                QQC2.ToolTip.text: qsTr("Look for the scanner again")
                QQC2.ToolTip.visible: hovered
                onClicked: bridge.checkScanner()
            }

            QQC2.ToolButton {
                objectName: "openPastScanButton"
                visible: page.documents
                text: qsTr("Open a past scan…")
                icon.name: "document-open-recent"
                display: page.narrow ? QQC2.AbstractButton.IconOnly : QQC2.AbstractButton.TextBesideIcon
                enabled: !bridge.busy && !bridge.documents.languages.busy
                Accessible.name: qsTr("Open a past scan…")
                QQC2.ToolTip.text: qsTr("Open a past scan…")
                QQC2.ToolTip.visible: hovered && display === QQC2.AbstractButton.IconOnly
                onClicked: pastScanDialog.open()
            }

            QQC2.ToolButton {
                objectName: "scannerSettingsButton"
                icon.name: "configure"
                Accessible.name: qsTr("Scanner settings")
                QQC2.ToolTip.text: qsTr("Scanner settings")
                QQC2.ToolTip.visible: hovered
                onClicked: page.settingsRequested()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Kirigami.Units.largeSpacing

            // -- left: the pages or the photos
            Item {
                Layout.preferredWidth: Kirigami.Units.gridUnit * (page.narrow ? 6.5 : 9)
                Layout.fillHeight: true

                ReviewStrip {
                    id: reviewStrip
                    anchors.fill: parent
                    visible: bridge.review.shown
                    onPrimaryRequested: page.primary()
                }

                PhotoStrip {
                    id: photoStrip
                    anchors.fill: parent
                    visible: !page.documents
                    showEnhanced: photoView.showEnhanced
                    onPrimaryRequested: page.primary()
                }
            }

            Kirigami.Separator {
                Layout.fillHeight: true
            }

            // -- middle: the selected one, large
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                spacing: Kirigami.Units.smallSpacing

                Kirigami.InlineMessage {
                    objectName: "errorBanner"
                    Accessible.name: qsTr("Error")
                    Accessible.description: bridge.bannerKind === "error" ? bridge.bannerText : ""
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Error
                    visible: bridge.bannerKind === "error"
                    // InlineMessage has no textFormat: the bridge hands it escaped text.
                    text: bridge.bannerKind === "error" ? bridge.bannerHtml : ""
                }

                Kirigami.InlineMessage {
                    objectName: "keptBanner"
                    Accessible.name: qsTr("Pages kept")
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Information
                    visible: bridge.canProcessKept
                    text: bridge.keptHtml
                }

                RowLayout {
                    Layout.fillWidth: true
                    visible: bridge.canProcessKept
                    spacing: Kirigami.Units.largeSpacing

                    // A button has no textFormat, so its text stays static; the folder, which the
                    // user named, is a plain-text label beside it.
                    QQC2.Button {
                        objectName: "processKeptButton"
                        enabled: bridge.canProcessKept
                        icon.name: "system-run"
                        text: bridge.processKeptText
                        Accessible.name: qsTr("Process them now")
                        Accessible.description: qsTr("into %1").arg(bridge.processKeptFolder)
                        onClicked: bridge.processKept()
                    }

                    QQC2.Label {
                        objectName: "processKeptFolder"
                        Layout.fillWidth: true
                        text: qsTr("into %1").arg(bridge.processKeptFolder)
                        textFormat: Text.PlainText
                        elide: Text.ElideMiddle
                        color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
                    }
                }

                Kirigami.InlineMessage {
                    objectName: "resultBanner"
                    Accessible.name: qsTr("Result")
                    Accessible.description: visible ? bridge.bannerText : ""
                    Layout.fillWidth: true
                    type: page.messageType(bridge.bannerKind)
                    visible: bridge.bannerText !== "" && bridge.bannerKind !== "error" && !bridge.canProcessKept
                    text: visible ? bridge.bannerHtml : ""
                }

                PhotoView {
                    id: photoView
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: !page.documents
                    item: photoStrip.selectedItem
                    row: photoStrip.currentIndex
                }

                PageView {
                    compact: page.narrow
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: bridge.review.shown
                    item: page.selectedPage
                    onMoveRequested: step => reviewStrip.moveSelected(step)
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: page.documents && !bridge.review.shown

                    Kirigami.PlaceholderMessage {
                        objectName: "documentsPlaceholder"
                        anchors.centerIn: parent
                        width: parent.width - Kirigami.Units.gridUnit * 4
                        visible: page.documents && !bridge.review.shown
                        icon.name: "x-office-document"
                        text: bridge.running ? qsTr("The pages appear here when the scan is done") : bridge.documents.count > 0 ? qsTr("Ready for the next document") : qsTr("No documents yet")
                        explanation: bridge.running ? "" : qsTr("Load the pages in the feeder, check the settings and press Scan. The pages appear here.")
                    }
                }
            }

            Kirigami.Separator {
                Layout.fillHeight: true
            }

            // -- right: the name, the settings and the next step
            ColumnLayout {
                Layout.preferredWidth: Kirigami.Units.gridUnit * (page.narrow ? 15 : 18)
                Layout.maximumWidth: Kirigami.Units.gridUnit * (page.narrow ? 15 : 18)
                Layout.fillHeight: true
                spacing: Kirigami.Units.smallSpacing

                FormPanel {
                    id: photoForm
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: !page.documents
                    onPrimaryRequested: page.primary()
                }

                DocumentFormPanel {
                    id: documentForm
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    // Only as high as it needs to be when the finished PDFs are listed below it.
                    Layout.maximumHeight: settingsShown || !documentList.visible ? Number.POSITIVE_INFINITY : contentHeight + Kirigami.Units.smallSpacing
                    visible: page.documents && !page.reviewing
                    onPrimaryRequested: page.primary()
                }

                DocumentsView {
                    id: documentList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: page.documents && !page.reviewing && bridge.documents.count > 0 && !documentForm.settingsShown
                }

                ReviewPanel {
                    id: reviewPanel
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: page.reviewing
                    item: page.selectedPage
                    onPrimaryRequested: page.primary()
                }

                Kirigami.Separator {
                    Layout.fillWidth: true
                }

                QQC2.Label {
                    objectName: "scannerDetail"
                    Layout.fillWidth: true
                    visible: !bridge.scannerOk && bridge.state !== "checking" && bridge.state !== "idle"
                    text: bridge.scannerText
                    textFormat: Text.PlainText
                    wrapMode: Text.WordWrap
                    maximumLineCount: 8 // the end of a message says what to do: never cut it
                    color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
                }

                QQC2.Label {
                    objectName: "scanBlocker"
                    Layout.fillWidth: true
                    visible: text !== ""
                    text: bridge.whyNotScan
                    textFormat: Text.PlainText
                    wrapMode: Text.WordWrap
                    maximumLineCount: 4
                    elide: Text.ElideRight
                    color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
                }

                QQC2.Label {
                    objectName: "photosLoadHint"
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    visible: bridge.mode === "photos" && !bridge.busy
                    text: qsTr("Load photos face up, top edge first")
                    textFormat: Text.PlainText
                    wrapMode: Text.WordWrap
                    color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
                    font: Kirigami.Theme.smallFont
                }

                QQC2.Label {
                    objectName: "documentsLoadHint"
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    visible: bridge.mode === "documents" && !bridge.busy && !bridge.review.active
                    text: qsTr("Load pages face down, top edge first")
                    textFormat: Text.PlainText
                    wrapMode: Text.WordWrap
                    color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
                    font: Kirigami.Theme.smallFont
                }

                RowLayout {
                    Layout.fillWidth: true
                    visible: bridge.busy

                    QQC2.BusyIndicator {
                        objectName: "busyIndicator"
                        Accessible.name: qsTr("Working")
                        running: bridge.busy
                        visible: bridge.busy
                        implicitHeight: Kirigami.Units.iconSizes.medium
                        implicitWidth: Kirigami.Units.iconSizes.medium
                    }

                    QQC2.Label {
                        objectName: "progressLabel"
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        visible: bridge.progressText !== ""
                        text: bridge.progressText
                        textFormat: Text.PlainText
                        wrapMode: Text.WordWrap
                        maximumLineCount: 3
                        elide: Text.ElideRight

                        QQC2.ToolTip.text: text
                        QQC2.ToolTip.visible: tipHover.hovered && truncated
                        QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                        HoverHandler { id: tipHover }
                    }
                }

                // The question about the selected page, right above the large button.
                QQC2.Label {
                    objectName: "reviewQuestion"
                    Layout.fillWidth: true
                    visible: page.reviewing && text !== ""
                    text: {
                        const item = page.selectedPage;
                        if (!item.number) return "";
                        if (item.toCheck) return qsTr("Page %1: %2. Keep it?").arg(item.number).arg(item.flagText);
                        if (item.included) return qsTr("Page %1 is kept.").arg(item.number);
                        return item.dropped ? qsTr("Page %1 is blank, so it is left out.").arg(item.number) : qsTr("Page %1 is removed.").arg(item.number);
                    }
                    textFormat: Text.PlainText
                    wrapMode: Text.WordWrap
                    font.bold: page.selectedPage.toCheck ?? false
                }

                RowLayout {
                    Layout.fillWidth: true
                    visible: page.reviewing
                    spacing: Kirigami.Units.smallSpacing

                    QQC2.Button {
                        objectName: "reviewRemoveButton"
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        text: qsTr("Remove")
                        icon.name: "edit-delete-remove"
                        enabled: page.selectedPage.included ?? false
                        Accessible.name: qsTr("Remove")
                        QQC2.ToolTip.text: qsTr("Remove the page from the PDF (Delete)")
                        QQC2.ToolTip.visible: hovered
                        onClicked: bridge.review.remove(page.selectedPage.number)
                    }

                    QQC2.Button {
                        objectName: "reviewKeepButton"
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        text: qsTr("Keep")
                        icon.name: "dialog-ok-apply"
                        enabled: !!page.selectedPage.number && (page.selectedPage.toCheck || !page.selectedPage.included)
                        Accessible.name: qsTr("Keep")
                        QQC2.ToolTip.text: qsTr("Keep the page in the PDF (K)")
                        QQC2.ToolTip.visible: hovered
                        onClicked: bridge.review.keep(page.selectedPage.number)
                    }
                }

                // The next step. Two buttons in one place: only one of them is ever there.
                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Kirigami.Units.gridUnit * 3

                    QQC2.Button {
                        id: scanButton
                        objectName: "scanButton"
                        anchors.fill: parent
                        visible: !page.reviewing
                        text: {
                            // Pressed while the scanner wakes up, the scan starts by itself after.
                            if (bridge.waking) return qsTr("Waking scanner…");
                            switch (bridge.state) {
                            case "scanning":
                                return qsTr("Scanning…");
                            case "processing":
                                return bridge.review.shown ? qsTr("Saving…") : qsTr("Working…");
                            case "cancelling":
                                return qsTr("Cancelling…");
                            case "done":
                                return qsTr("Scan next");
                            default:
                                return qsTr("Scan");
                            }
                        }
                        icon.name: "scanner"
                        highlighted: true
                        font.bold: true
                        font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.2
                        enabled: bridge.canScan
                        // Off for a moment while the picture of a saved page is made.
                        onEnabledChanged: if (enabled) Qt.callLater(page.placeFocus)
                        Accessible.name: text
                        Accessible.description: wakingHint || bridge.whyNotScan
                        readonly property string wakingHint: bridge.waking && enabled ? qsTr("Press now to scan as soon as the scanner is awake") : ""
                        QQC2.ToolTip.text: wakingHint
                        QQC2.ToolTip.visible: hovered && wakingHint !== ""
                        onClicked: bridge.startScan()
                        Keys.onPressed: event => {
                            if ((event.key !== Qt.Key_Return && event.key !== Qt.Key_Enter) || event.isAutoRepeat) return;
                            event.accepted = true;
                            page.primary();
                        }
                    }

                    QQC2.Button {
                        objectName: "reviewSaveButton"
                        anchors.fill: parent
                        visible: page.reviewing
                        text: bridge.review.parts.length > 1 ? qsTr("Save %1 PDFs").arg(bridge.review.parts.length) : qsTr("Save PDF")
                        icon.name: "document-save"
                        highlighted: true
                        font.bold: true
                        font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.2
                        enabled: bridge.review.canSave
                        Accessible.name: text
                        onClicked: page.saveReview()
                        Keys.onPressed: event => {
                            if ((event.key !== Qt.Key_Return && event.key !== Qt.Key_Enter) || event.isAutoRepeat) return;
                            event.accepted = true;
                            page.primary();
                        }
                    }
                }

                // The way out of a step, below it; the room is kept so that nothing moves.
                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: cancelButton.implicitHeight

                    QQC2.Button {
                        id: cancelButton
                        objectName: "cancelButton"
                        anchors.fill: parent
                        flat: true
                        visible: enabled && !page.reviewing
                        text: qsTr("Cancel")
                        icon.name: "dialog-cancel"
                        enabled: bridge.canCancel || bridge.startingScan
                        Accessible.name: qsTr("Cancel")
                        onClicked: bridge.cancel()
                    }

                    QQC2.Button {
                        objectName: "reviewBackButton"
                        anchors.fill: parent
                        flat: true
                        visible: page.reviewing
                        text: qsTr("Close without saving")
                        Accessible.name: qsTr("Close without saving")
                        Accessible.description: qsTr("The scan and your changes are kept. Open a past scan brings them back.")
                        QQC2.ToolTip.text: qsTr("The scan and your changes are kept. Open a past scan brings them back.")
                        QQC2.ToolTip.visible: hovered
                        onClicked: page.backReview()
                    }
                }
            }
        }
    }
}
