import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

// The scanned pages in a strip on the left. The page selected here is the one in the large view.
ColumnLayout {
    id: strip

    objectName: "reviewStrip"
    spacing: Kirigami.Units.smallSpacing

    // Enter: what the large button at the bottom of the side panel does.
    signal primaryRequested()

    readonly property var selectedItem: {
        const number = bridge.review.focusNumber;
        for (let row = 0; row < list.count; ++row) {
            const item = bridge.review.items.get(row);
            if (item.number === number) return item;
        }
        return {};
    }

    readonly property bool hasFocus: list.activeFocus

    function focusPages() {
        list.forceActiveFocus();
    }

    // Move the selected page one place in what the strip shows.
    function moveSelected(step) {
        const item = bridge.review.items.get(list.currentIndex);
        const target = bridge.review.items.get(Math.max(0, Math.min(list.count - 1, list.currentIndex + step)));
        if (item.number && target.number) bridge.review.move(item.number, target.orderIndex);
    }

    // The selection follows the review: after Keep or Remove it goes to the next page to check.
    function follow() {
        const number = bridge.review.focusNumber;
        const current = bridge.review.items.get(list.currentIndex);
        if (current.number === number) return;
        for (let row = 0; row < list.count; ++row) {
            if (bridge.review.items.get(row).number === number) {
                list.currentIndex = row;
                return;
            }
        }
        // The page is not among the pages shown (Only pages to check): take the one selected.
        if (current.number) bridge.review.focus(current.number);
    }

    Component.onCompleted: follow()
    Connections {
        target: bridge.review
        function onChanged() { if (bridge.review.viewable) strip.follow(); }
    }

    QQC2.CheckBox {
        objectName: "reviewFlaggedOnly"
        Layout.fillWidth: true
        visible: bridge.review.active && (bridge.review.flaggedCount > 0 || checked)
        text: qsTr("Only to check")
        Accessible.name: qsTr("Only to check")
        checked: bridge.review.flaggedOnly
        onToggled: bridge.review.setFlaggedOnly(checked)
        QQC2.ToolTip.text: qsTr("Only pages to check")
        QQC2.ToolTip.visible: hovered
        QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
    }

    ListView {
        id: list

        objectName: "reviewGrid"
        Layout.fillWidth: true
        Layout.fillHeight: true
        enabled: bridge.review.viewable
        model: bridge.review.items
        clip: true
        spacing: 2
        currentIndex: 0
        activeFocusOnTab: true
        keyNavigationEnabled: true
        highlightMoveDuration: 0
        Accessible.name: qsTr("Document pages")
        Accessible.role: Accessible.List
        QQC2.ScrollBar.vertical: QQC2.ScrollBar { id: bar }

        delegate: ReviewCell {
            width: list.width - (bar.visible ? bar.width : 0)
            height: Kirigami.Units.gridUnit * 10
            selected: ListView.isCurrentItem
            onActivated: {
                list.currentIndex = index;
                list.forceActiveFocus();
                bridge.review.focus(number);
            }
            onDraggedTo: sceneY => edgeScroll.follow(sceneY)
            onDraggingChanged: if (!dragging) edgeScroll.step = 0
        }

        onCurrentIndexChanged: {
            const item = bridge.review.items.get(currentIndex);
            if (bridge.review.viewable && item.number && item.number !== bridge.review.focusNumber) {
                bridge.review.focus(item.number);
            }
        }

        // A page dragged to the top or bottom edge scrolls the strip, so it can go anywhere.
        Timer {
            id: edgeScroll
            property int step: 0
            function follow(sceneY) {
                const y = list.mapFromItem(null, 0, sceneY).y;
                const edge = Kirigami.Units.gridUnit * 2;
                step = y < edge ? -1 : (y > list.height - edge ? 1 : 0);
            }
            interval: 16
            repeat: true
            running: step !== 0
            onTriggered: list.contentY = Math.max(list.originY, Math.min(list.originY + Math.max(0, list.contentHeight - list.height), list.contentY + step * 12))
        }

        Keys.onPressed: event => {
            if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && !event.isAutoRepeat) {
                event.accepted = true;
                strip.primaryRequested();
                return;
            }
            const item = bridge.review.items.get(currentIndex);
            if (!item.number || !bridge.review.active) return;
            const control = (event.modifiers & Qt.ControlModifier) !== 0;
            const shift = (event.modifiers & Qt.ShiftModifier) !== 0;
            if (event.key === Qt.Key_Space) {
                bridge.review.toggle(item.number);
            } else if (event.key === Qt.Key_Delete) {
                item.included ? bridge.review.remove(item.number) : bridge.review.toggle(item.number);
            } else if (event.key === Qt.Key_K && !control) {
                bridge.review.keep(item.number);
            } else if (event.key === Qt.Key_R && !control) {
                bridge.review.rotate(item.number, shift ? -1 : 1);
            } else if (event.key === Qt.Key_S && !control) {
                bridge.review.toggleSplit(item.number);
            } else if (control && (event.key === Qt.Key_Left || event.key === Qt.Key_Up)) {
                strip.moveSelected(-1);
            } else if (control && (event.key === Qt.Key_Right || event.key === Qt.Key_Down)) {
                strip.moveSelected(1);
            } else {
                return;
            }
            event.accepted = true;
        }
    }
}
