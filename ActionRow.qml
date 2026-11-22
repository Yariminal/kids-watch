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
  property string markShape: ""
  property string markInk: ""
  property color foreground: Color.foreground
  property string fontFamily: Style.font.family

  signal triggered()
  signal valueTapped()
  signal minus()
  signal plus()

  implicitHeight: Style.space(36)
  radius: Math.min(4, Style.cornerRadius)
  color: selected || hover.hovered ? Style.hoverFillFor(foreground, Color.accent) : "transparent"

  HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }

  Item {
    anchors.left: parent.left
    anchors.right: controls.left
    anchors.top: parent.top
    anchors.bottom: parent.bottom
    anchors.leftMargin: Style.space(8)
    anchors.rightMargin: Style.space(8)

    TapHandler { onTapped: row.triggered() }

    Text {
      anchors.left: parent.left
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: row.label
      color: row.foreground
      font.family: row.fontFamily
      font.pixelSize: Style.font.body
      elide: Text.ElideRight
    }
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
      TapHandler { onTapped: row.minus() }
    }

    Pal {
      visible: row.markShape !== ""
      width: Style.space(22)
      height: width
      shape: row.markShape
      ink: row.markInk
      pose: "watch"
      motion: false
      TapHandler { onTapped: row.valueTapped() }
    }

    Text {
      textFormat: Text.PlainText
      text: row.value
      color: Qt.darker(row.foreground, 1.35)
      font.family: row.fontFamily
      font.pixelSize: Style.font.body

      TapHandler {
        onTapped: {
          if (row.markShape !== "") row.valueTapped()
          else row.triggered()
        }
      }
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
      TapHandler { onTapped: row.plus() }
    }
  }
}
