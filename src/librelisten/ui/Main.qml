import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: window
    objectName: "libreListenWindow"
    width: 1320
    height: 850
    minimumWidth: 900
    minimumHeight: 630
    visible: true
    title: qsTr("LibreListen")
    color: theme.surface
    property string screen: "Home"
    property var activeDetails: ({})
    property var deleteTarget: ({})
    readonly property bool narrow: width < 1080
    palette.window: theme.surface
    palette.windowText: theme.ink
    palette.base: theme.surface
    palette.alternateBase: theme.low
    palette.text: theme.ink
    palette.button: theme.panel
    palette.buttonText: theme.ink
    palette.highlight: theme.primary
    palette.highlightedText: theme.primaryText
    palette.mid: theme.outline

    Theme {
        id: theme
        dark: backend.settings.theme === "dark"
        contrast: backend.settings.contrast
    }

    header: Rectangle {
        objectName: "releaseNotice"
        visible: backend.updates.state.showNotice
        implicitHeight: updateActions.implicitHeight + 14
        color: theme.raised
        RowLayout {
            id: updateActions
            anchors.fill: parent
            anchors.margins: 7
            anchors.leftMargin: 17
            spacing: 10
            Text {
                Layout.fillWidth: true
                text: qsTr("LibreListen %1 is available").arg(backend.updates.state.available)
                wrapMode: Text.WordWrap
                color: theme.ink
                Accessible.role: Accessible.AlertMessage
                Accessible.name: text
            }
            Pill {
                tone: theme
                kind: "outline"
                text: qsTr("View release on GitHub")
                onClicked: Qt.openUrlExternally(backend.updates.state.releaseUrl)
            }
            Pill {
                objectName: "dismissReleaseNotice"
                tone: theme
                kind: "text"
                text: qsTr("Dismiss")
                Accessible.name: qsTr("Dismiss update notification")
                onClicked: backend.updates.dismissNotice()
            }
        }
    }

    function goto(destination) {
        if (screen === "Reader" && destination !== "Reader")
            backend.leaveReader()
        screen = destination
    }


    RowLayout {
        anchors.fill: parent
        spacing: 0
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: window.narrow ? 79 : 218
            visible: window.screen !== "Reader"
            color: theme.low
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: window.narrow ? 8 : 15
                spacing: 7
                RowLayout {
                    Layout.topMargin: 17
                    Layout.bottomMargin: 28
                    Layout.alignment: window.narrow ? Qt.AlignHCenter : Qt.AlignLeft
                    Layout.leftMargin: window.narrow ? 0 : 7
                    spacing: 8
                    Rectangle {
                        implicitWidth: 37
                        implicitHeight: 37
                        radius: 13
                        color: theme.dark ? theme.raised : theme.blushText
                        Image {
                            objectName: "appLogo"
                            anchors.fill: parent
                            source: "logo.png"
                            fillMode: Image.PreserveAspectFit
                            mipmap: true
                        }
                    }
                    Text {
                        visible: !window.narrow
                        text: "LibreListen"
                        color: theme.ink
                        font.pixelSize: 21
                        font.weight: Font.Bold
                    }
                }
                Repeater {
                    model: [
                        {name: "Home", label: qsTr("Home"), icon: "⌂"},
                        {name: "Library", label: qsTr("Library"), icon: "▤"},
                        {name: "Voice Studio", label: qsTr("Voice Studio"), icon: "≋"},
                        {name: "Settings", label: qsTr("Settings"), icon: "⚙"}
                    ]
                    Pill {
                        required property var modelData
                        Layout.fillWidth: true
                        tone: theme
                        kind: "flat"
                        text: window.narrow ? modelData.icon : modelData.icon + "  " + modelData.label
                        Accessible.name: modelData.label
                        Accessible.description: selected ? qsTr("Current destination") : ""
                        leftAligned: !window.narrow
                        selected: window.screen === modelData.name
                        ToolTip.visible: window.narrow && hovered
                        ToolTip.text: modelData.label
                        onClicked: window.goto(modelData.name)
                    }
                }
                Item { Layout.fillHeight: true }
                Pill {
                    Layout.fillWidth: true
                    tone: theme
                    kind: "flat"
                    text: window.narrow ? (theme.dark ? "☼" : "☾") : (theme.dark ? qsTr("☼  Light theme") : qsTr("☾  Dark theme"))
                    Accessible.name: theme.dark ? qsTr("Switch to light theme") : qsTr("Switch to dark theme")
                    leftAligned: !window.narrow
                    onClicked: backend.setSetting("theme", theme.dark ? "light" : "dark")
                }
            }
            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: theme.border }
        }

        Loader {
            id: screenLoader
            objectName: "screenLoader"
            Layout.fillWidth: true
            Layout.fillHeight: true
            sourceComponent: window.screen === "Reader" ? readerScreen :
                window.screen === "Voice Studio" ? voiceScreen :
                window.screen === "Settings" ? settingsScreen : libraryScreen
        }
    }

    Component {
        id: libraryScreen
        LibraryView {
            tone: theme
            home: window.screen === "Home"
            onAskImport: files.open()
            onAskPaste: paste.open()
            onOpenStudio: window.goto("Voice Studio")
            onOpenLibrary: window.goto("Library")
            onAskCollection: newCollection.open()
            onAskDelete: book => {
                window.deleteTarget = book
                removePrompt.open()
            }
            onDetails: book => {
                window.activeDetails = book
                detailTitle.text = book.title
                detailAuthor.text = book.author
                detailCollections.text = book.collections.join(", ")
                details.open()
            }
        }
    }
    Component {
        id: readerScreen
        ReaderView {
            tone: theme
            onLeave: window.goto("Library")
            onOpenStudio: window.goto("Voice Studio")
            onAppearance: readerAppearance.open()
            onFullscreen: window.visibility === Window.FullScreen ? window.showNormal() : window.showFullScreen()
        }
    }
    Component {
        id: voiceScreen
        VoiceStudio {
            tone: theme
            onChooseModelFolder: modelFolder.open()
            onConfirmInstall: installPrompt.open()
            onConfirmRemove: removeModelPrompt.open()
        }
    }
    Component {
        id: settingsScreen
        SettingsView {
            tone: theme
            onOpenStudio: window.goto("Voice Studio")
            onSetup: { welcome.step = 0; welcome.open() }
            onChooseCacheFolder: cacheFolder.open()
        }
    }

    Shortcut { sequences: [StandardKey.Open]; enabled: !paste.visible && !details.visible; onActivated: files.open() }
    Shortcut { sequence: "Ctrl+Shift+V"; enabled: !paste.visible && !details.visible; onActivated: paste.open() }

    FileDialog {
        id: files
        objectName: "importFilesDialog"
        title: qsTr("Import books and documents")
        fileMode: FileDialog.OpenFiles
        nameFilters: [qsTr("Readable documents (*.epub *.txt *.md *.markdown)")]
        onAccepted: backend.importFiles(selectedFiles)
    }
    FolderDialog {
        id: modelFolder
        title: qsTr("Select the folder with the Kokoro ONNX and voice files")
        onAccepted: backend.importModel(selectedFolder)
    }

    FolderDialog {
        id: cacheFolder
        title: qsTr("Choose a folder for LibreListen’s audio cache")
        onAccepted: backend.moveCache(selectedFolder)
    }

    Dialog {
        id: paste
        objectName: "pasteDialog"
        title: qsTr("Paste text to read")
        modal: true
        width: Math.min(window.width - 48, 620)
        anchors.centerIn: parent
        onOpened: pastedText.forceActiveFocus()

        ColumnLayout {
            width: paste.availableWidth
            spacing: 9
            Text {
                Layout.fillWidth: true
                text: qsTr("Paste from your clipboard or type directly. The text is saved in your local library.")
                color: theme.muted
                wrapMode: Text.WordWrap
            }
            TextField {
                id: pastedTitle
                objectName: "pasteTitle"
                Layout.fillWidth: true
                placeholderText: qsTr("Title (optional)")
                Accessible.name: placeholderText
                maximumLength: 200
                selectByMouse: true
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: 220
                TextArea {
                    id: pastedText
                    objectName: "pasteText"
                    placeholderText: qsTr("Paste your text here")
                    Accessible.name: placeholderText
                    wrapMode: TextEdit.Wrap
                    selectByMouse: true
                    textFormat: TextEdit.PlainText
                }
            }
            Text {
                visible: pastedText.length > 500000
                text: qsTr("Paste up to 500,000 characters at a time.")
                color: theme.error
            }
            RowLayout {
                Layout.fillWidth: true
                Pill { tone: theme; text: qsTr("Paste from clipboard"); kind: "outline"; onClicked: { pastedText.forceActiveFocus(); pastedText.paste() } }
                Item { Layout.fillWidth: true }
                Pill { tone: theme; kind: "text"; text: qsTr("Cancel"); onClicked: paste.close() }
                Pill {
                    objectName: "openPastedText"
                    tone: theme
                    kind: "primary"
                    text: backend.importingDocument ? qsTr("Opening…") : qsTr("Open in reader")
                    enabled: !backend.importingDocument && pastedText.length <= 500000 && pastedText.text.trim().length > 0
                    onClicked: backend.pasteText(pastedTitle.text, pastedText.text)
                }
            }
        }
    }

    Dialog {
        id: details
        title: qsTr("Book details")
        modal: true
        width: Math.min(window.width - 48, 525)
        anchors.centerIn: parent
        ColumnLayout {
            width: details.availableWidth
            spacing: 8
            Text {
                Layout.fillWidth: true
                text: (window.activeDetails.format || "") + " · " + qsTr("%1 chapters").arg(window.activeDetails.chapter_count || 1)
                textFormat: Text.PlainText
                color: theme.muted
            }
            TextField { id: detailTitle; Layout.fillWidth: true; placeholderText: qsTr("Title"); Accessible.name: placeholderText; maximumLength: 200 }
            TextField { id: detailAuthor; Layout.fillWidth: true; placeholderText: qsTr("Author"); Accessible.name: placeholderText; maximumLength: 200 }
            TextField { id: detailCollections; Layout.fillWidth: true; placeholderText: qsTr("Collections, separated by commas"); Accessible.name: placeholderText }
            RowLayout {
                Pill {
                    tone: theme
                    text: qsTr("Delete book…")
                    kind: "text"
                    onClicked: {
                        window.deleteTarget = window.activeDetails
                        removePrompt.open()
                    }
                }
                Item { Layout.fillWidth: true }
                Pill {
                    tone: theme
                    text: qsTr("Save details")
                    kind: "outline"
                    enabled: detailTitle.text.trim().length > 0
                    onClicked: {
                        backend.editBook(window.activeDetails.id, detailTitle.text, detailAuthor.text, detailCollections.text)
                        details.close()
                    }
                }
                Pill {
                    tone: theme
                    text: qsTr("Read")
                    kind: "primary"
                    onClicked: {
                        details.close()
                        backend.openBook(window.activeDetails.id)
                    }
                }
            }
        }
    }

    Dialog {
        id: newCollection
        objectName: "newCollectionDialog"
        title: qsTr("New collection")
        modal: true
        width: Math.min(window.width - 48, 430)
        anchors.centerIn: parent
        onOpened: {
            collectionName.clear()
            collectionName.forceActiveFocus()
        }
        function save() {
            if (backend.createCollection(collectionName.text))
                close()
        }
        ColumnLayout {
            width: newCollection.availableWidth
            spacing: 9
            TextField {
                id: collectionName
                objectName: "collectionName"
                Layout.fillWidth: true
                placeholderText: qsTr("Collection name")
                Accessible.name: placeholderText
                maximumLength: 80
                onAccepted: newCollection.save()
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                Pill { tone: theme; kind: "text"; text: qsTr("Cancel"); onClicked: newCollection.close() }
                Pill {
                    objectName: "saveCollection"
                    tone: theme
                    kind: "primary"
                    text: qsTr("Create")
                    enabled: collectionName.text.trim().length > 0
                    onClicked: newCollection.save()
                }
            }
        }
    }
    Dialog {
        id: removePrompt
        objectName: "deleteBookDialog"
        title: qsTr("Delete this book?")
        modal: true
        width: Math.min(window.width - 48, 500)
        anchors.centerIn: parent
        onOpened: cancelDelete.forceActiveFocus()
        ColumnLayout {
            width: removePrompt.availableWidth
            spacing: 12
            Label {
                Layout.fillWidth: true
                text: window.deleteTarget.title || ""
                textFormat: Text.PlainText
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
                color: theme.ink
            }
            Label {
                Layout.fillWidth: true
                text: window.deleteTarget.format === "Pasted text"
                    ? qsTr("This deletes the saved text, reading progress, bookmarks, and downloaded narration from LibreListen.")
                    : qsTr("This removes the library copy, reading progress, bookmarks, and downloaded narration. Your original file stays on your device.")
                wrapMode: Text.WordWrap
                color: theme.muted
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                Pill {
                    id: cancelDelete
                    objectName: "cancelDeleteBook"
                    tone: theme
                    text: qsTr("Cancel")
                    kind: "outline"
                    onClicked: removePrompt.close()
                }
                Pill {
                    objectName: "confirmDeleteBook"
                    tone: theme
                    text: qsTr("Delete book")
                    kind: "danger"
                    onClicked: {
                        if (backend.removeBook(window.deleteTarget.id)) {
                            removePrompt.close()
                            details.close()
                            if (window.screen === "Library" && screenLoader.item)
                                Qt.callLater(screenLoader.item.focusSearch)
                        }
                    }
                }
            }
        }
    }
    Dialog {
        id: remotePermission
        objectName: "remoteSpeechPermission"
        title: qsTr("Allow this book to use a speech API?")
        modal: true
        anchors.centerIn: parent
        width: Math.min(window.width - 48, 500)
        property var request: ({})
        ColumnLayout {
            width: remotePermission.availableWidth
            spacing: 10
            Text {
                Layout.fillWidth: true
                text: qsTr("LibreListen will send passages from “%1” to %2 as it generates audio. Access lasts for this session and can be revoked from the player menu.")
                    .arg(remotePermission.request.title ?? "").arg(remotePermission.request.name ?? "")
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: theme.ink
            }
            Text {
                Layout.fillWidth: true
                text: remotePermission.request.base ?? ""
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: theme.muted
            }
        }
        footer: DialogButtonBox {
            Button {
                objectName: "denyRemoteSpeech"
                text: qsTr("Cancel")
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
            Button {
                objectName: "allowRemoteSpeech"
                text: qsTr("Allow for this session")
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
        }
        onAccepted: backend.allowRemoteSpeech(request)
    }
    Dialog {
        id: installPrompt
        title: qsTr("Download Kokoro?")
        modal: true
        width: Math.min(window.width - 48, 480)
        anchors.centerIn: parent
        standardButtons: Dialog.Ok | Dialog.Cancel
        Label {
            width: installPrompt.availableWidth
            text: qsTr("Download about %1 MiB of model and voice data from the Kokoro ONNX GitHub release. After installation, narration runs offline.").arg(backend.audio.modelSize)
            wrapMode: Text.WordWrap
            color: theme.muted
        }
        onAccepted: backend.installModel()
    }
    Dialog {
        id: removeModelPrompt
        title: qsTr("Remove Kokoro from this device?")
        modal: true
        width: Math.min(window.width - 48, 460)
        anchors.centerIn: parent
        standardButtons: Dialog.Yes | Dialog.Cancel
        Label {
            width: removeModelPrompt.availableWidth
            text: qsTr("Your books and downloaded audio stay on this device.")
            wrapMode: Text.WordWrap
            color: theme.muted
        }
        onAccepted: backend.removeModel()
    }
    Dialog {
        id: readerAppearance
        title: qsTr("Reading appearance")
        modal: true
        width: Math.min(window.width - 48, 600)
        height: Math.min(window.height - 52, 740)
        anchors.centerIn: parent
        standardButtons: Dialog.Close
        ScrollView {
            anchors.fill: parent
            contentWidth: availableWidth
            clip: true
            ReadingSettings { width: parent.width; tone: theme }
        }
    }

    Dialog {
        id: welcome
        objectName: "welcomeDialog"
        property int step: 0
        modal: true
        title: step === 0 ? qsTr("Make time for a good book.") :
            step === 1 ? qsTr("Choose a narrator.") : qsTr("Bring your first book.")
        width: Math.min(window.width - 48, 560)
        anchors.centerIn: parent
        function finish() {
            backend.setSetting("onboarded", true)
            close()
        }
        ColumnLayout {
            width: welcome.availableWidth
            spacing: 12
            Text { text: qsTr("Step %1 of 3").arg(welcome.step + 1); color: theme.primary; font.weight: Font.DemiBold }
            Text {
                Layout.fillWidth: true
                text: [
                    qsTr("Bring your own books and read offline. You can listen with a narrator whenever you are ready."),
                    qsTr("Kokoro runs on this computer after a one-time model download. You can read without installing a voice."),
                    qsTr("Import an EPUB, TXT, or Markdown file, or paste text directly into the reader.")
                ][welcome.step]
                color: theme.muted
                wrapMode: Text.WordWrap
            }
            RowLayout {
                Layout.fillWidth: true
                Pill { tone: theme; kind: "text"; text: qsTr("Exit setup"); onClicked: welcome.finish() }
                Item { Layout.fillWidth: true }
                Pill {
                    visible: welcome.step > 0
                    tone: theme
                    kind: "text"
                    text: qsTr("Back")
                    onClicked: welcome.step--
                }
                Pill {
                    visible: welcome.step === 1
                    tone: theme
                    text: qsTr("Voice Studio")
                    onClicked: { welcome.finish(); window.goto("Voice Studio") }
                }
                Pill {
                    visible: welcome.step === 2
                    tone: theme
                    text: qsTr("Paste text")
                    onClicked: { welcome.finish(); paste.open() }
                }
                Pill {
                    tone: theme
                    kind: "primary"
                    text: [qsTr("Get started"), qsTr("Set up later"), qsTr("Import a book")][welcome.step]
                    onClicked: {
                        if (welcome.step < 2)
                            welcome.step++
                        else {
                            welcome.finish()
                            files.open()
                        }
                    }
                }
            }
        }
    }

    Rectangle {
        id: toast
        z: 10
        anchors.bottom: parent.bottom
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottomMargin: 14
        width: Math.min(window.width - 30, toastContents.implicitWidth + 24)
        height: toastContents.implicitHeight + 15
        visible: false
        radius: 16
        color: theme.raised
        border.color: theme.outline
        RowLayout {
            id: toastContents
            anchors.fill: parent
            anchors.margins: 8
            Text {
                id: toastLabel
                Layout.fillWidth: true
                Layout.maximumWidth: 550
                color: theme.ink
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
                Accessible.role: Accessible.AlertMessage
            }
            Pill { tone: theme; kind: "text"; text: qsTr("Dismiss"); onClicked: toast.visible = false }
        }
        Timer { id: toastTimer; interval: 9000; onTriggered: toast.visible = false }
    }
    Connections {
        target: backend
        function onRemoteConsentRequested(request) {
            if (window.screen === "Reader") {
                remotePermission.request = request
                remotePermission.open()
            }
        }
        function onPageRequested(destination) {
            window.goto(destination)
            if (destination === "Reader" && paste.visible) {
                pastedText.clear()
                pastedTitle.clear()
                paste.close()
            }
        }
        function onMessage(message) {
            toastLabel.text = message
            toast.visible = true
            toastTimer.restart()
        }
    }

    Component.onCompleted: {
        if (!backend.settings.onboarded)
            Qt.callLater(welcome.open)
    }
}
