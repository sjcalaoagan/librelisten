import QtQuick
import QtQuick.Layouts

Rectangle {
    id: sample
    required property var reader
    required property string label
    implicitHeight: column.implicitHeight + 34
    radius: 18
    color: reader.paper
    border.width: 1
    border.color: reader.muted

    ColumnLayout {
        id: column
        anchors.fill: parent
        anchors.margins: 17
        spacing: 7
        Text {
            Layout.fillWidth: true
            text: sample.label
            color: sample.reader.muted
            font.pixelSize: 12
            font.weight: Font.DemiBold
        }
        Text {
            Layout.fillWidth: true
            text: "The morning opened slowly, as though the trees were deciding how much of it to let through."
            color: sample.reader.ink
            font.family: String(sample.reader.font).startsWith("Georgia") ? "Georgia" : "sans-serif"
            font.pixelSize: parseInt(sample.reader.size)
            font.weight: Number(sample.reader.weight)
            font.letterSpacing: parseFloat(sample.reader.spacing) * parseInt(sample.reader.size)
            wrapMode: Text.WordWrap
        }
    }
}
