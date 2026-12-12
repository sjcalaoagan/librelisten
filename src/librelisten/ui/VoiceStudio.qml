import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: studio
    required property QtObject tone
    signal chooseModelFolder()
    signal confirmInstall()
    signal confirmRemove()
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    ColumnLayout {
        width: studio.availableWidth - 68
        x: 34
        spacing: 16
        Item { implicitHeight: 17 }
        Text { text: qsTr("Voice Studio"); font.pixelSize: 50; font.weight: Font.Bold; color: studio.tone.ink }
        Text { text: qsTr("Choose the voice that reads to you."); color: studio.tone.muted }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: modelColumn.implicitHeight + 44
            radius: 28
            color: studio.tone.sage
            ColumnLayout {
                id: modelColumn
                anchors.fill: parent
                anchors.margins: 22
                spacing: 10
                Text {
                    text: backend.audio.available ? qsTr("INSTALLED · ON DEVICE") : qsTr("AVAILABLE · ON DEVICE")
                    color: studio.tone.sageText
                    font.pixelSize: 12
                    font.weight: Font.Bold
                    font.letterSpacing: 1.1
                }
                Text { text: qsTr("Kokoro‑82M"); color: studio.tone.sageText; font.pixelSize: 31; font.weight: Font.DemiBold }
                RowLayout {
                    Layout.fillWidth: true
                    Label { Layout.fillWidth: true; text: qsTr("Model"); color: studio.tone.sageText }
                    ComboBox {
                        objectName: "kokoroModel"
                        Layout.fillWidth: false
                        Layout.preferredWidth: Math.ceil(implicitWidth + (contentItem.leftPadding ?? 0)
                            + (contentItem.rightPadding ?? 0))
                        implicitContentWidthPolicy: ComboBox.WidestText
                        model: [qsTr("Fast · Sentence timing"), qsTr("Timed · Word highlighting")]
                        currentIndex: backend.settings.model === "timed" ? 1 : 0
                        enabled: !backend.audio.busy
                        Accessible.name: qsTr("Kokoro model")
                        onActivated: index => backend.selectModel(index === 1 ? "timed" : "fast")
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: backend.settings.model === "timed"
                        ? qsTr("Native phoneme timing enables word highlights when the spoken sounds match the text. Uncertain passages use sentence timing. Download size: %1 MiB.").arg(backend.audio.modelSize)
                        : qsTr("English narration optimized for the CPU with sentence highlighting. Works offline after the %1 MiB download.").arg(backend.audio.modelSize)
                    wrapMode: Text.WordWrap
                    color: studio.tone.sageText
                }
                ProgressBar {
                    Layout.fillWidth: true
                    visible: backend.audio.installing
                    value: backend.audio.installValue / 100
                    Accessible.name: qsTr("Model installation progress")
                }
                RowLayout {
                    Pill {
                        tone: studio.tone
                        kind: "primary"
                        text: backend.audio.installing ? qsTr("Cancel installation") : qsTr("Download model")
                        visible: !backend.audio.modelPresent
                        onClicked: backend.audio.installing ? backend.cancelInstallation() : studio.confirmInstall()
                    }
                    Pill {
                        tone: studio.tone
                        kind: "outline"
                        text: qsTr("Use local model files")
                        visible: !backend.audio.modelPresent && !backend.audio.installing
                        onClicked: studio.chooseModelFolder()
                    }
                    Pill {
                        tone: studio.tone
                        kind: "outline"
                        text: qsTr("Remove model")
                        visible: backend.audio.modelPresent && !backend.audio.installing
                        onClicked: studio.confirmRemove()
                    }
                }
                Text {
                    Layout.fillWidth: true
                    visible: backend.audio.modelPresent && !backend.audio.available
                    wrapMode: Text.WordWrap
                    text: qsTr("Model files are present. Launch LibreListen with the narration extra to enable Kokoro.")
                    color: studio.tone.sageText
                }
            }
        }
        Text { text: qsTr("Local voices"); font.pixelSize: 25; font.weight: Font.DemiBold; color: studio.tone.ink }
        Repeater {
            model: backend.voices
            Rectangle {
                required property var modelData
                Layout.fillWidth: true
                implicitHeight: 70
                color: studio.tone.low
                radius: 16
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 11
                    spacing: 10
                    ColumnLayout {
                        spacing: 2
                        Text { text: modelData.name; font.weight: Font.DemiBold; color: studio.tone.ink }
                        Text { text: modelData.language; color: studio.tone.muted; font.pixelSize: 13 }
                    }
                    Item { Layout.fillWidth: true }
                    Pill {
                        id: defaultVoice
                        Layout.fillWidth: false
                        Layout.preferredWidth: Math.ceil(Math.max(
                            voiceActionMetrics.advanceWidth(qsTr("Default narrator")),
                            voiceActionMetrics.advanceWidth(qsTr("Set as default")))) + leftPadding + rightPadding
                        tone: studio.tone
                        kind: "text"
                        text: backend.settings.voice === modelData.id ? qsTr("Default narrator") : qsTr("Set as default")
                        selected: backend.settings.voice === modelData.id
                        enabled: backend.settings.voice !== modelData.id
                        onClicked: backend.setSetting("voice", modelData.id)
                        FontMetrics { id: voiceActionMetrics; font: defaultVoice.font }
                    }
                    Pill {
                        Layout.fillWidth: false
                        tone: studio.tone
                        kind: "outline"
                        text: qsTr("Preview")
                        Accessible.name: qsTr("Preview %1").arg(modelData.name)
                        enabled: backend.audio.available
                        onClicked: backend.previewVoice(modelData.id)
                    }
                }
            }
        }
        Item { implicitHeight: 18 }
    }
}
