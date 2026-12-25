import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

// The photos of this scan in a strip on the left, in the place of the pages in Documents mode.
// The newest one is selected as it arrives, until an older one is chosen.
ListView {
    id: strip

    objectName: "photosGrid"

    property bool showEnhanced: false
    property bool followNewest: true
    readonly property var selectedItem: count > 0 && currentIndex >= 0 ? bridge.photos.get(currentIndex) : ({})

    // Enter: what the large button at the bottom of the side panel does.
    signal primaryRequested()

    clip: true
    model: bridge.photos
    spacing: 2
    activeFocusOnTab: true
    keyNavigationEnabled: true
    highlightFollowsCurrentItem: true
    highlightMoveDuration: 0
    Accessible.name: qsTr("Scanned photos")
    Accessible.role: Accessible.List

    onCountChanged: {
        if (count === 0) followNewest = true;
        else if (followNewest) currentIndex = count - 1;
    }

    function choose(row) {
        currentIndex = row;
        followNewest = row === count - 1;
        forceActiveFocus();
    }

    Keys.onPressed: event => {
        if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && !event.isAutoRepeat) {
            event.accepted = true;
            strip.primaryRequested();
        } else if (event.key === Qt.Key_E && selectedItem.canReviewRedEyes && !bridge.photoEdit.busy) {
            event.accepted = true;
            bridge.photoEdit.openPhoto(currentIndex);
        }
    }
    Keys.onReleased: followNewest = currentIndex === count - 1

    // The photo in the large view; the outline is fainter while the keyboard is elsewhere.
    highlight: Rectangle {
        color: "transparent"
        border.width: 2
        opacity: strip.activeFocus ? 1 : 0.6
        border.color: Kirigami.Theme.textColor
        radius: Kirigami.Units.smallSpacing
    }

    QQC2.ScrollBar.vertical: QQC2.ScrollBar { id: bar }

    delegate: PhotoCell {
        id: photoCell
        required property int index
        width: strip.width - (bar.visible ? bar.width : 0)
        height: Kirigami.Units.gridUnit * 9
        showEnhanced: strip.showEnhanced
        Accessible.selectable: true
        Accessible.selected: ListView.isCurrentItem
        TapHandler { onTapped: strip.choose(photoCell.index) }
    }
}
