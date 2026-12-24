import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

ColumnLayout {
    id: root
    required property var editor

    component DetailControl: PhotoSlider {
        required property string field
        from: 0
        to: 100
        value: editor.color.detail[field]
        onMoved: value => editor.color.setDetail(field, value)
    }

    Kirigami.Heading {
        objectName: "photoDetailHeading"
        text: qsTr("Detail")
        textFormat: Text.PlainText
        level: 3
    }
    DetailControl {
        editor: root.editor
        field: "denoise_luma"
        controlName: "photoDetailDenoiseLuma"
        label: qsTr("Noise reduction")
    }
    DetailControl {
        editor: root.editor
        field: "denoise_chroma"
        controlName: "photoDetailDenoiseChroma"
        label: qsTr("Colour noise")
    }
    DetailControl {
        editor: root.editor
        field: "sharpen"
        controlName: "photoDetailSharpen"
        label: qsTr("Sharpen")
    }
    QQC2.Label {
        objectName: "photoDetailHint"
        Layout.fillWidth: true
        text: qsTr("Optional and off by default. Computed at full resolution, so large scans can be slow to preview. The fitted preview shows sharpening only faintly.")
        textFormat: Text.PlainText
        wrapMode: Text.WordWrap
    }
}
