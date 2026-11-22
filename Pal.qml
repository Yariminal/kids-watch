import QtQuick

// One kid's pal. Shapes are drawn here. Poses are property changes.
// Hop, wave, and shake each play once. Nothing loops.
Item {
  id: root

  property string shape: "pebble"
  property string ink: "teal"
  property string pose: "watch"
  property bool motion: true
  property int hopToken: 0
  property int waveToken: 0
  property int shakeToken: 0
  property int settleToken: 0

  property real hopY: 0
  property real shakeX: 0
  property real settleY: 0
  property real waveAngle: 0

  readonly property color inkColor: {
    if (ink === "amber") return "#C47E0A"
    if (ink === "coral") return "#D4654A"
    if (ink === "blue") return "#3A74C4"
    if (ink === "violet") return "#7A62B5"
    if (ink === "green") return "#2E8B57"
    return "#1F8A78"
  }
  readonly property color eyeWhite: "#F6F3EC"
  readonly property color pupil: "#1E2430"

  implicitWidth: 64
  implicitHeight: 64

  onShapeChanged: body.requestPaint()
  onInkChanged: body.requestPaint()
  onPoseChanged: mouth.requestPaint()
  onWidthChanged: {
    body.requestPaint()
    mouth.requestPaint()
  }
  onHeightChanged: {
    body.requestPaint()
    mouth.requestPaint()
  }
  onHopTokenChanged: if (motion && hopToken > 0) hopAnim.restart()
  onWaveTokenChanged: if (motion && waveToken > 0) waveAnim.restart()
  onShakeTokenChanged: if (motion && shakeToken > 0) shakeAnim.restart()
  onSettleTokenChanged: {
    if (!motion || settleToken <= 0) {
      settleAnim.stop()
      settleY = 0
      return
    }
    settleAnim.restart()
  }
  onMotionChanged: if (!motion) cutMotion()

  function cutMotion() {
    hopAnim.stop()
    waveAnim.stop()
    shakeAnim.stop()
    settleAnim.stop()
    hopY = 0
    shakeX = 0
    settleY = 0
    waveAngle = 0
  }

  function paintShape(ctx, w, h) {
    var kind = shape
    if (kind !== "tile" && kind !== "drop" && kind !== "moon" && kind !== "sprout" && kind !== "star")
      kind = "pebble"
    ctx.beginPath()
    if (kind === "pebble") {
      ctx.arc(w * 0.5, h * 0.52, Math.min(w, h) * 0.40, 0, Math.PI * 2)
    } else if (kind === "tile") {
      var x = w * 0.12
      var y = h * 0.14
      var rw = w * 0.76
      var rh = h * 0.72
      var r = Math.min(rw, rh) * 0.22
      ctx.moveTo(x + r, y)
      ctx.arcTo(x + rw, y, x + rw, y + rh, r)
      ctx.arcTo(x + rw, y + rh, x, y + rh, r)
      ctx.arcTo(x, y + rh, x, y, r)
      ctx.arcTo(x, y, x + rw, y, r)
      ctx.closePath()
    } else if (kind === "drop") {
      ctx.moveTo(w * 0.5, h * 0.08)
      ctx.bezierCurveTo(w * 0.92, h * 0.36, w * 0.86, h * 0.92, w * 0.5, h * 0.92)
      ctx.bezierCurveTo(w * 0.14, h * 0.92, w * 0.08, h * 0.36, w * 0.5, h * 0.08)
      ctx.closePath()
    } else if (kind === "moon") {
      ctx.moveTo(w * 0.74, h * 0.14)
      ctx.bezierCurveTo(w * 0.16, h * 0.16, w * 0.12, h * 0.86, w * 0.74, h * 0.86)
      ctx.bezierCurveTo(w * 0.46, h * 0.70, w * 0.46, h * 0.30, w * 0.74, h * 0.14)
      ctx.closePath()
    } else if (kind === "sprout") {
      ctx.moveTo(w * 0.5 + Math.min(w, h) * 0.28, h * 0.64)
      ctx.arc(w * 0.5, h * 0.64, Math.min(w, h) * 0.28, 0, Math.PI * 2)
      ctx.moveTo(w * 0.52, h * 0.42)
      ctx.bezierCurveTo(w * 0.86, h * 0.30, w * 0.78, h * 0.08, w * 0.50, h * 0.16)
      ctx.bezierCurveTo(w * 0.36, h * 0.20, w * 0.36, h * 0.38, w * 0.52, h * 0.42)
      ctx.closePath()
    } else {
      var cx = w * 0.5
      var cy = h * 0.52
      var outer = Math.min(w, h) * 0.44
      var inner = outer * 0.42
      var rot = -Math.PI / 2
      ctx.moveTo(cx + Math.cos(rot) * outer, cy + Math.sin(rot) * outer)
      for (var i = 0; i < 5; i++) {
        var outerA = rot + i * Math.PI * 2 / 5
        var innerA = outerA + Math.PI / 5
        ctx.lineTo(cx + Math.cos(outerA) * outer, cy + Math.sin(outerA) * outer)
        ctx.lineTo(cx + Math.cos(innerA) * inner, cy + Math.sin(innerA) * inner)
      }
      ctx.closePath()
    }
  }

  SequentialAnimation {
    id: hopAnim
    NumberAnimation {
      target: root
      property: "hopY"
      to: -Math.max(8, root.height * 0.16)
      duration: 220
      easing.type: Easing.OutCubic
    }
    NumberAnimation {
      target: root
      property: "hopY"
      to: 0
      duration: 280
      easing.type: Easing.InCubic
    }
  }

  SequentialAnimation {
    id: shakeAnim
    NumberAnimation { target: root; property: "shakeX"; to: 5; duration: 55 }
    NumberAnimation { target: root; property: "shakeX"; to: -5; duration: 70 }
    NumberAnimation { target: root; property: "shakeX"; to: 3; duration: 70 }
    NumberAnimation { target: root; property: "shakeX"; to: 0; duration: 80 }
  }

  SequentialAnimation {
    id: waveAnim
    NumberAnimation { target: root; property: "waveAngle"; to: -12; duration: 160; easing.type: Easing.OutCubic }
    NumberAnimation { target: root; property: "waveAngle"; to: 14; duration: 180; easing.type: Easing.InOutCubic }
    NumberAnimation { target: root; property: "waveAngle"; to: 0; duration: 180; easing.type: Easing.OutCubic }
  }

  NumberAnimation {
    id: settleAnim
    target: root
    property: "settleY"
    from: 2
    to: 0
    duration: 200
    easing.type: Easing.OutCubic
  }

  Item {
    anchors.fill: parent
    transform: Translate { x: root.shakeX; y: root.hopY + root.settleY }

    Item {
      id: bodyWrap
      anchors.fill: parent
      transform: Rotation {
        origin.x: bodyWrap.width / 2
        origin.y: bodyWrap.height / 2
        angle: (root.pose === "listen" ? 8 : 0) + root.waveAngle
      }

      Canvas {
        id: body
        anchors.fill: parent
        antialiasing: true
        onPaint: {
          var ctx = getContext("2d")
          ctx.clearRect(0, 0, width, height)
          ctx.fillStyle = root.inkColor
          root.paintShape(ctx, width, height)
          ctx.fill()
        }
        Component.onCompleted: requestPaint()
      }

      Item {
        id: face
        anchors.fill: parent

        Repeater {
          model: 2
          delegate: Item {
            required property int index
            property bool closed: root.pose === "asleep"
            width: face.width * 0.18
            height: closed ? Math.max(2, face.height * 0.045) : face.height * 0.18
            x: face.width * (root.pose === "glance"
              ? (index === 0 ? 0.30 : 0.58)
              : (index === 0 ? 0.26 : 0.54))
            y: face.height * (root.pose === "think" ? 0.24 : (closed ? 0.42 : 0.34))
            Behavior on x { enabled: root.motion; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            Behavior on y { enabled: root.motion; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            Behavior on height { enabled: root.motion; NumberAnimation { duration: 140 } }

            Rectangle {
              anchors.fill: parent
              radius: height / 2
              color: root.eyeWhite
            }
            Rectangle {
              visible: !parent.closed
              width: parent.width * 0.46
              height: width
              radius: width / 2
              color: root.pupil
              anchors.centerIn: parent
              anchors.horizontalCenterOffset: root.pose === "glance" ? width * 0.4 : 0
              anchors.verticalCenterOffset: root.pose === "think" ? -height * 0.45 : 0
            }
          }
        }

        Canvas {
          id: mouth
          x: face.width * 0.28
          y: face.height * 0.58
          width: face.width * 0.44
          height: face.height * 0.22
          antialiasing: true
          onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            ctx.strokeStyle = root.pupil
            ctx.lineWidth = Math.max(2, height * 0.16)
            ctx.lineCap = "round"
            ctx.beginPath()
            if (root.pose === "frown") {
              ctx.moveTo(width * 0.12, height * 0.32)
              ctx.quadraticCurveTo(width * 0.5, height * 0.98, width * 0.88, height * 0.32)
            } else if (root.pose === "still" || root.pose === "asleep") {
              ctx.moveTo(width * 0.18, height * 0.5)
              ctx.lineTo(width * 0.82, height * 0.5)
            } else {
              ctx.moveTo(width * 0.12, height * 0.42)
              ctx.quadraticCurveTo(width * 0.5, height * 0.98, width * 0.88, height * 0.42)
            }
            ctx.stroke()
          }
          Component.onCompleted: requestPaint()
        }
      }

      Rectangle {
        width: Math.max(6, bodyWrap.width * 0.2)
        height: Math.max(4, bodyWrap.height * 0.11)
        radius: height / 2
        color: Qt.darker(root.inkColor, 1.35)
        x: bodyWrap.width * 0.7
        y: bodyWrap.height * 0.48
        transformOrigin: Item.Left
        rotation: root.waveAngle * 2.6
        visible: Math.abs(root.waveAngle) > 0.4
      }
    }
  }
}
