import QtQuick
import QtQuick.Layouts

Rectangle {
    id: art
    required property QtObject tone
    required property var book
    property bool showLabel: true
    radius: 12
    color: [tone.sage, tone.blush, tone.raised][(book.id || 0) % 3]
    clip: true

    Image {
        id: cover
        anchors.fill: parent
        source: art.book.cover ? "image://covers/" + art.book.id + "/" + art.book.cover : ""
        fillMode: Image.PreserveAspectCrop
        sourceSize.width: Math.max(200, art.width * 2)
        sourceSize.height: Math.max(260, art.height * 2)
        asynchronous: true
        visible: status === Image.Ready
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: 8
        color: "transparent"
        radius: 8
        border.color: art.tone.outline
        visible: !cover.visible
        opacity: 0.65
    }
    ColumnLayout {
        anchors.centerIn: parent
        width: Math.max(0, parent.width - 27)
        visible: !cover.visible && art.showLabel
        spacing: 8
        Text {
            Layout.fillWidth: true
            text: art.book.format || ""
            textFormat: Text.PlainText
            color: art.tone.muted
            font.pixelSize: 11
            font.weight: Font.DemiBold
            font.letterSpacing: 1.5
            horizontalAlignment: Text.AlignHCenter
        }
        Text {
            Layout.fillWidth: true
            text: art.book.title || ""
            textFormat: Text.PlainText
            color: art.tone.ink
            font.family: "Georgia"
            font.pixelSize: art.width < 130 ? 17 : 23
            wrapMode: Text.Wrap
            elide: Text.ElideRight
            maximumLineCount: 3
            horizontalAlignment: Text.AlignHCenter
        }
    }
}
