import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

// One page of the strip: its picture, its number and what happens to it, in words. A click selects
// the page; what can be done to it is beside the large view. Dragging the picture moves the page.
Item {
    id: cell

    required property var model
    required property int index
    required property int orderIndex
    required property int number
    required property string thumbUrl
    required property bool included
    required property int turns
    required property var flags
    required property string flagText
    required property var marks
    required property bool startsPart
    required property int part
    required property bool dropped
    property bool selected: false
    readonly property bool toCheck: model.toCheck ?? false
    readonly property bool dragging: dragHandle.drag.active
    signal activated()
    signal draggedTo(real sceneY)

    Accessible.name: qsTr("Page %1, %2").arg(number).arg(included ? qsTr("kept") : qsTr("removed"))
    Accessible.description: toCheck ? flagText : ""
    Accessible.role: Accessible.ListItem
    Accessible.selectable: true
    Accessible.selected: cell.selected

    Rectangle {
        anchors.fill: parent
        anchors.margins: 2
        color: cell.selected ? Kirigami.Theme.alternateBackgroundColor : Kirigami.Theme.backgroundColor
        border.color: cell.selected ? Kirigami.Theme.textColor : Kirigami.Theme.disabledTextColor
        border.width: cell.selected ? 2 : 1
        radius: 4
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.smallSpacing * 2
        spacing: Kirigami.Units.smallSpacing

        QQC2.Label {
            objectName: "reviewCellPart"
            Layout.fillWidth: true
            visible: cell.startsPart
            text: qsTr("New PDF %1").arg(cell.part)
            textFormat: Text.PlainText
            elide: Text.ElideRight
            font.bold: true
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            opacity: cell.included ? 1 : 0.4

            Item {
                anchors.centerIn: parent
                width: cell.turns % 2 ? parent.height : parent.width
                height: cell.turns % 2 ? parent.width : parent.height
                rotation: cell.turns * 90

                Image {
                    id: thumbnail
                    anchors.fill: parent
                    source: cell.thumbUrl
                    sourceSize.width: 240
                    sourceSize.height: 240
                    asynchronous: true
                    cache: false
                    fillMode: Image.PreserveAspectFit
                }
                Item {
                    anchors.centerIn: parent
                    width: thumbnail.paintedWidth
                    height: thumbnail.paintedHeight
                    Repeater {
                        model: cell.marks
                        Rectangle {
                            required property var modelData
                            x: modelData.x0 * parent.width
                            y: modelData.y0 * parent.height
                            width: (modelData.x1 - modelData.x0) * parent.width
                            height: (modelData.y1 - modelData.y0) * parent.height
                            color: "transparent"
                            border.color: Kirigami.Theme.negativeTextColor
                            border.width: 1
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            QQC2.Label {
                text: cell.number
                textFormat: Text.PlainText
                font.bold: true
            }
            QQC2.Label {
                objectName: "reviewCellState"
                Layout.fillWidth: true
                text: cell.toCheck ? qsTr("Check") : (cell.included ? qsTr("Kept") : (cell.dropped ? qsTr("Blank") : qsTr("Removed")))
                textFormat: Text.PlainText
                horizontalAlignment: Text.AlignRight
                elide: Text.ElideRight
                font.bold: cell.toCheck
                color: cell.toCheck ? Qt.tint(Kirigami.Theme.neutralTextColor, Qt.alpha(Kirigami.Theme.textColor, 0.6)) : Kirigami.Theme.textColor
            }
        }

        QQC2.Label {
            objectName: "reviewCellCropped"
            visible: cell.model.cropped ?? false
            text: qsTr("Cropped")
            textFormat: Text.PlainText
            font: Kirigami.Theme.smallFont
        }
    }

    MouseArea {
        id: dragHandle
        objectName: "reviewDragHandle"
        anchors.fill: parent
        preventStealing: true  // the strip scrolls with the wheel; a drag moves the page
        drag.target: dragToken
        hoverEnabled: true
        onPressed: mouse => {
            dragToken.x = mouse.x - dragToken.width / 2;
            dragToken.y = mouse.y - dragToken.height / 2;
        }
        onClicked: cell.activated()
        onPositionChanged: mouse => {
            if (drag.active) cell.draggedTo(mapToItem(null, mouse.x, mouse.y).y);
        }
        onReleased: dragToken.Drag.drop()
        QQC2.ToolTip.visible: containsMouse && !pressed
        QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
        QQC2.ToolTip.text: cell.toCheck ? cell.flagText : (cell.dropped ? qsTr("Left out because it is blank. Drag to move.") : qsTr("Drag to move"))
    }
    Item {
        id: dragToken
        width: 32
        height: 32
        Drag.active: dragHandle.drag.active
        Drag.source: cell
        Drag.hotSpot.x: 16
        Drag.hotSpot.y: 16
    }
    DropArea {
        id: dropArea
        anchors.fill: parent
        onDropped: drop => {
            if (drop.source && drop.source !== cell) {
                bridge.review.move(drop.source.number, cell.orderIndex);
                drop.acceptProposedAction();
            }
        }
    }
    Rectangle {
        anchors.fill: parent
        visible: dropArea.containsDrag && dropArea.drag.source !== cell
        color: "transparent"
        border.color: Kirigami.Theme.textColor
        border.width: 3
        radius: 4
    }
}
