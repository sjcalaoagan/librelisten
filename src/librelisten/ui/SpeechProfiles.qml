import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: profiles
    required property QtObject tone
    spacing: 12

    RowLayout {
        Layout.fillWidth: true
        Text {
            Layout.fillWidth: true
            text: qsTr("Custom speech APIs")
            color: profiles.tone.ink
            font.pixelSize: 25
            font.weight: Font.DemiBold
        }
        Pill {
            objectName: "addSpeechProfile"
            tone: profiles.tone
            text: qsTr("Add endpoint")
            kind: "outline"
            onClicked: editor.edit({})
        }
    }
    Text {
        Layout.fillWidth: true
        visible: backend.speechProfiles.length === 0
        text: qsTr("Connect a self-hosted or hosted OpenAI-compatible speech endpoint.")
        textFormat: Text.PlainText
        wrapMode: Text.WordWrap
        color: profiles.tone.muted
    }
    Repeater {
        model: backend.speechProfiles
        Rectangle {
            required property var modelData
            Layout.fillWidth: true
            implicitHeight: details.implicitHeight + 24
            radius: 16
            color: profiles.tone.low
            ColumnLayout {
                id: details
                anchors.fill: parent
                anchors.margins: 12
                spacing: 6
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        text: modelData.name
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        font.weight: Font.DemiBold
                        color: profiles.tone.ink
                    }
                    Pill {
                        objectName: "useSpeechProfile"
                        tone: profiles.tone
                        kind: "text"
                        text: selected ? qsTr("Active narrator") : qsTr("Use this endpoint")
                        selected: backend.speechProvider === modelData.id
                        enabled: !selected && !backend.audio.busy
                        onClicked: backend.selectSpeechProvider(modelData.id)
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: modelData.base
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                    color: profiles.tone.muted
                }
                Text {
                    Layout.fillWidth: true
                    text: qsTr("Model %1 · Voice %2 · %3 · Sentence timing").arg(modelData.model)
                        .arg(modelData.voice).arg(modelData.format.toUpperCase())
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                    color: profiles.tone.muted
                }
                Text {
                    Layout.fillWidth: true
                    visible: modelData.status !== "" || modelData.needs_key
                    text: modelData.status === "verified" ? qsTr("Connection verified · %1 Hz mono").arg(modelData.sampleRate)
                        : modelData.status || qsTr("Reenter this session’s API key to generate more audio.")
                    textFormat: Text.PlainText
                    wrapMode: Text.WordWrap
                    color: modelData.status === "verified" ? profiles.tone.ink : profiles.tone.error
                    Accessible.role: Accessible.AlertMessage
                }
                RowLayout {
                    Pill {
                        objectName: "testSpeechProfile"
                        tone: profiles.tone
                        kind: "outline"
                        text: qsTr("Test connection")
                        enabled: !backend.audio.busy
                        onClicked: backend.testSpeechProfile(modelData.id, false)
                    }
                    Pill {
                        objectName: "previewSpeechProfile"
                        tone: profiles.tone
                        kind: "outline"
                        text: qsTr("Preview voice")
                        enabled: !backend.audio.busy
                        onClicked: backend.testSpeechProfile(modelData.id, true)
                    }
                    Pill {
                        tone: profiles.tone
                        kind: "text"
                        text: qsTr("Edit")
                        enabled: !backend.audio.busy
                        onClicked: editor.edit(modelData)
                    }
                }
            }
        }
    }

    Dialog {
        id: editor
        objectName: "speechProfileEditor"
        parent: Overlay.overlay
        modal: true
        anchors.centerIn: parent
        width: Math.min(parent ? parent.width - 48 : 550, 550)
        title: profile.id ? qsTr("Edit speech endpoint") : qsTr("Add speech endpoint")
        property var profile: ({})
        property string problem: ""
        property bool saving: false

        function edit(item) {
            profile = item
            problem = ""
            profileName.text = item.name ?? ""
            baseUrl.text = item.base ?? ""
            modelId.text = item.model ?? ""
            voiceId.text = item.voice ?? ""
            apiKey.clear()
            privateHttp.checked = item.private_http ?? false
            saveInVault.checked = item.vault ?? false
            clearKey.checked = false
            audioFormat.currentIndex = item.format === "pcm" ? 1 : 0
            timeout.value = item.timeout ?? 15
            open()
            profileName.forceActiveFocus()
        }

        function save() {
            const values = {name: profileName.text, base: baseUrl.text, model: modelId.text, voice: voiceId.text,
                format: audioFormat.currentIndex === 1 ? "pcm" : "wav", timeout: timeout.value,
                private_http: privateHttp.checked}
            saving = true
            const saved = backend.saveSpeechProfile(profile.id ?? "", values, apiKey.text, saveInVault.checked, clearKey.checked)
            saving = false
            if (saved)
                close()
        }

        onClosed: apiKey.clear()
        Connections {
            target: backend
            function onMessage(message) {
                if (editor.saving)
                    editor.problem = message
            }
        }
        ColumnLayout {
            width: editor.availableWidth
            spacing: 7
            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 14
                rowSpacing: 7
                Label { text: qsTr("Profile name") }
                TextField { id: profileName; objectName: "speechProfileName"; Layout.fillWidth: true; Accessible.name: qsTr("Profile name") }
                Label { text: qsTr("API base URL") }
                TextField {
                    id: baseUrl
                    objectName: "speechBaseUrl"
                    Layout.fillWidth: true
                    placeholderText: "https://example.com/v1"
                    inputMethodHints: Qt.ImhUrlCharactersOnly
                    Accessible.name: qsTr("API base URL")
                }
                Label { text: qsTr("Model ID") }
                TextField { id: modelId; objectName: "speechModelId"; Layout.fillWidth: true; Accessible.name: qsTr("Model ID") }
                Label { text: qsTr("Voice ID") }
                TextField { id: voiceId; objectName: "speechVoiceId"; Layout.fillWidth: true; Accessible.name: qsTr("Voice ID") }
                Label { text: qsTr("Audio format") }
                ComboBox {
                    id: audioFormat
                    model: [qsTr("WAV"), qsTr("PCM (24 kHz)")]
                    implicitContentWidthPolicy: ComboBox.WidestText
                    Accessible.name: qsTr("Audio format")
                }
                Label { text: qsTr("Timeout (seconds)") }
                SpinBox { id: timeout; from: 2; to: 60; editable: true; Accessible.name: qsTr("Timeout (seconds)") }
                Label { text: qsTr("API key") }
                TextField {
                    id: apiKey
                    objectName: "speechApiKey"
                    Layout.fillWidth: true
                    echoMode: TextInput.Password
                    inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                    placeholderText: editor.profile.has_key && baseUrl.text.trim() === editor.profile.base
                        ? qsTr("Leave blank to keep the key") : qsTr("Optional")
                    Accessible.name: qsTr("API key")
                }
            }
            CheckBox { id: saveInVault; text: qsTr("Save new key in the system vault"); enabled: apiKey.text.length > 0 }
            CheckBox { id: clearKey; visible: !!editor.profile.has_key; text: qsTr("Remove saved key"); enabled: apiKey.text.length === 0 }
            CheckBox { id: privateHttp; text: qsTr("Allow HTTP on a private network without an API key") }
            Text {
                Layout.fillWidth: true
                text: qsTr("Connection tests and previews send a built-in sample. Book narration requires separate permission.")
                wrapMode: Text.WordWrap
                color: profiles.tone.muted
            }
            Text {
                Layout.fillWidth: true
                visible: !!editor.problem
                text: editor.problem
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
                color: profiles.tone.error
                Accessible.role: Accessible.AlertMessage
            }
        }
        footer: DialogButtonBox {
            Button {
                text: qsTr("Remove profile…")
                visible: !!editor.profile.id
                DialogButtonBox.buttonRole: DialogButtonBox.DestructiveRole
                onClicked: removeProfile.open()
            }
            Button {
                text: qsTr("Cancel")
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
            Button {
                objectName: "saveSpeechProfile"
                text: qsTr("Save profile")
                enabled: !backend.audio.busy
                DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
                onClicked: editor.save()
            }
        }
    }

    Dialog {
        id: removeProfile
        parent: Overlay.overlay
        modal: true
        anchors.centerIn: parent
        title: qsTr("Remove speech profile?")
        standardButtons: Dialog.Yes | Dialog.Cancel
        onAccepted: {
            backend.deleteSpeechProfile(editor.profile.id)
            editor.close()
        }
    }
}
