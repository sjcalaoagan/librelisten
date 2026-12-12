import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtWebChannel
import QtWebEngine

ColumnLayout {
    id: reader
    required property QtObject tone
    signal leave()
    signal openStudio()
    signal appearance()
    signal fullscreen()
    property bool hasChapters: true
    property int matchBook: -1
    property int matchChapter: -1
    property int matchSentence: -1
    readonly property bool listening: backend.reading.mode === "listen"
    readonly property bool focused: backend.reading.mode === "focus"
    spacing: 0

    function place(force) {
        if (!chapter.ready)
            return
        const narrated = chapter.hasAudioPosition && backend.audio.chapter === backend.reading.chapter
        const reading = backend.reading.sentence || 0
        const sentence = narrated ? backend.audio.sentence : reading
        const args = [sentence, narrated ? chapter.highlight : "off", backend.reading.following,
            force, force ? reading : sentence]
        chapter.runJavaScript("window.readerPosition(" + args.map(value => JSON.stringify(value)).join(",") + ")")
        reader.showWord()
    }
    function showWord() {
        if (!chapter.ready)
            return
        const audio = backend.audio
        const mode = backend.settings.highlight
        const active = chapter.hasAudioPosition && audio.chapter === backend.reading.chapter && audio.nativeWords
            && (mode === "word" || mode === "combined")
        const range = active ? audio.word : []
        const args = [audio.sentence, range[0] ?? -1, range[1] ?? -1, active ? audio.wordSource : ""]
        chapter.runJavaScript("window.readerWord(" + args.map(value => JSON.stringify(value)).join(",") + ")")
    }
    function styleChapter() {
        if (chapter.ready)
            chapter.runJavaScript("window.readerStyle(" + JSON.stringify(backend.readerStyle) + ")")
    }
    function showMatch() {
        if (chapter.ready) {
            const sentence = backend.currentBook.id === matchBook && backend.reading.chapter === matchChapter ? matchSentence : -1
            chapter.runJavaScript("window.readerMatch(" + sentence + ")")
        }
    }
    function time(milliseconds) {
        const total = Math.max(0, Math.floor(milliseconds / 1000))
        return Math.floor(total / 60) + ":" + String(total % 60).padStart(2, "0")
    }
    function focusReadingRegion() {
        if (chapter.activeFocus || !chapter.visible || chapter.loadFailed)
            playButton.forceActiveFocus()
        else
            chapter.forceActiveFocus()
    }
    Connections {
        target: backend
        function onPrefsChanged() { reader.styleChapter() }
        function onPositionRequested(force) { reader.place(force) }
        function onChapterChanged() {
            if (backend.currentBook.id !== findPanel.bookId) {
                findField.clear()
                findPanel.results = []
                findPanel.searched = false
            }
        }
    }
    Shortcut { sequences: [StandardKey.Find]; onActivated: findPanel.open() }
    Shortcut { sequence: "F6"; onActivated: reader.focusReadingRegion() }
    QtObject {
        id: chapterBridge
        WebChannel.id: "reader"
        function ready(epoch) {
            if (chapter.url.toString().endsWith("/" + String(epoch))) {
                chapter.ready = true
                reader.styleChapter()
                reader.place(true)
                reader.showMatch()
            }
        }
        function passage(epoch, sentence) { backend.passage(epoch, sentence) }
        function manualScroll(epoch) { backend.manualScroll(epoch) }
        function readPosition(epoch, sentence) { backend.readPosition(epoch, sentence) }
        function key(epoch, action) {
            if (!chapter.url.toString().endsWith("/" + String(epoch)))
                return
            switch (action) {
            case "toggle": backend.togglePlayback(); break
            case "rewind": backend.skipSeconds(-10); break
            case "forward": backend.skipSeconds(10); break
            case "previousSentence": backend.skipSentence(-1); break
            case "nextSentence": backend.skipSentence(1); break
            case "find": findPanel.open(); break
            case "focusRegion": reader.focusReadingRegion(); break
            }
        }
    }
    WebChannel {
        id: channel
        registeredObjects: [chapterBridge]
    }
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 62
        color: reader.tone.low
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 13
            anchors.rightMargin: 13
            spacing: 5
            Pill { objectName: "leaveReader"; tone: reader.tone; kind: "text"; text: qsTr("‹ Library"); onClicked: reader.leave() }
            Pill {
                tone: reader.tone
                text: qsTr("Chapters")
                selected: reader.hasChapters && !reader.focused
                onClicked: {
                    if (reader.focused)
                        backend.setReaderMode("read")
                    reader.hasChapters = !reader.hasChapters
                }
            }
            Text {
                Layout.fillWidth: true
                Layout.leftMargin: 8
                text: backend.currentBook.title || ""
                textFormat: Text.PlainText
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                color: reader.tone.ink
                font.weight: Font.DemiBold
            }
            Repeater {
                model: [{id: "read", name: qsTr("Read & listen")}, {id: "listen", name: qsTr("Listen only")}, {id: "focus", name: qsTr("Focus")}]
                Pill {
                    required property var modelData
                    tone: reader.tone
                    text: modelData.name
                    kind: "flat"
                    selected: backend.reading.mode === modelData.id
                    Accessible.description: selected ? qsTr("Current reader mode") : ""
                    onClicked: backend.setReaderMode(modelData.id)
                }
            }
            Pill {
                objectName: "findBook"
                tone: reader.tone
                kind: "text"
                text: qsTr("Find")
                Accessible.name: qsTr("Find in book")
                onClicked: findPanel.open()
            }
            Pill { tone: reader.tone; kind: "outline"; text: "Aa"; Accessible.name: qsTr("Reading appearance"); onClicked: reader.appearance() }
            Pill {
                tone: reader.tone
                text: backend.reading.bookmarked ? "◆" : "◇"
                kind: "flat"
                selected: !!backend.reading.bookmarked
                Accessible.name: backend.reading.bookmarked ? qsTr("Remove bookmark") : qsTr("Bookmark passage")
                onClicked: backend.bookmark()
            }
            Pill { tone: reader.tone; text: "⛶"; kind: "flat"; Accessible.name: qsTr("Toggle fullscreen"); onClicked: reader.fullscreen() }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: 0
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 221
            visible: reader.hasChapters && !reader.focused
            color: reader.tone.low
            ScrollView {
                id: contents
                anchors.fill: parent
                anchors.margins: 9
                clip: true
                contentWidth: availableWidth
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ColumnLayout {
                    width: contents.availableWidth
                    spacing: 6
                    Text { Layout.margins: 8; text: qsTr("Chapters"); color: reader.tone.muted; font.weight: Font.DemiBold }
                    Repeater {
                        model: backend.chapterList
                        Pill {
                            required property int index
                            required property string modelData
                            Layout.fillWidth: true
                            Layout.preferredWidth: 0
                            tone: reader.tone
                            text: (index + 1) + "  " + modelData
                            kind: "flat"
                            leftAligned: true
                            wrapText: true
                            selected: backend.reading.chapter === index
                            onClicked: backend.jumpTo(index, 0)
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 0
                        Layout.margins: 8
                        text: qsTr("%1% of book\n%2% of chapter").arg(backend.reading.progress || 0).arg(backend.reading.chapterProgress || 0)
                        color: reader.tone.muted
                        wrapMode: Text.WordWrap
                    }
                    ProgressBar {
                        Layout.fillWidth: true
                        Layout.leftMargin: 8
                        Layout.rightMargin: 8
                        value: (backend.reading.progress || 0) / 100
                        Accessible.name: qsTr("Book progress")
                    }
                    Text {
                        Layout.margins: 8
                        visible: (backend.reading.bookmarks || []).length > 0
                        text: qsTr("Bookmarks")
                        color: reader.tone.muted
                        font.weight: Font.DemiBold
                    }
                    Repeater {
                        model: backend.reading.bookmarks || []
                        Pill {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredWidth: 0
                            tone: reader.tone
                            kind: "flat"
                            leftAligned: true
                            wrapText: true
                            text: qsTr("Chapter %1, passage %2").arg(modelData.chapter + 1).arg(modelData.sentence + 1)
                            onClicked: backend.jumpTo(modelData.chapter, modelData.sentence)
                        }
                    }
                }
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Rectangle { anchors.fill: parent; color: backend.readerStyle.paper }
            WebEngineView {
                id: chapter
                objectName: "chapterWebView"
                property bool ready: false
                property bool loadFailed: false
                readonly property bool hasAudioPosition: ["Playing", "Paused", "Buffering", "Generating"].includes(backend.audio.status)
                readonly property string highlight: {
                    if (!hasAudioPosition)
                        return "off"
                    const mode = backend.settings.highlight
                    if (mode === "combined" || (mode === "word" && !backend.audio.nativeWords))
                        return "sentence"
                    return mode === "word" ? "off" : mode
                }
                readonly property string wordKey: JSON.stringify([backend.audio.chapter, backend.audio.sentence,
                    backend.audio.word, backend.audio.nativeWords, backend.settings.highlight, backend.reading.chapter])
                onWordKeyChanged: reader.showWord()
                anchors.fill: parent
                visible: !reader.listening
                backgroundColor: backend.readerStyle.paper
                profile: readerProfile
                webChannel: channel
                url: backend.chapterUrl
                onUrlChanged: {
                    ready = false
                    loadFailed = false
                }
                onHighlightChanged: reader.place(false)
                onContextMenuRequested: request => {
                    if (!request.selectedText)
                        request.accepted = true
                }
                onLoadingChanged: request => {
                    if (request.url.toString() === url.toString())
                        loadFailed = request.status === WebEngineView.LoadFailedStatus
                }
            }
            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(parent.width - 38, 460)
                visible: chapter.visible && chapter.loadFailed
                Text {
                    Layout.fillWidth: true
                    text: qsTr("This chapter could not open. Try loading it again, or return to your library.")
                    color: backend.readerStyle.ink
                    wrapMode: Text.WordWrap
                    Accessible.role: Accessible.AlertMessage
                }
                Pill {
                    tone: reader.tone
                    kind: "outline"
                    text: qsTr("Reload chapter")
                    onClicked: chapter.reload()
                }
            }
            Pill {
                anchors.top: parent.top
                anchors.right: parent.right
                anchors.margins: 12
                visible: !reader.listening && !backend.reading.following && (backend.audio.playing || backend.audio.duration > 0)
                tone: reader.tone
                text: qsTr("Return to narration")
                kind: "primary"
                onClicked: { chapter.forceActiveFocus(); backend.followNarration() }
            }
            ColumnLayout {
                visible: reader.listening
                width: Math.min(parent.width - 38, 610)
                anchors.centerIn: parent
                spacing: 12
                BookArt {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: 188
                    Layout.preferredHeight: 245
                    tone: reader.tone
                    book: backend.currentBook
                }
                Text {
                    Layout.fillWidth: true
                    text: backend.currentBook.title || ""
                    textFormat: Text.PlainText
                    wrapMode: Text.WordWrap
                    horizontalAlignment: Text.AlignHCenter
                    font.family: "Georgia"
                    font.pixelSize: 35
                    color: backend.readerStyle.ink
                }
                Text {
                    Layout.fillWidth: true
                    text: backend.chapterList[backend.audio.chapter] || ""
                    textFormat: Text.PlainText
                    horizontalAlignment: Text.AlignHCenter
                    color: backend.readerStyle.muted
                }
            }
        }
    }
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 104
        color: reader.tone.low
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 13
            anchors.rightMargin: 13
            spacing: 8
            ColumnLayout {
                Layout.preferredWidth: 155
                Layout.maximumWidth: 185
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    color: reader.tone.ink
                    text: backend.chapterList[backend.audio.chapter] || ""
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    font.weight: Font.DemiBold
                }
                Text { color: reader.tone.muted; text: backend.audio.status; font.pixelSize: 12; Accessible.name: qsTr("Playback state: %1").arg(text) }
                Text {
                    objectName: "timingQuality"
                    color: reader.tone.muted
                    font.pixelSize: 12
                    visible: backend.settings.highlight !== "off"
                    text: backend.audio.nativeWords ? qsTr("Native word timing")
                        : ["word", "combined"].includes(backend.settings.highlight) ? qsTr("Sentence timing fallback")
                        : qsTr("Passage %1").arg((backend.audio.sentence || 0) + 1)
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    spacing: 3
                    Pill { tone: reader.tone; kind: "flat"; text: "|‹"; Accessible.name: qsTr("Previous sentence"); onClicked: backend.skipSentence(-1) }
                    Pill { tone: reader.tone; kind: "flat"; text: "−10"; Accessible.name: qsTr("Rewind ten seconds"); onClicked: backend.skipSeconds(-10) }
                    Pill {
                        id: playButton
                        objectName: "playButton"
                        tone: reader.tone
                        kind: "primary"
                        text: backend.audio.playing ? qsTr("Pause") : qsTr("Play")
                        onClicked: {
                            backend.togglePlayback()
                            reader.place(false)
                        }
                    }
                    Pill { tone: reader.tone; kind: "flat"; text: "+10"; Accessible.name: qsTr("Skip forward ten seconds"); onClicked: backend.skipSeconds(10) }
                    Pill { tone: reader.tone; kind: "flat"; text: "›|"; Accessible.name: qsTr("Next sentence"); onClicked: backend.skipSentence(1) }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: reader.time(seek.pressed ? seek.value : backend.audio.windowPosition); color: reader.tone.muted; font.pixelSize: 12 }
                    Slider {
                        id: seek
                        objectName: "narrationSeek"
                        property int requestedPosition: -1
                        Layout.fillWidth: true
                        from: 0
                        to: Math.max(1, backend.audio.windowDuration)
                        enabled: backend.audio.windowDuration > 0
                        Accessible.name: backend.audio.fullChapter ? qsTr("Chapter playback position") : qsTr("Position within cached chapter audio")
                        Binding { target: seek; property: "value"; value: backend.audio.windowPosition; when: !seek.pressed; restoreMode: Binding.RestoreNone }
                        onMoved: {
                            if (pressed)
                                requestedPosition = Math.round(value)
                            else
                                backend.seekWindow(Math.round(value))
                        }
                        onPressedChanged: {
                            if (!pressed && requestedPosition >= 0) {
                                backend.seekWindow(requestedPosition)
                                requestedPosition = -1
                            }
                        }
                    }
                    Text { text: reader.time(backend.audio.windowDuration); color: reader.tone.muted; font.pixelSize: 12 }
                }
                Label {
                    Layout.alignment: Qt.AlignHCenter
                    visible: backend.audio.windowDuration > 0
                    text: backend.audio.fullChapter ? qsTr("Chapter audio") : qsTr("Cached audio")
                    color: reader.tone.muted
                    font.pixelSize: 11
                }
            }
            ComboBox {
                id: voice
                visible: !backend.audio.remoteName
                textRole: "name"
                model: backend.voices
                currentIndex: backend.voices.findIndex(voice => voice.id === backend.settings.voice)
                Accessible.name: qsTr("Narrator")
                onActivated: index => backend.setSetting("voice", backend.voices[index].id)
            }
            Pill {
                Layout.maximumWidth: 155
                visible: !!backend.audio.remoteName
                tone: reader.tone
                kind: "outline"
                text: backend.audio.remoteVoice
                Accessible.name: qsTr("Remote narrator %1").arg(text)
                ToolTip.visible: hovered
                ToolTip.text: backend.audio.remoteName
                onClicked: reader.openStudio()
            }
            ComboBox {
                model: ["0.75×", "1×", "1.25×", "1.5×", "2×"]
                currentIndex: [0.75, 1, 1.25, 1.5, 2].indexOf(backend.settings.speed)
                Accessible.name: qsTr("Playback speed")
                onActivated: index => backend.setSetting("speed", [0.75, 1, 1.25, 1.5, 2][index])
            }
            Pill { tone: reader.tone; text: "⋯"; Accessible.name: qsTr("Playback options"); onClicked: options.open() }
        }
        Menu {
            id: options
            x: parent.width - width - 12
            y: -height
            MenuItem { text: qsTr("Voice Studio"); onTriggered: reader.openStudio() }
            MenuItem { text: qsTr("Volume…"); onTriggered: volumePopup.open() }
            MenuItem { text: qsTr("Sleep timer…"); onTriggered: sleepPopup.open() }
            MenuSeparator {}
            MenuItem { text: qsTr("Download this chapter"); onTriggered: backend.downloadAudio(false) }
            MenuItem { text: qsTr("Download this book"); onTriggered: backend.downloadAudio(true) }
            MenuItem { visible: backend.audio.downloadActive; text: qsTr("Cancel download"); onTriggered: backend.cancelDownload() }
            MenuItem {
                visible: backend.audio.remoteAllowed
                text: qsTr("Revoke speech API access for this book")
                onTriggered: backend.revokeRemoteSpeech()
            }
        }
        Popup {
            id: volumePopup
            x: parent.width - width - 12
            y: -height
            padding: 12
            contentItem: Slider {
                from: 0; to: 100; stepSize: 1
                value: backend.settings.volume
                Accessible.name: qsTr("Volume")
                onMoved: backend.setSetting("volume", Math.round(value))
            }
        }
        Menu {
            id: sleepPopup
            x: parent.width - width - 12
            y: -height
            MenuItem { text: qsTr("Turn timer off"); onTriggered: backend.sleepTimer(0) }
            MenuItem { text: qsTr("Pause in 15 minutes"); onTriggered: backend.sleepTimer(15) }
            MenuItem { text: qsTr("Pause in 30 minutes"); onTriggered: backend.sleepTimer(30) }
            MenuItem { text: qsTr("Pause in 60 minutes"); onTriggered: backend.sleepTimer(60) }
        }
    }
    Rectangle {
        Layout.fillWidth: true
        visible: backend.audio.downloadTotal > 0
        color: reader.tone.sage
        implicitHeight: 28
        Text {
            anchors.centerIn: parent
            color: reader.tone.sageText
            text: backend.audio.downloadActive ? qsTr("Preparing offline audio · %1 of %2 · %3").arg(backend.audio.downloadDone).arg(backend.audio.downloadTotal).arg(backend.audio.downloadSize)
                : qsTr("Offline audio ready · %1").arg(backend.audio.downloadSize)
        }
    }
    Dialog {
        id: findPanel
        objectName: "findInBookDialog"
        property var results: []
        property int bookId: -1
        property bool searched: false
        property bool truncated: false
        title: qsTr("Find in book")
        modal: true
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(reader.width - 38, 588)
        standardButtons: Dialog.Close
        onOpened: {
            bookId = backend.currentBook.id
            findField.forceActiveFocus()
            findField.selectAll()
        }

        function search() {
            if (!findField.text.trim())
                return
            const found = backend.findInBook(findField.text)
            results = found.matches
            truncated = found.truncated
            searched = true
        }

        ColumnLayout {
            width: findPanel.availableWidth
            spacing: 8
            RowLayout {
                Layout.fillWidth: true
                TextField {
                    id: findField
                    objectName: "findBookQuery"
                    Layout.fillWidth: true
                    Accessible.name: qsTr("Search text in this book")
                    placeholderText: qsTr("Word or phrase")
                    maximumLength: 200
                    onAccepted: findPanel.search()
                    onTextEdited: {
                        findPanel.searched = false
                        findPanel.results = []
                    }
                }
                Pill {
                    objectName: "submitFindBook"
                    tone: reader.tone
                    kind: "primary"
                    text: qsTr("Search")
                    enabled: findField.text.trim().length > 0
                    onClicked: findPanel.search()
                }
            }
            Label {
                visible: findPanel.searched
                text: !findPanel.results.length ? qsTr("No matching passages")
                    : findPanel.truncated ? qsTr("Showing the first %1 matching passages").arg(findPanel.results.length)
                    : findPanel.results.length === 1 ? qsTr("1 matching passage")
                    : qsTr("%1 matching passages").arg(findPanel.results.length)
                color: reader.tone.muted
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(300, findPanel.results.length * 64)
                visible: findPanel.results.length > 0
                clip: true
                contentWidth: availableWidth
                ListView {
                    objectName: "findBookResults"
                    model: findPanel.results
                    spacing: 3
                    delegate: ItemDelegate {
                        required property int index
                        required property var modelData
                        objectName: "findBookResult" + index
                        width: ListView.view.width
                        implicitHeight: 61
                        Accessible.name: modelData.title + ". " + modelData.excerpt
                        contentItem: ColumnLayout {
                            spacing: 1
                            Label {
                                Layout.fillWidth: true
                                text: modelData.title
                                textFormat: Text.PlainText
                                elide: Text.ElideRight
                                font.weight: Font.DemiBold
                                color: reader.tone.ink
                            }
                            Label {
                                Layout.fillWidth: true
                                text: modelData.excerpt
                                textFormat: Text.PlainText
                                elide: Text.ElideRight
                                color: reader.tone.muted
                            }
                        }
                        onClicked: {
                            reader.matchBook = backend.currentBook.id
                            reader.matchChapter = modelData.chapter
                            reader.matchSentence = modelData.sentence
                            findPanel.close()
                            if (reader.listening)
                                backend.setReaderMode("read")
                            backend.jumpTo(modelData.chapter, modelData.sentence)
                            reader.showMatch()
                            chapter.forceActiveFocus()
                        }
                    }
                }
            }
        }
    }
}
