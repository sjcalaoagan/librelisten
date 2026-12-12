import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: view
    required property QtObject tone
    signal openStudio()
    signal setup()
    signal chooseCacheFolder()
    property int section: 0
    property string usage: ""
    readonly property var categories: [
        qsTr("Appearance"), qsTr("Reading"), qsTr("Playback"), qsTr("AI and narration"),
        qsTr("Hardware acceleration"), qsTr("Storage and caching"), qsTr("Accessibility"), qsTr("Advanced"), qsTr("About")
    ]
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    ColumnLayout {
        width: view.availableWidth - 68
        x: 34
        spacing: 18
        Item { implicitHeight: 17 }
        Text { text: qsTr("Settings"); font.pixelSize: 50; font.weight: Font.Bold; color: view.tone.ink }
        Text { text: qsTr("Make LibreListen comfortable for the way you read."); color: view.tone.muted }
        RowLayout {
            Layout.fillWidth: true
            spacing: 19
            ColumnLayout {
                Layout.alignment: Qt.AlignTop
                Layout.minimumWidth: 172
                Layout.preferredWidth: 172
                Layout.maximumWidth: 172
                spacing: 4
                Repeater {
                    model: view.categories
                    Pill {
                        required property int index
                        required property string modelData
                        objectName: "settingsCategory" + index
                        Layout.fillWidth: true
                        tone: view.tone
                        text: modelData
                        kind: "flat"
                        leftAligned: true
                        selected: index === view.section
                        Accessible.description: selected ? qsTr("Current category") : ""
                        onClicked: {
                            view.section = index
                            if (index === 5)
                                view.usage = backend.cacheUsage()
                        }
                    }
                }
            }
            Rectangle {
                objectName: "settingsPanel"
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignTop
                implicitHeight: body.implicitHeight + 38
                radius: 21
                color: view.tone.low
                border.color: view.tone.border
                ColumnLayout {
                    id: body
                    width: parent.width - 38
                    x: 19
                    y: 19
                    spacing: 12
                    Text {
                        text: view.categories[view.section]
                        color: view.tone.ink
                        font.pixelSize: 24
                        font.weight: Font.DemiBold
                    }
                    Loader {
                        Layout.fillWidth: true
                        sourceComponent: [appearance, reading, playback, narrator, hardware, storage, access, advanced, about][view.section]
                    }
                }
            }
        }
        Item { implicitHeight: 18 }
    }
    Component {
        id: appearance
        ColumnLayout {
            spacing: 10
            RowLayout {
                Text { Layout.fillWidth: true; text: qsTr("Application theme"); color: view.tone.ink }
                Pill { tone: view.tone; text: qsTr("Light"); selected: backend.settings.theme === "light"; onClicked: backend.setSetting("theme", "light") }
                Pill { tone: view.tone; text: qsTr("Dark"); selected: backend.settings.theme === "dark"; onClicked: backend.setSetting("theme", "dark") }
            }
            ReadingSettings { Layout.fillWidth: true; tone: view.tone }
        }
    }
    Component { id: reading; ReadingSettings { tone: view.tone } }
    Component {
        id: playback
        ColumnLayout {
            Text { text: qsTr("Generation buffer"); color: view.tone.ink }
            RowLayout {
                Slider {
                    id: buffer
                    from: 15; to: 120; stepSize: 15
                    value: backend.settings.buffer
                    Accessible.name: qsTr("Seconds of audio to generate ahead")
                    onMoved: backend.setSetting("buffer", Math.round(value))
                }
                Text { text: qsTr("%1 seconds").arg(buffer.value); color: view.tone.muted }
            }
            Text { text: qsTr("Default volume"); color: view.tone.ink }
            Slider {
                from: 0; to: 100; stepSize: 1
                value: backend.settings.volume
                Accessible.name: qsTr("Default volume")
                onMoved: backend.setSetting("volume", Math.round(value))
            }
        }
    }
    Component {
        id: narrator
        ColumnLayout {
            Text { Layout.fillWidth: true; text: qsTr("Manage your local model and default voice in Voice Studio."); wrapMode: Text.WordWrap; color: view.tone.ink }
            Pill { tone: view.tone; text: qsTr("Open Voice Studio"); onClicked: view.openStudio() }
        }
    }
    Component {
        id: hardware
        ColumnLayout {
            Text { text: qsTr("Inference device · CPU"); color: view.tone.ink; font.weight: Font.DemiBold }
            Text {
                Layout.fillWidth: true
                text: qsTr("LibreListen uses ONNX Runtime’s CPU backend for this model. It works without a dedicated graphics card.")
                wrapMode: Text.WordWrap
                color: view.tone.muted
            }
        }
    }
    Component {
        id: storage
        ColumnLayout {
            Connections {
                target: backend
                function onPrefsChanged() { view.usage = backend.cacheUsage() }
            }
            Text { text: view.usage; color: view.tone.muted }
            Text {
                Layout.fillWidth: true
                text: backend.audio.cachePath
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: view.tone.muted
            }
            Pill {
                tone: view.tone
                text: backend.audio.movingCache ? qsTr("Moving audio…") : qsTr("Move audio cache…")
                enabled: !backend.audio.busy && !backend.audio.playing
                onClicked: view.chooseCacheFolder()
            }
            RowLayout {
                Text { Layout.fillWidth: true; text: qsTr("Automatic cache limit"); color: view.tone.ink }
                ComboBox {
                    model: ["1 GiB", "2 GiB", "5 GiB", "10 GiB"]
                    currentIndex: [1, 2, 5, 10].indexOf(backend.settings.cacheLimit)
                    Accessible.name: qsTr("Automatic cache limit")
                    onActivated: index => backend.setSetting("cacheLimit", [1, 2, 5, 10][index])
                }
            }
            Pill {
                tone: view.tone
                text: qsTr("Clear unused audio")
                onClicked: { backend.clearCache(); view.usage = backend.cacheUsage() }
            }
        }
    }
    Component {
        id: access
        ColumnLayout {
            Switch { text: qsTr("High contrast"); checked: backend.settings.contrast; onToggled: backend.setSetting("contrast", checked) }
            Switch { text: qsTr("Reduced motion"); checked: backend.settings.motion; onToggled: backend.setSetting("motion", checked) }
            Text {
                Layout.fillWidth: true
                text: qsTr("Use Tab to move focus, Ctrl+O to import, and Ctrl+Shift+V to open Paste text. In the reader, F6 switches between the chapter and the playback controls. Press Enter to read the focused sentence or Space to play or pause.")
                color: view.tone.muted
                wrapMode: Text.WordWrap
            }
        }
    }
    Component {
        id: advanced
        ColumnLayout {
            Text {
                Layout.fillWidth: true
                text: qsTr("Books, pasted text, and listening progress are stored on this device.")
                wrapMode: Text.WordWrap
                color: view.tone.ink
            }
            Pill { tone: view.tone; text: qsTr("Open first-launch setup"); onClicked: view.setup() }
        }
    }
    Component {
        id: about
        ColumnLayout {
            readonly property var release: backend.updates.state
            id: releasePanel
            spacing: 8
            Text {
                text: qsTr("LibreListen %1").arg(releasePanel.release.version)
                color: view.tone.ink
                font.weight: Font.DemiBold
            }
            Text { text: qsTr("GNU GPL 3.0 or later"); color: view.tone.muted }
            Switch {
                objectName: "automaticReleaseChecks"
                text: qsTr("Automatically check GitHub for updates")
                checked: releasePanel.release.automatic
                onToggled: backend.updates.setAutomatic(checked)
            }
            RowLayout {
                Layout.fillWidth: true
                Pill {
                    objectName: "checkForUpdates"
                    tone: view.tone
                    kind: "outline"
                    text: qsTr("Check for updates")
                    enabled: !releasePanel.release.checking
                    onClicked: backend.updates.checkNow()
                }
                Pill {
                    tone: view.tone
                    kind: "text"
                    visible: !!releasePanel.release.available
                    text: qsTr("View release on GitHub")
                    onClicked: Qt.openUrlExternally(releasePanel.release.releaseUrl)
                }
            }
            Text {
                objectName: "releaseCheckStatus"
                Layout.fillWidth: true
                visible: !!text
                wrapMode: Text.WordWrap
                color: view.tone.muted
                Accessible.role: Accessible.AlertMessage
                Accessible.name: text
                text: {
                    const release = releasePanel.release
                    if (release.checking)
                        return qsTr("Checking GitHub…")
                    switch (release.result) {
                    case "current": return qsTr("No newer stable release is available.")
                    case "unavailable": return qsTr("GitHub did not return a published release. Private repositories require a read-only GitHub token.")
                    case "denied": return qsTr("GitHub denied access. Check your token and repository access.")
                    case "limited": return qsTr("GitHub has temporarily limited update checks. Try again later.")
                    case "invalid": return qsTr("GitHub returned release information LibreListen could not read.")
                    case "failed": return qsTr("Could not check GitHub. Check your connection and try again.")
                    default: return release.available ? qsTr("Version %1 is available.").arg(release.available) : ""
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Pill {
                    objectName: "openGitHubToken"
                    tone: view.tone
                    kind: "text"
                    text: qsTr("Use GitHub token…")
                    enabled: !releasePanel.release.checking
                    onClicked: githubTokenDialog.open()
                }
                Pill {
                    tone: view.tone
                    kind: "text"
                    text: qsTr("Clear session token")
                    visible: releasePanel.release.hasToken
                    enabled: !releasePanel.release.checking
                    onClicked: backend.updates.setSessionToken("")
                }
            }
            Dialog {
                id: githubTokenDialog
                modal: true
                parent: Overlay.overlay
                anchors.centerIn: parent
                width: Math.min(500, parent.width - 40)
                title: qsTr("GitHub token for this session")
                property bool invalidToken: false
                onOpened: githubToken.forceActiveFocus()
                onClosed: {
                    githubToken.clear()
                    invalidToken = false
                }
                ColumnLayout {
                    width: githubTokenDialog.availableWidth
                    Text {
                        Layout.fillWidth: true
                        color: view.tone.muted
                        wrapMode: Text.WordWrap
                        text: qsTr("For a private repository, use a token with read access to LibreListen’s repository contents.")
                    }
                    TextField {
                        id: githubToken
                        objectName: "releaseGitHubToken"
                        Layout.fillWidth: true
                        echoMode: TextInput.Password
                        inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                        Accessible.name: qsTr("GitHub token")
                    }
                    Text {
                        visible: githubTokenDialog.invalidToken
                        color: view.tone.error
                        text: qsTr("Enter a valid GitHub token.")
                    }
                }
                footer: DialogButtonBox {
                    Button { text: qsTr("Cancel"); DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
                    Button {
                        objectName: "submitGitHubToken"
                        text: qsTr("Use token and check")
                        enabled: githubToken.text.trim().length > 0
                        DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
                        onClicked: {
                            if (backend.updates.setSessionToken(githubToken.text)) {
                                githubTokenDialog.close()
                                backend.updates.checkNow()
                            } else {
                                githubTokenDialog.invalidToken = true
                            }
                        }
                    }
                }
            }
        }
    }
}
