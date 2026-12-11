import QtQuick

QtObject {
    property bool dark: false
    property bool contrast: false
    readonly property color surface: dark ? "#1b1417" : "#fff8f7"
    readonly property color low: dark ? "#231b1f" : "#faf0f1"
    readonly property color panel: dark ? "#292125" : "#f5eaec"
    readonly property color raised: dark ? "#342b30" : "#efe3e6"
    readonly property color ink: dark ? "#f0dfe4" : "#251c20"
    readonly property color muted: dark ? "#d5b9c3" : "#55434a"
    readonly property color primary: dark ? "#e6afc1" : "#915568"
    readonly property color primaryText: dark ? "#492432" : "#ffffff"
    readonly property color blush: dark ? "#573540" : "#f2d5dc"
    readonly property color blushText: dark ? "#f2d5dc" : "#55333f"
    readonly property color sage: dark ? "#414e3b" : "#dfe8d6"
    readonly property color sageText: dark ? "#dfe8d6" : "#273522"
    readonly property color outline: contrast ? muted : (dark ? "#a58d96" : "#85737b")
    readonly property color border: contrast ? outline : (dark ? "#57454d" : "#d8c2ca")
    readonly property color error: dark ? "#ffb4ab" : "#b3261e"
    readonly property color focus: contrast ? ink : primary
}
