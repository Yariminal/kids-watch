import QtQuick

// A board-game pawn drawn by sprite stacking.
// Each item is a pile of horizontal slices. A slice point (x, z) is rotated
// by the current yaw, then filled: screen x is the rotated x, screen y is
// the layer height plus a little of the rotated z. Bottom layers paint
// first, and within a layer the farther slices paint first. Motion on turns
// the stack slowly and bobs it. Each slice is stamped down to the next
// so the pile reads as a solid. Motion off holds one three-quarter view.
Item {
  id: root

  property string shape: "pawn"
  property bool motion: true
  property int hopToken: 0
  property int waveToken: 0
  property int shakeToken: 0
  property int settleToken: 0

  property real hopY: 0
  property real shakeX: 0
  property real settleY: 0
  property real bob: 0
  property real yaw: 0.6
  property real extraYaw: 0

  readonly property color inkColor: {
    if (shape === "football") return "#8C4A22"
    if (shape === "baseball") return "#C23B3B"
    if (shape === "basketball") return "#E07A2F"
    if (shape === "car") return "#E23A3A"
    if (shape === "unicorn") return "#E6C15A"
    if (shape === "tractor") return "#3C8F46"
    if (shape === "robot") return "#6E7C92"
    if (shape === "doll") return "#E36B9A"
    return "#8E949E"
  }

  implicitWidth: 64
  implicitHeight: 64

  onShapeChanged: body.requestPaint()
  onYawChanged: body.requestPaint()
  onExtraYawChanged: body.requestPaint()
  onWidthChanged: body.requestPaint()
  onHeightChanged: body.requestPaint()
  onVisibleChanged: syncMotion()
  onMotionChanged: syncMotion()
  onHopTokenChanged: if (motion && hopToken > 0) hopAnim.restart()
  onWaveTokenChanged: if (motion && waveToken > 0) turnAnim.restart()
  onShakeTokenChanged: if (motion && shakeToken > 0) shakeAnim.restart()
  onSettleTokenChanged: {
    if (!motion || settleToken <= 0) {
      settleAnim.stop()
      settleY = 0
      return
    }
    settleAnim.restart()
  }

  function syncMotion() {
    var run = motion && visible
    if (run) {
      if (!idleTurn.running) idleTurn.start()
      if (!bobAnim.running) bobAnim.start()
      return
    }
    idleTurn.stop()
    bobAnim.stop()
    if (!motion) {
      yaw = 0.6
      bob = 0
      extraYaw = 0
      hopY = 0
      shakeX = 0
      settleY = 0
    }
    body.requestPaint()
  }

  function disc(x, z, rx, rz, color, rise) {
    return { t: 0, x: x, z: z, rx: rx, rz: rz, c: color, rise: rise !== false }
  }

  function box(x, z, hx, hz, color, rise) {
    return { t: 1, x: x, z: z, hx: hx, hz: hz, c: color, rise: rise !== false }
  }

  function layersFor(kind) {
    if (kind === "football") return footballLayers()
    if (kind === "baseball") return baseballLayers()
    if (kind === "basketball") return basketballLayers()
    if (kind === "car") return carLayers()
    if (kind === "unicorn") return unicornLayers()
    if (kind === "tractor") return tractorLayers()
    if (kind === "robot") return robotLayers()
    if (kind === "doll") return dollLayers()
    return pawnLayers()
  }

  function pawnLayers() {
    var base = "#8E949E"
    var mid = "#C5CAD2"
    var hi = "#F4F6F8"
    return [
      [disc(0, 0, 0.50, 0.50, base)],
      [disc(0, 0, 0.46, 0.46, mid)],
      [disc(0, 0, 0.28, 0.28, base)],
      [disc(0, 0, 0.12, 0.12, mid)],
      [disc(0, 0, 0.11, 0.11, hi)],
      [disc(0, 0, 0.11, 0.11, hi)],
      [disc(0, 0, 0.16, 0.16, mid)],
      [disc(0, 0, 0.24, 0.24, hi)],
      [disc(0, 0, 0.28, 0.28, hi)],
      [disc(0, 0, 0.26, 0.26, mid)],
      [disc(0, 0, 0.16, 0.16, hi)],
      [disc(0, 0, 0.07, 0.07, hi)]
    ]
  }

  function footballLayers() {
    var hide = "#6E3518"
    var ball = "#8C4A22"
    var lace = "#F4F0E6"
    var profile = [0.10, 0.22, 0.34, 0.44, 0.50, 0.50, 0.44, 0.34, 0.22, 0.10]
    var out = []
    for (var i = 0; i < profile.length; i++) {
      var rx = profile[i]
      var parts = [disc(0, 0, rx, rx * 0.52, i === 0 || i === profile.length - 1 ? hide : ball)]
      if (i >= 3 && i <= 6)
        parts.push(box(0, 0, rx * 0.28, 0.028, lace, false))
      if (i === 4 || i === 5) {
        parts.push(box(-0.08, 0, 0.018, 0.07, lace, false))
        parts.push(box(0.08, 0, 0.018, 0.07, lace, false))
      }
      out.push(parts)
    }
    return out
  }

  function baseballLayers() {
    var white = "#F7F4EE"
    var red = "#D23B3B"
    var count = 12
    var out = []
    for (var i = 0; i < count; i++) {
      var rad = Math.sin((i + 0.5) / count * Math.PI) * 0.46
      var parts = [disc(0, 0, rad, rad, white)]
      var t = i / (count - 1)
      if (t > 0.18 && t < 0.86) {
        var a = (t - 0.5) * 2.4
        parts.push(disc(Math.sin(a) * rad * 0.72, Math.cos(a) * rad * 0.45, 0.035, 0.035, red, false))
        parts.push(disc(-Math.sin(a) * rad * 0.72, -Math.cos(a) * rad * 0.45, 0.035, 0.035, red, false))
      }
      out.push(parts)
    }
    return out
  }

  function basketballLayers() {
    var orange = "#E07A2F"
    var seam = "#1C1C1C"
    var count = 12
    var out = []
    for (var i = 0; i < count; i++) {
      var rad = Math.sin((i + 0.5) / count * Math.PI) * 0.46
      var parts = [disc(0, 0, rad, rad, orange)]
      if (i > 0 && i < count - 1)
        parts.push(box(0, 0, rad * 0.92, 0.022, seam, false))
      if (i > 3 && i < 8)
        parts.push(box(0, 0, 0.022, rad * 0.92, seam, false))
      out.push(parts)
    }
    return out
  }

  function carLayers() {
    var red = "#E23A3A"
    var dark = "#B81F1F"
    var glass = "#B7E2F2"
    var wheel = "#24262C"
    var hub = "#D5D8DE"
    return [
      [disc(-0.34, -0.22, 0.16, 0.16, wheel), disc(-0.34, 0.22, 0.16, 0.16, wheel),
       disc(0.36, -0.20, 0.13, 0.13, wheel), disc(0.36, 0.20, 0.13, 0.13, wheel)],
      [disc(-0.34, -0.22, 0.07, 0.07, hub), disc(-0.34, 0.22, 0.07, 0.07, hub),
       disc(0.36, -0.20, 0.055, 0.055, hub), disc(0.36, 0.20, 0.055, 0.055, hub),
       box(0.02, 0, 0.42, 0.18, red)],
      [box(0.04, 0, 0.46, 0.18, red)],
      [box(0.02, 0, 0.40, 0.16, red), box(0.40, 0, 0.06, 0.10, glass, false)],
      [box(-0.02, 0, 0.16, 0.13, dark), box(0.16, 0, 0.10, 0.11, glass, false)],
      [box(-0.08, 0, 0.10, 0.11, dark), box(-0.42, 0, 0.04, 0.14, dark)]
    ]
  }

  function unicornLayers() {
    var coat = "#F7F4EF"
    var hoof = "#E4D3BE"
    var horn = "#E6C15A"
    var mane = "#F2A3C7"
    return [
      [disc(-0.28, -0.14, 0.07, 0.07, hoof), disc(-0.28, 0.14, 0.07, 0.07, hoof),
       disc(0.22, -0.12, 0.06, 0.06, hoof), disc(0.22, 0.12, 0.06, 0.06, hoof)],
      [disc(-0.28, -0.14, 0.05, 0.05, coat), disc(-0.28, 0.14, 0.05, 0.05, coat),
       disc(0.22, -0.12, 0.045, 0.045, coat), disc(0.22, 0.12, 0.045, 0.045, coat)],
      [disc(-0.04, 0, 0.36, 0.16, coat)],
      [disc(-0.02, 0, 0.38, 0.18, coat), disc(-0.16, 0.14, 0.06, 0.10, mane)],
      [disc(0.02, 0, 0.34, 0.16, coat), disc(0.16, 0, 0.10, 0.09, coat), disc(-0.06, 0.14, 0.07, 0.12, mane)],
      [disc(0.22, 0, 0.12, 0.10, coat), disc(0.08, 0.14, 0.06, 0.11, mane)],
      [disc(0.30, 0, 0.11, 0.09, coat)],
      [disc(0.34, 0, 0.08, 0.07, coat), disc(0.40, 0, 0.045, 0.04, horn)],
      [disc(0.42, 0, 0.030, 0.028, horn)],
      [disc(0.46, 0, 0.018, 0.016, horn)]
    ]
  }

  function tractorLayers() {
    var green = "#3C8F46"
    var dark = "#2A6B34"
    var wheel = "#242424"
    var hub = "#D0D4DA"
    var glass = "#D7F0FA"
    return [
      [disc(-0.22, -0.30, 0.26, 0.26, wheel), disc(-0.22, 0.30, 0.26, 0.26, wheel),
       disc(0.40, -0.16, 0.11, 0.11, wheel), disc(0.40, 0.16, 0.11, 0.11, wheel)],
      [disc(-0.22, -0.30, 0.11, 0.11, hub), disc(-0.22, 0.30, 0.11, 0.11, hub),
       disc(0.40, -0.16, 0.045, 0.045, hub), disc(0.40, 0.16, 0.045, 0.045, hub),
       box(0.06, 0, 0.28, 0.14, green)],
      [box(0.08, 0, 0.30, 0.15, green)],
      [box(0.04, 0, 0.26, 0.14, green), box(-0.20, 0, 0.12, 0.12, dark)],
      [box(-0.18, 0, 0.12, 0.12, glass), box(0.18, 0, 0.10, 0.08, dark)],
      [box(-0.16, 0, 0.08, 0.08, dark)]
    ]
  }

  function robotLayers() {
    var metal = "#8E97A8"
    var light = "#D5DBE4"
    var dark = "#5C6570"
    var tip = "#E26A3A"
    return [
      [box(-0.16, 0, 0.09, 0.11, dark), box(0.16, 0, 0.09, 0.11, dark)],
      [box(-0.16, 0, 0.07, 0.08, metal), box(0.16, 0, 0.07, 0.08, metal)],
      [box(0, 0, 0.22, 0.16, metal)],
      [box(0, 0, 0.26, 0.18, light), box(-0.36, 0, 0.08, 0.06, metal), box(0.36, 0, 0.08, 0.06, metal)],
      [box(0, 0, 0.24, 0.16, metal), box(-0.40, 0, 0.05, 0.05, dark), box(0.40, 0, 0.05, 0.05, dark)],
      [box(0, 0, 0.08, 0.07, dark)],
      [box(0, 0, 0.16, 0.14, light)],
      [box(0, 0, 0.15, 0.13, metal)],
      [box(0, 0, 0.04, 0.04, tip)],
      [box(0, 0, 0.015, 0.015, tip)]
    ]
  }

  function dollLayers() {
    var dress = "#E36B9A"
    var deep = "#C45180"
    var skin = "#F0C9A8"
    var hair = "#6B422C"
    return [
      [disc(0, 0, 0.36, 0.26, deep)],
      [disc(0, 0, 0.32, 0.22, dress)],
      [disc(0, 0, 0.26, 0.18, dress)],
      [disc(0, 0, 0.16, 0.12, dress), disc(-0.22, 0, 0.055, 0.04, skin), disc(0.22, 0, 0.055, 0.04, skin)],
      [disc(0, 0, 0.13, 0.12, skin)],
      [disc(0, 0, 0.15, 0.14, skin), disc(0, 0.04, 0.12, 0.10, hair)],
      [disc(0, 0, 0.16, 0.15, hair)],
      [disc(0, 0, 0.14, 0.13, hair)],
      [disc(0, 0, 0.08, 0.07, hair)]
    ]
  }

  function paintStack(ctx, w, h) {
    var layers = layersFor(shape)
    var n = layers.length
    var angle = yaw + extraYaw
    var cosA = Math.cos(angle)
    var sinA = Math.sin(angle)
    var scale = Math.min(w, h) * 0.46
    var yBase = h * 0.82
    var pitch = (h * 0.58) / Math.max(1, n - 1)
    var depth = 0.42
    var cmds = []

    function project(x, z, layerIndex) {
      var rx = x * cosA - z * sinA
      var rz = x * sinA + z * cosA
      return {
        x: w * 0.5 + rx * scale,
        y: yBase - layerIndex * pitch + rz * scale * depth
      }
    }
    ctx.clearRect(0, 0, w, h)
    ctx.beginPath()
    ctx.fillStyle = "rgba(0,0,0,0.18)"
    var shadow = []
    var steps = w < 36 ? 8 : 12
    var s
    for (s = 0; s < steps; s++) {
      var st = s / steps * Math.PI * 2
      shadow.push(w * 0.5 + Math.cos(st) * w * 0.26)
      shadow.push(h * 0.88 + Math.sin(st) * h * 0.045)
    }
    ctx.moveTo(shadow[0], shadow[1])
    for (s = 2; s < shadow.length; s += 2)
      ctx.lineTo(shadow[s], shadow[s + 1])
    ctx.closePath()
    ctx.fill()

    var layer
    var p
    var i
    for (layer = 0; layer < n; layer++) {
      var parts = layers[layer]
      for (p = 0; p < parts.length; p++) {
        var part = parts[p]
        var pz = part.x * sinA + part.z * cosA
        cmds.push({ layer: layer, pz: pz, part: part })
      }
    }
    cmds.sort(function(a, b) {
      if (a.layer !== b.layer) return a.layer - b.layer
      var ar = a.part.rise !== false
      var br = b.part.rise !== false
      if (ar !== br) return ar ? -1 : 1
      return b.pz - a.pz
    })

    var pass
    for (pass = 0; pass < 2; pass++) {
    for (i = 0; i < cmds.length; i++) {
      var cmd = cmds[i]
      var part2 = cmd.part
      var rising = part2.rise !== false
      if ((pass === 0 && !rising) || (pass === 1 && rising)) continue
      var pts = []
      var k
      if (part2.t === 1) {
        var corners = [
          [part2.x - part2.hx, part2.z - part2.hz],
          [part2.x + part2.hx, part2.z - part2.hz],
          [part2.x + part2.hx, part2.z + part2.hz],
          [part2.x - part2.hx, part2.z + part2.hz]
        ]
        for (k = 0; k < 4; k++)
          pts.push(project(corners[k][0], corners[k][1], cmd.layer))
      } else {
        var count = w < 36 ? 8 : 12
        for (k = 0; k < count; k++) {
          var ta = k / count * Math.PI * 2
          pts.push(project(part2.x + Math.cos(ta) * part2.rx, part2.z + Math.sin(ta) * part2.rz, cmd.layer))
        }
      }
      var copies = pass === 0 ? Math.max(1, Math.round(pitch)) : 0
      var dy
      for (dy = copies; dy >= 0; dy--) {
        ctx.beginPath()
        ctx.moveTo(pts[0].x, pts[0].y + dy)
        for (k = 1; k < pts.length; k++)
          ctx.lineTo(pts[k].x, pts[k].y + dy)
        ctx.closePath()
        ctx.fillStyle = part2.c
        ctx.fill()
        if (dy === 0 && w >= 36) {
          ctx.lineWidth = 1
          ctx.strokeStyle = "rgba(0,0,0,0.22)"
          ctx.stroke()
        }
      }
    }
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
    NumberAnimation { target: root; property: "hopY"; to: 0; duration: 280; easing.type: Easing.InCubic }
  }

  SequentialAnimation {
    id: shakeAnim
    NumberAnimation { target: root; property: "shakeX"; to: 5; duration: 55 }
    NumberAnimation { target: root; property: "shakeX"; to: -5; duration: 70 }
    NumberAnimation { target: root; property: "shakeX"; to: 3; duration: 70 }
    NumberAnimation { target: root; property: "shakeX"; to: 0; duration: 80 }
  }

  SequentialAnimation {
    id: turnAnim
    NumberAnimation { target: root; property: "extraYaw"; to: 0.9; duration: 180; easing.type: Easing.OutCubic }
    NumberAnimation { target: root; property: "extraYaw"; to: 0; duration: 260; easing.type: Easing.InOutCubic }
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

  NumberAnimation {
    id: idleTurn
    target: root
    property: "yaw"
    from: 0
    to: Math.PI * 2
    duration: 12000
    loops: Animation.Infinite
    running: false
  }

  SequentialAnimation {
    id: bobAnim
    running: false
    loops: Animation.Infinite
    NumberAnimation { target: root; property: "bob"; to: -2; duration: 900; easing.type: Easing.InOutSine }
    NumberAnimation { target: root; property: "bob"; to: 0; duration: 900; easing.type: Easing.InOutSine }
  }

  Item {
    anchors.fill: parent
    transform: Translate { x: root.shakeX; y: root.hopY + root.settleY + root.bob }

    Canvas {
      id: body
      anchors.fill: parent
      antialiasing: true
      onPaint: root.paintStack(getContext("2d"), width, height)
      Component.onCompleted: {
        requestPaint()
        root.syncMotion()
      }
    }
  }
}
