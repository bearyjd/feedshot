import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

// The selected page, large, with what can be done to it above it. Its picture is made in the
// background; until it is there the small one of the strip is shown, so a page is never a blank.
Item {
    id: view

    objectName: "reviewPageView"

    // The page selected in the strip (a row of the review's model).
    property var item: ({})
    // In a small window the tools are icons with a tooltip.
    property bool compact: false
    readonly property int toolDisplay: compact ? QQC2.AbstractButton.IconOnly : QQC2.AbstractButton.TextBesideIcon
    readonly property int pageNumber: bridge.review.viewable ? bridge.review.focusNumber : 0
    readonly property int turns: item.turns ?? 0
    readonly property bool outputView: (bridge.review.previewView ?? "source") === "output"
    readonly property bool cleaned: bridge.review.previewCleaned ?? true
    readonly property bool actualView: outputView && (bridge.review.previewActual ?? false)
    readonly property bool ready: bridge.review.previewUrl !== ""
    // The hand crop is drawn on the source view, which is the trimmed page, not turned.
    property bool cropMode: false
    property bool cropRejected: false
    readonly property var cropRect: bridge.review.previewCropRect ?? []
    readonly property bool cropped: cropRect.length === 4

    signal moveRequested(int step)

    function endCrop() {
        cropMode = false;
        cropRejected = false;
        cropOverlay.pending = null;
    }
    function beginCrop() {
        cropRejected = false;
        cropMode = true;  // first: the page is then shown unturned, as the crop is drawn on it
        cropOverlay.start();
        cropOverlay.forceActiveFocus();
    }
    function load() {
        if (pageNumber > 0) bridge.review.previewMode(pageNumber, outputView ? "output" : "source");
    }
    function pick(cleaned, actual) {
        bridge.review.previewOptions(view.pageNumber, cleaned, actual, bridge.review.previewCropX ?? 500, bridge.review.previewCropY ?? 500);
    }

    Component.onCompleted: load()
    onOutputViewChanged: endCrop()
    onPageNumberChanged: {
        endCrop();
        Qt.callLater(load);  // once, when several pages were passed at a time
    }

    Shortcut {
        sequence: "Escape"
        enabled: view.cropMode
        onActivated: view.endCrop()
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Kirigami.Units.smallSpacing

        // The tools of the page, wrapped onto a second line in a narrow window.
        Flow {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            spacing: Kirigami.Units.smallSpacing
            enabled: bridge.review.active && !!view.item.number

            QQC2.ToolButton {
                objectName: "reviewRotateButton"
                display: view.toolDisplay
                text: qsTr("Rotate")
                icon.name: "object-rotate-right"
                Accessible.name: qsTr("Rotate")
                QQC2.ToolTip.text: qsTr("Rotate clockwise (R)")
                QQC2.ToolTip.visible: hovered
                onClicked: bridge.review.rotate(view.item.number, 1)
            }
            QQC2.ToolButton {
                objectName: "reviewSplitButton"
                display: view.toolDisplay
                text: qsTr("Split")
                icon.name: "split"
                Accessible.name: qsTr("Split")
                QQC2.ToolTip.text: qsTr("Start a new PDF at this page (S)")
                QQC2.ToolTip.visible: hovered
                onClicked: bridge.review.toggleSplit(view.item.number)
            }
            QQC2.ToolButton {
                objectName: "reviewMoveEarlierButton"
                icon.name: "go-up"
                Accessible.name: qsTr("Move earlier (Ctrl+Up)")
                QQC2.ToolTip.text: qsTr("Move earlier (Ctrl+Up)")
                QQC2.ToolTip.visible: hovered
                onClicked: view.moveRequested(-1)
            }
            QQC2.ToolButton {
                objectName: "reviewMoveLaterButton"
                icon.name: "go-down"
                Accessible.name: qsTr("Move later (Ctrl+Down)")
                QQC2.ToolTip.text: qsTr("Move later (Ctrl+Down)")
                QQC2.ToolTip.visible: hovered
                onClicked: view.moveRequested(1)
            }
            QQC2.ToolButton {
                objectName: "reviewCropButton"
                display: view.toolDisplay
                visible: !view.outputView
                text: qsTr("Crop")
                icon.name: "transform-crop"
                checkable: true
                checked: view.cropMode
                enabled: bridge.review.previewCropMode ?? false
                Accessible.name: qsTr("Crop")
                QQC2.ToolTip.text: qsTr("Crop")
                QQC2.ToolTip.visible: hovered && view.compact
                Accessible.checked: view.cropMode
                onClicked: {
                    view.cropMode ? view.endCrop() : view.beginCrop();
                    checked = Qt.binding(() => view.cropMode);
                }
            }
            QQC2.ToolButton {
                objectName: "reviewCropResetButton"
                visible: !view.outputView && (view.cropMode || view.cropped)
                text: qsTr("Reset crop")
                enabled: view.cropped
                Accessible.name: qsTr("Reset crop")
                onClicked: {
                    view.endCrop();
                    bridge.review.clearCrop(view.pageNumber);
                }
            }
            QQC2.ToolButton {
                objectName: "reviewStraightenButton"
                display: view.toolDisplay
                visible: !view.item.deskewText
                text: qsTr("Straighten")
                icon.name: "object-rotate-left"
                enabled: !!view.item.number && (bridge.review.deskew?.canStraighten ?? false)
                Accessible.name: qsTr("Straighten")
                QQC2.ToolTip.text: qsTr("Straighten")
                QQC2.ToolTip.visible: hovered && view.compact
                Accessible.description: view.item.cropped ? qsTr("Straightening removes this page's crop.") : ""
                onClicked: bridge.review.deskew.straightenPage(view.item.number)
            }
            QQC2.ToolButton {
                objectName: "reviewUnstraightenButton"
                display: view.toolDisplay
                visible: !!view.item.deskewText
                text: qsTr("Undo straighten")
                icon.name: "edit-undo"
                enabled: !!view.item.number && !!view.item.deskewText
                Accessible.name: qsTr("Undo straighten")
                QQC2.ToolTip.text: qsTr("Undo straighten")
                QQC2.ToolTip.visible: hovered && view.compact
                onClicked: bridge.review.deskew.clearStraighten(view.item.number)
            }
            QQC2.ComboBox {
                objectName: "reviewPreviewViewBox"
                model: [
                    { "text": qsTr("Source"), "value": "source" },
                    { "text": qsTr("Output"), "value": "output" }
                ]
                textRole: "text"
                valueRole: "value"
                currentIndex: view.outputView ? 1 : 0
                Accessible.name: qsTr("Preview view")
                onActivated: bridge.review.previewMode(view.pageNumber, currentValue)
            }
        }
        QQC2.Label {
            objectName: "reviewPreviewKindLabel"
            Layout.fillWidth: true
            visible: view.outputView
            text: bridge.review.previewLabel ?? qsTr("Source preview")
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
        }
        QQC2.Label {
            objectName: "reviewDeskewText"
            Layout.fillWidth: true
            visible: text !== ""
            text: view.item.deskewText ?? ""
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
        }
        QQC2.Label {
            objectName: "reviewDeskewMessage"
            Layout.fillWidth: true
            text: bridge.review.deskew?.message ?? ""
            visible: text !== ""
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
        }
        QQC2.Label {
            objectName: "reviewDeskewCropHint"
            Layout.fillWidth: true
            text: qsTr("Straightening removes this page's crop.")
            visible: !!view.item.cropped
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            color: Qt.alpha(Kirigami.Theme.textColor, 0.75)
        }
        RowLayout {
            Layout.fillWidth: true
            visible: view.cropMode
            QQC2.Label {
                objectName: "reviewCropHint"
                Layout.fillWidth: true
                visible: view.cropMode
                text: qsTr("Drag a rectangle on the page to keep only that area. The page is not analysed again.")
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }
            QQC2.Label {
                objectName: "reviewCropTooSmall"
                visible: view.cropMode && view.cropRejected
                text: qsTr("The crop must be at least 5 mm on each side.")
                textFormat: Text.PlainText
                color: Qt.tint(Kirigami.Theme.negativeTextColor, Qt.alpha(Kirigami.Theme.textColor, 0.3))
                wrapMode: Text.WordWrap
            }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: view.outputView
            QQC2.Switch {
                id: cleanupSwitch
                objectName: "reviewPreviewCleanupSwitch"
                text: (bridge.review.previewSwitchSpecks ?? false) ? qsTr("Remove specks") : qsTr("Paper cleanup")
                checked: view.cleaned
                enabled: bridge.review.previewCleanupAvailable ?? false
                Accessible.name: text
                onToggled: {
                    view.pick(checked, view.actualView);
                    checked = Qt.binding(() => view.cleaned);
                }
            }
            QQC2.Switch {
                id: actualSwitch
                objectName: "reviewPreviewActualSwitch"
                text: qsTr("Actual pixels")
                checked: view.actualView
                Accessible.name: qsTr("Actual pixels")
                onToggled: {
                    view.pick(view.cleaned, checked);
                    checked = Qt.binding(() => view.actualView);
                }
            }
            QQC2.Label {
                objectName: "reviewPreviewCropHint"
                Layout.fillWidth: true
                text: qsTr("Click the page to inspect that spot at actual pixels.")
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }
        }
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            opacity: (view.item.included ?? true) ? 1 : 0.4

            // The small picture, until the large one is ready.
            Item {
                anchors.centerIn: parent
                visible: !view.actualView && fittedImage.status !== Image.Ready
                width: view.turns % 2 ? parent.height : parent.width
                height: view.turns % 2 ? parent.width : parent.height
                rotation: view.turns * 90
                Image {
                    objectName: "reviewPreviewThumbnail"
                    anchors.fill: parent
                    source: view.item.thumbUrl ?? ""
                    asynchronous: true
                    fillMode: Image.PreserveAspectFit
                }
            }
            Item {
                objectName: "reviewPreviewFrame"
                visible: !view.actualView
                anchors.centerIn: parent
                readonly property int displayTurns: view.outputView || view.cropMode ? 0 : view.turns
                width: displayTurns % 2 ? parent.height : parent.width
                height: displayTurns % 2 ? parent.width : parent.height
                rotation: displayTurns * 90
                Image {
                    id: fittedImage
                    objectName: "reviewPreviewImage"
                    anchors.fill: parent
                    source: !view.actualView ? bridge.review.previewUrl : ""
                    sourceSize.width: 1600
                    sourceSize.height: 1600
                    asynchronous: true
                    cache: false
                    fillMode: Image.PreserveAspectFit
                }
                Item {
                    id: cropOverlay
                    objectName: "reviewCropOverlay"
                    anchors.fill: parent
                    visible: !view.outputView
                    enabled: view.cropMode
                    activeFocusOnTab: view.cropMode
                    Accessible.role: Accessible.Graphic
                    Accessible.name: qsTr("Crop area")
                    Accessible.ignored: !view.cropMode
                    Accessible.description: qsTr("Drag a rectangle, or use the arrow keys to move it and Shift with the arrow keys to resize it. Enter applies the crop and Escape cancels.")
                    // The rectangle is kept as fractions of the painted page, [left, top, right,
                    // bottom] in 0..1 (null when none), so a resize or a turned layout cannot skew
                    // it; it becomes pixels of this item only to be drawn or sent.
                    readonly property real padX: (width - fittedImage.paintedWidth) / 2
                    readonly property real padY: (height - fittedImage.paintedHeight) / 2
                    property var pending: null
                    readonly property var shown: pending !== null ? pending : committed()
                    readonly property real keyStep: 0.01

                    function clamp01(v) { return Math.max(0, Math.min(1, v)); }
                    function committed() {
                        const r = view.cropRect;
                        const sw = bridge.review.previewSourceWidth;
                        const sh = bridge.review.previewSourceHeight;
                        if (r.length !== 4 || sw <= 0 || sh <= 0) return null;
                        return [r[0] / sw, r[1] / sh, r[2] / sw, r[3] / sh];
                    }
                    function start() {
                        pending = committed() ?? [0.1, 0.1, 0.9, 0.9];
                    }
                    function apply() {
                        if (pending === null) return;
                        const w = fittedImage.paintedWidth, h = fittedImage.paintedHeight;
                        const ok = bridge.review.cropFromDrag(view.pageNumber,
                            padX + pending[0] * w, padY + pending[1] * h, padX + pending[2] * w, padY + pending[3] * h,
                            w, h, width, height);
                        if (ok) view.endCrop();
                        else view.cropRejected = true;
                    }
                    function nudge(dx, dy, resize) {
                        if (pending === null) return;
                        const p = pending.slice();
                        if (resize) {
                            p[2] = Math.max(p[0], Math.min(1, p[2] + dx));
                            p[3] = Math.max(p[1], Math.min(1, p[3] + dy));
                        } else {
                            const mx = Math.max(-p[0], Math.min(1 - p[2], dx));
                            const my = Math.max(-p[1], Math.min(1 - p[3], dy));
                            p[0] += mx; p[2] += mx; p[1] += my; p[3] += my;
                        }
                        pending = p;
                    }
                    function fractionX(x) { return fittedImage.paintedWidth > 0 ? clamp01((x - padX) / fittedImage.paintedWidth) : 0; }
                    function fractionY(y) { return fittedImage.paintedHeight > 0 ? clamp01((y - padY) / fittedImage.paintedHeight) : 0; }

                    Keys.onPressed: event => {
                        if (!view.cropMode) return;
                        const resize = (event.modifiers & Qt.ShiftModifier) !== 0;
                        switch (event.key) {
                        case Qt.Key_Left: nudge(-keyStep, 0, resize); break;
                        case Qt.Key_Right: nudge(keyStep, 0, resize); break;
                        case Qt.Key_Up: nudge(0, -keyStep, resize); break;
                        case Qt.Key_Down: nudge(0, keyStep, resize); break;
                        case Qt.Key_Return: case Qt.Key_Enter: apply(); break;
                        default: return;
                        }
                        event.accepted = true;
                    }

                    Rectangle {
                        objectName: "reviewCropRect"
                        visible: cropOverlay.shown !== null
                        x: cropOverlay.shown ? cropOverlay.padX + cropOverlay.shown[0] * fittedImage.paintedWidth : 0
                        y: cropOverlay.shown ? cropOverlay.padY + cropOverlay.shown[1] * fittedImage.paintedHeight : 0
                        width: cropOverlay.shown ? (cropOverlay.shown[2] - cropOverlay.shown[0]) * fittedImage.paintedWidth : 0
                        height: cropOverlay.shown ? (cropOverlay.shown[3] - cropOverlay.shown[1]) * fittedImage.paintedHeight : 0
                        color: "transparent"
                        border.width: 2
                        border.color: view.cropMode ? Kirigami.Theme.highlightColor : "#ffffff"
                    }
                    MouseArea {
                        property point origin: Qt.point(0, 0)
                        anchors.fill: parent
                        enabled: view.cropMode
                        cursorShape: Qt.CrossCursor
                        onPressed: mouse => {
                            cropOverlay.forceActiveFocus();
                            origin = Qt.point(cropOverlay.fractionX(mouse.x), cropOverlay.fractionY(mouse.y));
                        }
                        onPositionChanged: mouse => {
                            const x = cropOverlay.fractionX(mouse.x), y = cropOverlay.fractionY(mouse.y);
                            cropOverlay.pending = [Math.min(origin.x, x), Math.min(origin.y, y), Math.max(origin.x, x), Math.max(origin.y, y)];
                        }
                        onReleased: mouse => {
                            const x = cropOverlay.fractionX(mouse.x), y = cropOverlay.fractionY(mouse.y);
                            const w = fittedImage.paintedWidth, h = fittedImage.paintedHeight;
                            if (Math.hypot((x - origin.x) * w, (y - origin.y) * h) < 3) return;
                            cropOverlay.pending = [Math.min(origin.x, x), Math.min(origin.y, y), Math.max(origin.x, x), Math.max(origin.y, y)];
                            cropOverlay.apply();
                        }
                    }
                }
                MouseArea {
                    objectName: "reviewPreviewPickArea"
                    anchors.fill: parent
                    enabled: view.outputView
                    cursorShape: Qt.CrossCursor
                    onClicked: mouse => {
                        const image = fittedImage;
                        if (image.paintedWidth <= 0 || image.paintedHeight <= 0) return;
                        const fx = (mouse.x - (width - image.paintedWidth) / 2) / image.paintedWidth;
                        const fy = (mouse.y - (height - image.paintedHeight) / 2) / image.paintedHeight;
                        bridge.review.previewOptions(view.pageNumber, view.cleaned, true, Math.round(1000 * Math.max(0, Math.min(1, fx))), Math.round(1000 * Math.max(0, Math.min(1, fy))));
                    }
                }
            }
            Flickable {
                objectName: "reviewPreviewCropFlick"
                anchors.fill: parent
                visible: view.actualView
                clip: true
                contentWidth: cropImage.width
                contentHeight: cropImage.height
                QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                QQC2.ScrollBar.horizontal: QQC2.ScrollBar {}
                Image {
                    id: cropImage
                    objectName: "reviewPreviewCropImage"
                    source: view.actualView ? bridge.review.previewUrl : ""
                    asynchronous: true
                    cache: false
                    fillMode: Image.Pad
                }
            }
            QQC2.BusyIndicator {
                anchors.centerIn: parent
                running: view.pageNumber > 0 && !view.ready && bridge.bannerKind !== "error"
                Accessible.name: qsTr("Working")
                visible: running
            }
        }
    }
}
