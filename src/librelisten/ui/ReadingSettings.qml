import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property QtObject tone
    spacing: 14

    Text {
        text: qsTr("Reading paper")
        color: root.tone.ink
        font.pixelSize: 20
        font.weight: Font.DemiBold
    }
    Flow {
        Layout.fillWidth: true
        spacing: 6
        Repeater {
            model: [
                { key: "match", label: qsTr("Match app") },
                { key: "light", label: qsTr("Light") },
                { key: "dark", label: qsTr("Dark") },
                { key: "sepia", label: qsTr("Sepia") }
            ]
            Pill {
                required property var modelData
                tone: root.tone
                text: modelData.label
                kind: "outline"
                selected: backend.settings.paper === modelData.key
                Accessible.description: selected ? qsTr("Selected") : ""
                onClicked: backend.setSetting("paper", modelData.key)
            }
        }
    }
    PaperPreview {
        Layout.fillWidth: true
        reader: backend.readerStyle
        label: qsTr("%1 reading preview").arg(backend.settings.paper === "sepia" ? qsTr("Sepia") :
            backend.settings.paper === "dark" || (backend.settings.paper === "match" && backend.settings.theme === "dark") ? qsTr("Dark") : qsTr("Light"))
    }
    Repeater {
        model: [
            { key: "font", label: qsTr("Typeface"), options: ["serif", "sans", "wide"], labels: [qsTr("Serif"), qsTr("Sans serif"), qsTr("Wide sans serif")] },
            { key: "weight", label: qsTr("Font weight"), options: [400, 500, 600], labels: [qsTr("Regular"), qsTr("Medium"), qsTr("Semibold")] },
            { key: "highlight", label: qsTr("Highlight"), options: ["sentence", "paragraph", "word", "combined", "off"], labels: [qsTr("Sentence"), qsTr("Paragraph"), qsTr("Word"), qsTr("Word and sentence"), qsTr("Off")] },
            { key: "highlightColor", label: qsTr("Highlight color"), options: ["rose", "sage", "amber"], labels: [qsTr("Dusty rose"), qsTr("Sage"), qsTr("Amber")] }
        ]
        RowLayout {
            required property var modelData
            Layout.fillWidth: true
            Text { Layout.fillWidth: true; text: parent.modelData.label; color: root.tone.ink }
            ComboBox {
                Accessible.name: parent.modelData.label
                model: parent.modelData.labels
                currentIndex: parent.modelData.options.indexOf(backend.settings[parent.modelData.key])
                onActivated: index => backend.setSetting(parent.modelData.key, parent.modelData.options[index])
            }
        }
    }
    Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: root.tone.muted
        visible: ["word", "combined"].includes(backend.settings.highlight)
        text: backend.settings.model === "timed"
            ? qsTr("Passages without verified word timing use sentence highlighting.")
            : qsTr("Choose the Timed model in Voice Studio to enable word highlighting where available.")
    }
    Repeater {
        model: [
            { key: "size", label: qsTr("Text size"), low: 14, high: 34, step: 1 },
            { key: "width", label: qsTr("Reading width"), low: 420, high: 860, step: 20 },
            { key: "leading", label: qsTr("Line spacing"), low: 1.3, high: 2.2, step: 0.05 },
            { key: "spacing", label: qsTr("Letter spacing"), low: 0, high: 0.12, step: 0.02 }
        ]
        RowLayout {
            required property var modelData
            Layout.fillWidth: true
            Text { Layout.fillWidth: true; color: root.tone.ink; text: parent.modelData.label + " · " + Number(valueSlider.value.toFixed(2)) }
            Slider {
                id: valueSlider
                Layout.preferredWidth: 180
                Accessible.name: parent.modelData.label
                from: parent.modelData.low
                to: parent.modelData.high
                stepSize: parent.modelData.step
                value: backend.settings[parent.modelData.key]
                onMoved: backend.setSetting(parent.modelData.key, Number(value.toFixed(2)))
            }
        }
    }
    Switch {
        text: qsTr("Follow narration")
        checked: backend.settings.follow
        onToggled: backend.setSetting("follow", checked)
    }
}
