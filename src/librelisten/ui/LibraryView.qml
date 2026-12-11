import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: view
    required property QtObject tone
    property bool home: false
    property string selectedCollection: ""
    signal askImport()
    signal askPaste()
    signal details(var book)
    signal askDelete(var book)
    signal askCollection()
    function focusSearch() { search.forceActiveFocus() }
    signal openStudio()
    signal openLibrary()
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    readonly property var recent: backend.books.filter(book => book.opened).slice(0, 4)
    readonly property var shown: {
        if (home)
            return recent
        const words = search.text.trim().toLocaleLowerCase()
        const format = filter.currentText
        const collection = view.selectedCollection
        let rows = backend.books.filter(book => (book.title + " " + book.author).toLocaleLowerCase().includes(words)
            && (format === qsTr("All books") || format === book.format
                || (format === qsTr("Finished") && book.finished)
                || (format === qsTr("In progress") && book.opened && !book.finished))
            && (!collection || book.collections.includes(collection)))
        if (sort.currentIndex === 1)
            rows.sort((first, second) => first.title.localeCompare(second.title))
        if (sort.currentIndex === 2)
            rows.sort((first, second) => first.author.localeCompare(second.author))
        if (sort.currentIndex === 3)
            rows.sort((first, second) => second.added.localeCompare(first.added) || second.id - first.id)
        if (sort.currentIndex === 4)
            rows.sort((first, second) => second.progress - first.progress)
        return rows
    }

    ColumnLayout {
        width: view.availableWidth - 68
        x: 34
        spacing: 21
        Item { implicitHeight: 17 }
        RowLayout {
            Layout.fillWidth: true
            spacing: 15
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 3
                Text {
                    text: view.home ? qsTr("Your reading room") : qsTr("Library")
                    font.pixelSize: 50
                    font.weight: Font.Bold
                    color: view.tone.ink
                }
                Text {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    text: view.home ? qsTr("Pick up a book or settle in with a familiar voice.") : qsTr("Find and organize the books on this device.")
                    color: view.tone.muted
                }
            }
            Pill {
                tone: view.tone
                text: qsTr("Paste text")
                kind: "outline"
                enabled: !backend.importingDocument
                onClicked: view.askPaste()
            }
            Pill {
                tone: view.tone
                text: backend.importingDocument ? qsTr("Importing…") : qsTr("Import books")
                kind: "primary"
                enabled: !backend.importingDocument
                onClicked: view.askImport()
            }
        }
        RowLayout {
            visible: view.home
            Layout.fillWidth: true
            spacing: 14
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredWidth: 660
                Layout.preferredHeight: 268
                radius: 30
                color: view.tone.blush
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 24
                    spacing: 22
                    BookArt {
                        visible: view.recent.length > 0 && parent.width > 360
                        tone: view.tone
                        book: view.recent[0] || {}
                        Layout.preferredWidth: 132
                        Layout.fillHeight: true
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Text {
                            text: qsTr("CONTINUE READING")
                            color: view.tone.blushText
                            font.pixelSize: 12
                            font.weight: Font.Bold
                            font.letterSpacing: 1.3
                        }
                        Text {
                            Layout.fillWidth: true
                            text: view.recent.length ? view.recent[0].title : qsTr("Open something good")
                            textFormat: Text.PlainText
                            wrapMode: Text.WordWrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                            font.family: "Georgia"
                            font.pixelSize: 32
                            color: view.tone.blushText
                        }
                        Text {
                            Layout.fillWidth: true
                            text: view.recent.length ?
                                (view.recent[0].author ? view.recent[0].author + " · " : "") + qsTr("%1% read").arg(view.recent[0].progress)
                                : qsTr("Import an EPUB, TXT, or Markdown file, or paste text to start reading.")
                            textFormat: Text.PlainText
                            wrapMode: Text.WordWrap
                            color: view.tone.blushText
                        }
                        ProgressBar {
                            visible: view.recent.length
                            Layout.fillWidth: true
                            value: view.recent.length ? view.recent[0].progress / 100 : 0
                            Accessible.name: qsTr("Book progress")
                        }
                        Pill {
                            tone: view.tone
                            text: view.recent.length ? qsTr("Resume reading") : qsTr("Paste text")
                            kind: "primary"
                            enabled: !backend.importingDocument
                            onClicked: view.recent.length ? backend.openBook(view.recent[0].id) : view.askPaste()
                        }
                    }
                }
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredWidth: 290
                Layout.minimumWidth: 196
                Layout.preferredHeight: 268
                radius: 30
                color: view.tone.sage
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 23
                    spacing: 10
                    Item { Layout.fillHeight: true }
                    Text {
                        text: qsTr("DEFAULT NARRATOR")
                        color: view.tone.sageText
                        font.pixelSize: 12
                        font.weight: Font.Bold
                        font.letterSpacing: 1.3
                    }
                    Text {
                        Layout.fillWidth: true
                        text: backend.audio.available ?
                            backend.voices.find(voice => voice.id === backend.settings.voice).name : qsTr("Kokoro")
                        font.pixelSize: 30
                        font.weight: Font.DemiBold
                        color: view.tone.sageText
                    }
                    Text {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: backend.audio.available ? qsTr("On-device narration") : qsTr("Add a local voice for offline listening.")
                        color: view.tone.sageText
                    }
                    Pill { tone: view.tone; text: qsTr("Voice Studio"); kind: "outline"; onClicked: view.openStudio() }
                    Item { Layout.fillHeight: true }
                }
            }
        }

        ColumnLayout {
            visible: !view.home
            Layout.fillWidth: true
            spacing: 9
            RowLayout {
                Layout.fillWidth: true
                TextField {
                    id: search
                    Layout.fillWidth: true
                    placeholderText: qsTr("Search title or author")
                    Accessible.name: placeholderText
                    selectByMouse: true
                }
                ComboBox {
                    id: sort
                    Accessible.name: qsTr("Sort library")
                    model: [qsTr("Recently opened"), qsTr("Title"), qsTr("Author"), qsTr("Date added"), qsTr("Progress")]
                }
                Pill {
                    id: listButton
                    tone: view.tone
                    text: checked ? qsTr("Grid view") : qsTr("List view")
                    checkable: true
                }
            }
            RowLayout {
                Layout.fillWidth: true
                ComboBox {
                    id: filter
                    Accessible.name: qsTr("Filter by format or progress")
                    model: [qsTr("All books"), "EPUB", "Text", "Markdown", "Pasted text", qsTr("In progress"), qsTr("Finished")]
                }
                ComboBox {
                    id: collectionFilter
                    objectName: "collectionFilter"
                    Accessible.name: qsTr("Filter by collection")
                    currentIndex: view.selectedCollection ? Math.max(0, model.indexOf(view.selectedCollection)) : 0
                    onActivated: index => { view.selectedCollection = index > 0 ? currentText : "" }
                    model: {
                        const names = [qsTr("All collections")]
                        for (const name of backend.collections)
                            names.push(name)
                        return names
                    }
                }
                Pill {
                    tone: view.tone
                    kind: "text"
                    text: qsTr("New collection")
                    objectName: "newCollection"
                    onClicked: view.askCollection()
                }
                Item { Layout.fillWidth: true }
                Text { text: qsTr("%1 books").arg(view.shown.length); color: view.tone.muted }
            }
        }

        RowLayout {
            visible: view.home && view.recent.length > 0
            Layout.fillWidth: true
            Text {
                Layout.fillWidth: true
                text: qsTr("Recently opened")
                color: view.tone.ink
                font.pixelSize: 24
                font.weight: Font.DemiBold
            }
            Pill { tone: view.tone; kind: "text"; text: qsTr("View library"); onClicked: view.openLibrary() }
        }

        Text {
            visible: !view.home && !view.shown.length
            Layout.fillWidth: true
            text: backend.books.length ? qsTr("No books match these filters.") : qsTr("Your library is empty. Import a book or paste text to begin.")
            wrapMode: Text.WordWrap
            color: view.tone.muted
        }

        GridLayout {
            Layout.fillWidth: true
            columns: !view.home && listButton.checked ? 1 : (width > 850 ? 4 : width > 530 ? 3 : 2)
            columnSpacing: 13
            rowSpacing: 13
            Repeater {
                model: view.shown
                delegate: Item {
                    id: card
                    required property var modelData
                    readonly property bool row: !view.home && listButton.checked
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    implicitHeight: row ? 76 : 212
                    Button {
                        id: tile
                        anchors.fill: parent
                        objectName: "bookCard" + card.modelData.id
                        padding: 9
                        rightPadding: card.row ? 61 : 9
                        Accessible.name: card.modelData.title + (card.modelData.author ? ", " + card.modelData.author : "")
                        Accessible.description: qsTr("%1 percent read").arg(card.modelData.progress)
                        onClicked: view.home ? backend.openBook(card.modelData.id) : view.details(card.modelData)
                        Keys.onDeletePressed: event => {
                            if (!view.home) {
                                view.askDelete(card.modelData)
                                event.accepted = true
                            }
                        }
                        background: Rectangle {
                            radius: 17
                            color: tile.hovered ? view.tone.raised : view.tone.low
                            border.width: tile.visualFocus ? 2 : 1
                            border.color: tile.visualFocus ? view.tone.focus : view.tone.border
                        }
                        contentItem: GridLayout {
                            columns: card.row ? 2 : 1
                            rowSpacing: 6
                            columnSpacing: 12
                            BookArt {
                                tone: view.tone
                                book: card.modelData
                                Layout.fillWidth: !card.row
                                Layout.preferredWidth: card.row ? 65 : 100
                                Layout.preferredHeight: card.row ? 53 : 132
                                showLabel: !card.row
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2
                                Text {
                                    Layout.fillWidth: true
                                    text: card.modelData.title
                                    textFormat: Text.PlainText
                                    color: view.tone.ink
                                    font.weight: Font.DemiBold
                                    elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: (card.modelData.author ? card.modelData.author + " · " : "")
                                          + card.modelData.format + " · " + qsTr("%1% read").arg(card.modelData.progress)
                                    textFormat: Text.PlainText
                                    color: view.tone.muted
                                    font.pixelSize: 12
                                    elide: Text.ElideRight
                                }
                                ProgressBar {
                                    Layout.fillWidth: true
                                    value: card.modelData.progress / 100
                                    Accessible.name: qsTr("Book progress")
                                }
                            }
                        }
                    }

                    Pill {
                        id: actions
                        readonly property QtObject actionMenu: bookMenu
                        objectName: "bookActions" + card.modelData.id
                        anchors.top: parent.top
                        anchors.right: parent.right
                        anchors.margins: card.row ? 8 : 14
                        visible: !view.home
                        tone: view.tone
                        kind: "tonal"
                        selected: actionMenu.visible
                        text: "⋯"
                        Accessible.name: qsTr("Actions for %1").arg(card.modelData.title)
                        ToolTip.visible: hovered
                        ToolTip.text: qsTr("Book actions")
                        onClicked: bookMenu.popup(actions, actions.width - bookMenu.width, actions.height)

                        Menu {
                            id: bookMenu
                            popupType: Popup.Item
                            MenuItem {
                                text: qsTr("Read")
                                onTriggered: backend.openBook(card.modelData.id)
                            }
                            MenuItem {
                                text: qsTr("Book details")
                                onTriggered: view.details(card.modelData)
                            }
                            MenuSeparator {}
                            MenuItem {
                                objectName: "deleteBookAction" + card.modelData.id
                                text: qsTr("Delete book…")
                                onTriggered: view.askDelete(card.modelData)
                            }
                        }
                    }
                }
            }
        }
        Item { implicitHeight: 20 }
    }
}
