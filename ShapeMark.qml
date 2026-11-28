import QtQuick
import qs.Commons as Commons

// One picture for the young questions: circle, square, triangle, diamond, star, or heart.
Item {
  id: mark

  property string shape: "circle"
  property color fill: Commons.Color.accent

  readonly property bool drawn: shape === "triangle" || shape === "star" || shape === "heart"

  width: Commons.Style.space(36)
  height: width

  Rectangle {
    anchors.centerIn: parent
    visible: !mark.drawn
    width: mark.shape === "diamond" ? parent.width * 0.72 : parent.width
    height: width
    radius: mark.shape === "square" ? Commons.Style.space(4) : (mark.shape === "diamond" ? width * 0.12 : width / 2)
    color: mark.fill
    rotation: mark.shape === "diamond" ? 45 : 0
  }

  Canvas {
    id: drawing
    anchors.fill: parent
    visible: mark.drawn
    property color ink: mark.fill
    property string kind: mark.shape
    onInkChanged: requestPaint()
    onKindChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onVisibleChanged: requestPaint()
    Component.onCompleted: requestPaint()
    onPaint: {
      var ctx = getContext("2d")
      ctx.reset()
      ctx.fillStyle = drawing.ink
      if (drawing.kind === "star") {
        var outer = width * 0.48
        var inner = width * 0.2
        var cx = width / 2
        var cy = height / 2
        ctx.beginPath()
        for (var i = 0; i < 10; i++) {
          var radius = i % 2 === 0 ? outer : inner
          var angle = -Math.PI / 2 + i * Math.PI / 5
          var x = cx + Math.cos(angle) * radius
          var y = cy + Math.sin(angle) * radius
          if (i === 0) ctx.moveTo(x, y)
          else ctx.lineTo(x, y)
        }
        ctx.closePath()
        ctx.fill()
        return
      }
      if (drawing.kind === "heart") {
        ctx.beginPath()
        ctx.moveTo(width / 2, height * 0.86)
        ctx.bezierCurveTo(width * 0.02, height * 0.52, width * 0.08, height * 0.14, width / 2, height * 0.36)
        ctx.bezierCurveTo(width * 0.92, height * 0.14, width * 0.98, height * 0.52, width / 2, height * 0.86)
        ctx.closePath()
        ctx.fill()
        return
      }
      ctx.beginPath()
      ctx.moveTo(width / 2, height * 0.08)
      ctx.lineTo(width * 0.92, height * 0.92)
      ctx.lineTo(width * 0.08, height * 0.92)
      ctx.closePath()
      ctx.fill()
    }
  }
}
