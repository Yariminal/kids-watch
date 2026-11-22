import QtQuick
import qs.Commons
import qs.Ui

Rectangle {
  id: row

  property string rowId: ""
  property string label: ""
  property string value: ""
  property bool selected: false
  property bool adjustable: false
  property color foreground: Color.foreground
  property string fontFamily: Style.font.family

  signal triggered()
  signal minus()
  signal plus()

  implicitHeight: Style.space(36)
  radius: Math.min(4, Style.cornerRadius)
  color: selected || hover.hovered ? Style.hoverFillFor(foreground, Color.accent) : "transparent"

  HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
  TapHandler { onTapped: row.triggered() }

  Text {
    textFormat: Text.PlainText
    text: row.label
    color: row.foreground
    font.family: row.fontFamily
    font.pixelSize: Style.font.body
    elide: Text.ElideRight
    anchors.left: parent.left
    anchors.leftMargin: Style.space(8)
    anchors.right: controls.left
    anchors.rightMargin: Style.space(8)
    anchors.verticalCenter: parent.verticalCenter
  }

  Row {
    id: controls
    spacing: Style.space(6)
    anchors.right: parent.right
    anchors.rightMargin: Style.space(6)
    anchors.verticalCenter: parent.verticalCenter

    Text {
      visible: row.adjustable
      textFormat: Text.PlainText
      text: "−"
      color: row.foreground
      font.family: row.fontFamily
      font.pixelSize: Style.font.body
      width: Style.space(22)
      horizontalAlignment: Text.AlignHCenter

      HoverHandler { cursorShape: Qt.PointingHandCursor }
      TapHandler {
        onTapped: row.minus()
      }
    }

    Text {
      textFormat: Text.PlainText
      text: row.value
      color: Qt.darker(row.foreground, 1.35)
      font.family: row.fontFamily
      font.pixelSize: Style.font.body
    }

    Text {
      visible: row.adjustable
      textFormat: Text.PlainText
      text: "+"
      color: row.foreground
      font.family: row.fontFamily
      font.pixelSize: Style.font.body
      width: Style.space(22)
      horizontalAlignment: Text.AlignHCenter

      HoverHandler { cursorShape: Qt.PointingHandCursor }
      TapHandler {
        onTapped: row.plus()
      }
    }
  }
}
