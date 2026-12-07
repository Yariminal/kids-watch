import QtQuick
import Quickshell.Io
import qs.Commons

// Sprite-stack pal. Each shape is a horizontal strip of top-down slices,
// ground at the left, drawn bottom to top with one outline around the stack.
// Motion off holds a three-quarter view.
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
  property real yaw: 0.5585
  property real extraYaw: 0
  property real hopP: 0
  property real shakeP: 0
  property real glow: 1
  property bool hopLive: false
  property bool shakeLive: false
  property string drawnShape: "pawn"
  property string queuedShape: ""

  readonly property real stackSpacing: 1.0
  readonly property real stackSquash: 0.75
  readonly property bool moving: motion && visible && width >= 30 && Style.duration(1000) > 0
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
  readonly property string manifestPath: {
    var s = Qt.resolvedUrl("pals/manifest.json").toString()
    if (s.indexOf("file://") === 0)
      return decodeURIComponent(s.substring(7))
    return s
  }

  property var stackMeta: ({})
  property var sheets: ({})
  property var asserted: ({})
  property int cropX: 0
  property int cropY: 0
  property int cropW: 0
  property int cropH: 0

  implicitWidth: 64
  implicitHeight: 64

  Component.onCompleted: {
    drawnShape = shape
    var xhr = new XMLHttpRequest()
    xhr.open("GET", Qt.resolvedUrl("pals/manifest.json"))
    xhr.onreadystatechange = function() {
      if (xhr.readyState === XMLHttpRequest.DONE && xhr.responseText)
        root.applyManifest(xhr.responseText)
    }
    xhr.send()
  }

  onShapeChanged: holdShape()
  onYawChanged: art.requestPaint()
  onExtraYawChanged: {
    if (queuedShape !== "" && extraYaw >= Math.PI)
      drawnShape = queuedShape
    art.requestPaint()
  }
  onBobChanged: view.requestPaint()
  onHopPChanged: view.requestPaint()
  onShakePChanged: view.requestPaint()
  onSettleYChanged: view.requestPaint()
  onGlowChanged: if (drawnShape === "robot") view.requestPaint()
  onDrawnShapeChanged: {
    if (moving && drawnShape === "robot" && !glowAnim.running) glowAnim.start()
    art.requestPaint()
  }
  onWidthChanged: { syncMotion(); view.requestPaint() }
  onHeightChanged: view.requestPaint()
  onVisibleChanged: syncMotion()
  onMotionChanged: syncMotion()
  onHopTokenChanged: if (moving && hopToken > 0) startHop()
  onWaveTokenChanged: if (moving && waveToken > 0) startWave()
  onShakeTokenChanged: if (moving && shakeToken > 0) startShake()
  onSettleTokenChanged: {
    if (!moving || settleToken <= 0) {
      settleAnim.stop()
      settleY = 0
      return
    }
    settleAnim.restart()
  }

  function holdShape() {
    if (!moving) {
      drawnShape = shape
      queuedShape = ""
      return
    }
    queuedShape = shape
    swapWait.restart()
  }

  function liveMotion() { return moving }

  function syncMotion() {
    var run = moving
    if (run) {
      if (!idleTurn.running) idleTurn.start()
      if (!bobAnim.running) bobAnim.start()
      if (drawnShape === "robot" && !glowAnim.running) glowAnim.start()
      return
    }
    idleTurn.stop()
    bobAnim.stop()
    glowAnim.stop()
    hopAnim.stop()
    shakeAnim.stop()
    turnAnim.stop()
    hopLive = false
    shakeLive = false
    hopP = 0
    shakeP = 0
    bob = 0
    extraYaw = 0
    hopY = 0
    shakeX = 0
    settleY = 0
    glow = 1
    yaw = 32 * Math.PI / 180
    drawnShape = shape
    queuedShape = ""
    art.requestPaint()
  }

  function stopOthers(keep) {
    if (keep !== "hop") { hopAnim.stop(); hopLive = false; hopP = 0; hopY = 0 }
    if (keep !== "shake") { shakeAnim.stop(); shakeLive = false; shakeP = 0; shakeX = 0 }
    if (keep !== "wave") { turnAnim.stop(); extraYaw = 0 }
  }

  function startHop() {
    stopOthers("hop")
    hopAnim.restart()
  }

  function startShake() {
    stopOthers("shake")
    shakeAnim.restart()
  }

  function startWave() {
    stopOthers("wave")
    turnAnim.restart()
  }

  function sheetFor(kind) {
    if (sheets[kind]) return sheets[kind]
    return sheets.pawn || null
  }

  function applyManifest(raw) {
    if (!raw || raw.length < 2) return
    var data = JSON.parse(raw)
    stackMeta = data
    var ids = ["pawn", "football", "baseball", "basketball", "car", "unicorn", "tractor", "robot", "doll"]
    var i
    for (i = 0; i < ids.length; i++) {
      var meta = data[ids[i]]
      if (!meta || !(meta.N > 0) || !(meta.W > 0) || !(meta.H > 0))
        throw new Error("pals manifest missing W, H, N for " + ids[i])
      var img = sheets[ids[i]]
      if (img && img.status === Image.Ready)
        assertStrip(ids[i], img)
    }
    art.requestPaint()
  }

  function noteStrip(id, img) {
    if (img.status === Image.Error)
      throw new Error(id + " slice strip failed to load")
    if (img.status !== Image.Ready) return
    var next = {}
    var key
    for (key in sheets) next[key] = sheets[key]
    next[id] = img
    sheets = next
    if (stackMeta[id]) assertStrip(id, img)
    art.requestPaint()
  }

  // Slice strips are N frames side by side. A width that is not a multiple of N
  // would cut a frame in half, so refuse to draw that strip.
  function assertStrip(id, img) {
    if (asserted[id]) return
    var meta = stackMeta[id]
    if (!meta) return
    var n = meta.N
    var width = img.sourceSize.width
    var height = img.sourceSize.height
    if (!(n > 0) || width <= 0 || (width % n) !== 0)
      throw new Error(id + ": width " + width + " % N " + n + " !== 0")
    if ((width / n) !== meta.W || height !== meta.H)
      throw new Error(id + ": slice is " + (width / n) + "x" + height + ", manifest " + meta.W + "x" + meta.H)
    var done = {}
    var key
    for (key in asserted) done[key] = asserted[key]
    done[id] = true
    asserted = done
  }

  function traceEllipse(ctx, cx, cy, rx, ry, rotDeg) {
    var rot = (rotDeg || 0) * Math.PI / 180
    var n = 28
    var i
    ctx.beginPath()
    for (i = 0; i <= n; i++) {
      var t = i / n * Math.PI * 2
      var x = Math.cos(t) * rx
      var y = Math.sin(t) * ry
      var xr = x * Math.cos(rot) - y * Math.sin(rot)
      var yr = x * Math.sin(rot) + y * Math.cos(rot)
      if (i === 0) ctx.moveTo(cx + xr, cy + yr)
      else ctx.lineTo(cx + xr, cy + yr)
    }
    ctx.closePath()
  }

  function paintArt(ctx) {
    var bw = art.canvasSize.width
    var bh = art.canvasSize.height
    ctx.clearRect(0, 0, bw, bh)
    ctx.imageSmoothingEnabled = false
    var kind = drawnShape || "pawn"
    if (!stackMeta[kind]) kind = "pawn"
    var meta = stackMeta[kind]
    var img = sheetFor(kind)
    if (!meta || !img || img.status !== Image.Ready) {
      cropW = 0
      return
    }
    assertStrip(kind, img)
    if (!asserted[kind]) {
      cropW = 0
      return
    }
    var n = meta.N
    var sw = meta.W
    var sh = meta.H
    var turn = yaw + extraYaw
    var cx = (sw - 1) * 0.5
    var cy = (sh - 1) * 0.5
    var rad = Math.hypot(cx + 1, cy + 1) + 2
    var sliceCx = bw / 2
    var baseY = 8 + (n - 1) * stackSpacing + rad * stackSquash
    var z
    for (z = 0; z < n; z++) {
      ctx.save()
      ctx.translate(sliceCx, baseY - Math.round(z * stackSpacing))
      ctx.scale(1, stackSquash)
      ctx.rotate(turn)
      ctx.translate(-cx, -cy)
      ctx.drawImage(img, z * sw, 0, sw, sh, 0, 0, sw, sh)
      ctx.restore()
    }
    outlineArt(ctx, bw, bh)
  }

  function outlineArt(ctx, bw, bh) {
    var frame = ctx.getImageData(0, 0, bw, bh)
    var data = frame.data
    var fw = frame.width
    var fh = frame.height
    var count = fw * fh
    var alpha = []
    var i
    for (i = 0; i < count; i++) alpha[i] = data[i * 4 + 3] > 16 ? 1 : 0
    var y
    var x
    var idx
    var p
    for (y = 1; y < fh - 1; y++) {
      idx = y * fw + 1
      for (x = 1; x < fw - 1; x++, idx++) {
        if (alpha[idx]) continue
        if (alpha[idx - 1] || alpha[idx + 1] || alpha[idx - fw] || alpha[idx + fw]) {
          p = idx * 4
          data[p] = 24
          data[p + 1] = 28
          data[p + 2] = 36
          data[p + 3] = 255
        }
      }
    }
    ctx.putImageData(frame, 0, 0)
    var minX = fw
    var minY = fh
    var maxX = -1
    var maxY = -1
    for (y = 0; y < fh; y++) {
      for (x = 0; x < fw; x++) {
        if (data[(y * fw + x) * 4 + 3] > 16) {
          if (x < minX) minX = x
          if (y < minY) minY = y
          if (x > maxX) maxX = x
          if (y > maxY) maxY = y
        }
      }
    }
    if (maxX < minX || maxY < minY) {
      cropW = 0
      cropH = 0
      return
    }
    cropX = minX
    cropY = minY
    cropW = maxX - minX + 1
    cropH = maxY - minY + 1
  }

  function paintView(ctx, w, h) {
    ctx.clearRect(0, 0, w, h)
    ctx.imageSmoothingEnabled = false
    var unit = Math.min(w, h) / 100
    var ox = (w - unit * 100) / 2
    var oy = (h - unit * 100) / 2

    if (w >= 30) {
      var lift = bob < 0 ? Math.min(1, -bob / 3.5) : 0
      var apex = hopLive ? (4 * hopP * (1 - hopP)) : 0
      var shadowW = (1 - 0.2 * lift) * (hopLive ? (1 - 0.3 * apex) : 1)
      var shadowA = 0.22 - 0.10 * Math.max(lift, apex * 0.45)
      ctx.save()
      ctx.translate(ox + 50 * unit, oy + 91 * unit)
      ctx.scale(unit * shadowW, unit)
      traceEllipse(ctx, 0, 0, 28, 4.5, 0)
      ctx.fillStyle = Qt.rgba(0, 0, 0, Math.max(0.08, shadowA))
      ctx.fill()
      ctx.restore()
    }

    if (cropW < 1 || cropH < 1) return
    var yScreen = settleY
    if (!shakeLive) {
      yScreen += bob * unit
      if (hopLive)
        yScreen += (-14 * 4 * hopP * (1 - hopP)) * unit
    }
    var xScreen = shakeLive ? (8 * Math.sin(shakeP * Math.PI * 6) * (1 - shakeP)) * unit : 0
    var hopSquash = (hopLive && (hopP < 0.12 || hopP > 0.88)) ? 0.9 : 1
    var fit = Math.min((78 * unit) / cropW, (76 * unit) / cropH)
    var dw = Math.max(1, Math.round(cropW * fit))
    var dh = Math.max(1, Math.round(cropH * fit * hopSquash))
    var groundX = ox + 50 * unit + xScreen
    var groundY = oy + 88 * unit + yScreen
    var pivotInCrop = (art.width / 2) - cropX
    var dx = Math.round(groundX - pivotInCrop * (dw / cropW))
    var dy = Math.round(groundY - dh)
    ctx.drawImage(art, cropX, cropY, cropW, cropH, dx, dy, dw, dh)
  }

  Timer {
    id: swapWait
    interval: 40
    onTriggered: {
      if (!turnAnim.running) {
        root.drawnShape = root.queuedShape !== "" ? root.queuedShape : root.shape
        root.queuedShape = ""
      }
    }
  }

  NumberAnimation {
    id: hopAnim
    target: root
    property: "hopP"
    from: 0
    to: 1
    duration: Style.duration(500)
    easing.type: Easing.Linear
    onStarted: root.hopLive = true
    onFinished: { root.hopLive = false; root.hopP = 0; root.hopY = 0 }
  }

  NumberAnimation {
    id: shakeAnim
    target: root
    property: "shakeP"
    from: 0
    to: 1
    duration: Style.duration(400)
    easing.type: Easing.Linear
    onStarted: {
      root.shakeLive = true
      idleTurn.pause()
      bobAnim.pause()
    }
    onFinished: {
      root.shakeLive = false
      root.shakeP = 0
      root.shakeX = 0
      if (root.moving) {
        idleTurn.resume()
        bobAnim.resume()
      }
    }
  }

  NumberAnimation {
    id: turnAnim
    target: root
    property: "extraYaw"
    from: 0
    to: Math.PI * 2
    duration: Style.duration(700)
    easing.type: Easing.InOutCubic
    onFinished: {
      root.extraYaw = 0
      if (root.queuedShape !== "") {
        root.drawnShape = root.queuedShape
        root.queuedShape = ""
      }
    }
  }

  NumberAnimation {
    id: settleAnim
    target: root
    property: "settleY"
    from: 2
    to: 0
    duration: Style.duration(200)
    easing.type: Easing.OutCubic
  }

  NumberAnimation {
    id: idleTurn
    target: root
    property: "yaw"
    from: 0
    to: Math.PI * 2
    duration: Style.duration(12000)
    loops: Animation.Infinite
    running: false
  }

  SequentialAnimation {
    id: bobAnim
    running: false
    loops: Animation.Infinite
    NumberAnimation { target: root; property: "bob"; to: -3.5; duration: Style.duration(1500); easing.type: Easing.InOutSine }
    NumberAnimation { target: root; property: "bob"; to: 0; duration: Style.duration(1500); easing.type: Easing.InOutSine }
  }

  SequentialAnimation {
    id: glowAnim
    running: false
    loops: Animation.Infinite
    NumberAnimation { target: root; property: "glow"; to: 1; duration: Style.duration(1000); easing.type: Easing.InOutSine }
    NumberAnimation { target: root; property: "glow"; to: 0.6; duration: Style.duration(1000); easing.type: Easing.InOutSine }
  }

  FileView {
    id: manifestFile
    path: root.manifestPath
    blockLoading: true
    printErrors: false
    onLoaded: root.applyManifest(text())
  }

  Item {
    width: 0
    height: 0
    clip: true
    opacity: 0
    enabled: false
    Image {
      id: pawnSheet
      asynchronous: false
      cache: true
      smooth: false
      source: Qt.resolvedUrl("pals/pawn/pawn-slices.png")
      onStatusChanged: root.noteStrip("pawn", pawnSheet)
    }
    Image {
      id: footballSheet
      asynchronous: false
      cache: true
      smooth: false
      source: Qt.resolvedUrl("pals/football/football-slices.png")
      onStatusChanged: root.noteStrip("football", footballSheet)
    }
    Image {
      id: baseballSheet
      asynchronous: false
      cache: true
      smooth: false
      source: Qt.resolvedUrl("pals/baseball/baseball-slices.png")
      onStatusChanged: root.noteStrip("baseball", baseballSheet)
    }
    Image {
      id: basketballSheet
      asynchronous: false
      cache: true
      smooth: false
      source: Qt.resolvedUrl("pals/basketball/basketball-slices.png")
      onStatusChanged: root.noteStrip("basketball", basketballSheet)
    }
    Image {
      id: carSheet
      asynchronous: false
      cache: true
      smooth: false
      source: Qt.resolvedUrl("pals/car/car-slices.png")
      onStatusChanged: root.noteStrip("car", carSheet)
    }
    Image {
      id: unicornSheet
      asynchronous: false
      cache: true
      smooth: false
      source: Qt.resolvedUrl("pals/unicorn/unicorn-slices.png")
      onStatusChanged: root.noteStrip("unicorn", unicornSheet)
    }
    Image {
      id: tractorSheet
      asynchronous: false
      cache: true
      smooth: false
      source: Qt.resolvedUrl("pals/tractor/tractor-slices.png")
      onStatusChanged: root.noteStrip("tractor", tractorSheet)
    }
    Image {
      id: robotSheet
      asynchronous: false
      cache: true
      smooth: false
      source: Qt.resolvedUrl("pals/robot/robot-slices.png")
      onStatusChanged: root.noteStrip("robot", robotSheet)
    }
    Image {
      id: dollSheet
      asynchronous: false
      cache: true
      smooth: false
      source: Qt.resolvedUrl("pals/doll/doll-slices.png")
      onStatusChanged: root.noteStrip("doll", dollSheet)
    }
  }

  Canvas {
    id: art
    width: 256
    height: 256
    canvasSize: Qt.size(256, 256)
    opacity: 0
    enabled: false
    antialiasing: false
    onPaint: root.paintArt(getContext("2d"))
    onPainted: view.requestPaint()
  }

  Canvas {
    id: view
    anchors.fill: parent
    antialiasing: true
    onPaint: root.paintView(getContext("2d"), width, height)
    Component.onCompleted: {
      requestPaint()
      root.syncMotion()
    }
  }
}
