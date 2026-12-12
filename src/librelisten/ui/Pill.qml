import QtQuick
import QtQuick.Controls

Button {
    id: control
    required property QtObject tone
    property string kind: "tonal"
    property bool selected: false
    property bool leftAligned: false
    property bool wrapText: false
    readonly property int motionDuration: backend.settings.motion ? 0 : 120
    font.pixelSize: 14
    font.weight: Font.DemiBold
    leftPadding: leftAligned ? 17 : 15
    rightPadding: 15
    topPadding: 6
    bottomPadding: 6
    implicitHeight: Math.max(44, implicitContentHeight + topPadding + bottomPadding)
    hoverEnabled: true
    opacity: enabled || selected ? 1 : 0.48
    Accessible.name: text
    Accessible.selected: selected

    contentItem: Text {
        text: control.text
        color: control.kind === "danger" ? control.tone.error : control.kind === "primary" ? control.tone.primaryText :
               (control.selected ? control.tone.blushText : (control.kind === "text" ? control.tone.primary : control.tone.ink))
        font: control.font
        textFormat: Text.PlainText
        horizontalAlignment: control.leftAligned ? Text.AlignLeft : Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        wrapMode: control.wrapText ? Text.Wrap : Text.NoWrap
        elide: control.wrapText ? Text.ElideNone : Text.ElideRight
    }
    background: Rectangle {
        radius: height / 2
        color: control.kind === "primary" ? control.tone.primary :
                control.selected ? control.tone.blush :
                (control.down || control.hovered ? control.tone.raised :
                (control.kind === "tonal" ? control.tone.panel : "transparent"))
        border.width: control.visualFocus ? 2 : (["outline", "danger"].includes(control.kind) ? 1 : 0)
        border.color: control.visualFocus ? (control.kind === "primary" ? control.tone.primaryText : control.tone.focus) : control.tone.outline
        Behavior on color {
            enabled: control.motionDuration > 0
            ColorAnimation { duration: control.motionDuration; easing.type: Easing.OutCubic }
        }
    }
}
