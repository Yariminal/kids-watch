import QtQuick
import Quickshell.Io
import qs.Commons

// Sprite-stack pal. Each shape is a horizontal strip of top-down slices,
// ground at the left, drawn bottom to top. A wheel or a door is a second
// stack on a hinge. Idle life is a per-slice lean, plus a pose strip that
// shares the body's pivot. One outline goes around the finished stack.
// Motion off, and a pal narrower than 30, holds a three-quarter view.
//
// Slices are drawn straight from the strips into the one visible canvas, in
// logical pixels. Copying one canvas into another goes through device pixels,
// and on a fractional display Screen.devicePixelRatio (the rounded output
// scale) is not the scale the window renders at, so that copy misses the pal.
Item {
  id: root

  property string shape: "pawn"
  property bool motion: true
  property int hopToken: 0
  property int waveToken: 0
  property int shakeToken: 0
  property int settleToken: 0
  // Companion seat. Callers that omit these keep the idle turn.
  property string moment: "free"
  property string gaze: "free"
  property bool speaking: false
  property int answerToken: 0
  property int playToken: 0
  property int leanToken: 0
  property bool pokeable: false
  property bool liveSeat: true
  property bool beats: false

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
  property bool answerQueued: false

  property real roll: 0
  property real rollBurst: 0
  property real wheelAngle: 0
  property real wheelBoost: 0
  property real doorAngle: 0
  property real swayPhase: 0
  property real lean: 0
  property real nudge: 0
  property real nod: 0
  property int pose: 0
  property int poseStep: 0
  property real faceHold: -1

  readonly property real stackSpacing: 1.0
  readonly property real stackSquash: 0.75
  readonly property bool moving: motion && visible && width >= 30 && Style.duration(1000) > 0
  readonly property bool seated: moving && liveSeat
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
  property var parts: ({})
  property var poses: ({})
  property var emissives: ({})
  property var asserted: ({})

  readonly property real unit: Math.min(width, height) / 100
  // Per-shape fit, so a pal keeps one size through a full turn.
  readonly property var fitBox: layoutFor(drawnShape, width, height)
  readonly property real liftY: {
    var y = settleY
    if (!shakeLive) {
      y += bob * unit
      if (hopLive) y += -14 * 4 * hopP * (1 - hopP) * unit
    }
    return y
  }
  readonly property real liftX: shakeLive ? 8 * Math.sin(shakeP * Math.PI * 6) * (1 - shakeP) * unit : 0
  readonly property real hopSquash: (hopLive && (hopP < 0.12 || hopP > 0.88)) ? 0.9 : 1
  readonly property real shadowLift: bob < 0 ? Math.min(1, -bob / 3.5) : 0
  readonly property real shadowApex: hopLive ? 4 * hopP * (1 - hopP) : 0
  readonly property real shadowSpread: (1 - 0.2 * shadowLift) * (hopLive ? (1 - 0.3 * shadowApex) : 1)
  readonly property real shadowBase: speaking ? 0.36 : 0.2
  readonly property real shadowFade: Math.max(0.08, shadowBase - 0.10 * Math.max(shadowLift, shadowApex * 0.45)) / shadowBase
  // Repaint only when the drawn pixels change. Bob, hop, shake and settle move
  // the canvas instead, and the turn is stepped so an idle spin stays cheap.
  readonly property string frameKey: {
    var top = sliceLean(37, 38)
    var spins = (wheelAngle + wheelBoost * Math.PI * 2) / (Math.PI * 2) * 8
    return [
      drawnShape, pose, width, height,
      Math.round(bodyTurn() / (1.5 * Math.PI / 180)),
      Math.round(top[0] * 4), Math.round(top[1] * 4),
      Math.floor(spins), Math.round(doorAngle * 24),
      (seated && speaking && drawnShape === "robot") ? Math.round(glow * 12) : -1
    ].join("|")
  }

  implicitWidth: 64
  implicitHeight: 64

  Component.onCompleted: drawnShape = shape

  onShapeChanged: holdShape()
  onExtraYawChanged: {
    if (queuedShape !== "" && extraYaw >= Math.PI)
      drawnShape = queuedShape
  }
  onFrameKeyChanged: art.requestPaint()
  onFitBoxChanged: { art.requestPaint(); ground.requestPaint() }
  onDrawnShapeChanged: {
    pose = 0
    doorAngle = 0
    applySeat()
    art.requestPaint()
    ground.requestPaint()
  }
  onWidthChanged: { syncMotion(); ground.requestPaint() }
  onHeightChanged: ground.requestPaint()
  onVisibleChanged: syncMotion()
  onMotionChanged: syncMotion()
  onMomentChanged: { applySeat(); ground.requestPaint() }
  onGazeChanged: { applySeat(); ground.requestPaint() }
  onSpeakingChanged: { applySeat(); ground.requestPaint() }
  onLiveSeatChanged: applySeat()
  onHopTokenChanged: if (seated && hopToken > 0 && moment !== "verdict") startHop()
  onWaveTokenChanged: if (seated && waveToken > 0 && moment !== "verdict") startWave()
  onShakeTokenChanged: if (seated && shakeToken > 0 && moment !== "verdict") startShake()
  onAnswerTokenChanged: {
    if (!seated || answerToken <= 0 || moment === "verdict") return
    if (hopLive) answerQueued = true
    else startAnswer()
  }
  onPlayTokenChanged: if (seated && beats && playToken > 0 && moment !== "verdict") startPlay()
  onLeanTokenChanged: if (seated && leanToken > 0 && moment !== "verdict") leanAnim.restart()
  onSettleTokenChanged: {
    if (!moving || settleToken <= 0) {
      settleAnim.stop()
      settleY = 0
      return
    }
    settleAnim.restart()
  }

  TapHandler {
    enabled: root.pokeable && root.seated
    onTapped: root.startAnswer()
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

  function isBall(kind) {
    return kind === "football" || kind === "baseball" || kind === "basketball"
  }

  function isFigure(kind) {
    return kind === "unicorn" || kind === "doll" || kind === "pawn"
  }

  function heldStill() {
    return moment === "verdict" || gaze === "still" || (moment === "teach" && gaze !== "pad")
  }

  function swayAmpFor() {
    if (!seated || heldStill()) return 0
    if (drawnShape === "unicorn") return 2.6
    if (drawnShape === "doll") return 2.2
    if (drawnShape === "pawn") return 0.7
    return 0
  }

  function pitchAmpFor() {
    if (!seated || heldStill()) return 0
    if (drawnShape === "unicorn") return 1.4
    if (drawnShape === "doll") return 1.8
    if (drawnShape === "pawn") return 0.3
    return 0
  }

  function bodyTurn() {
    var spin = yaw + extraYaw
    if (isBall(drawnShape))
      spin += (moment === "play" ? roll : 0) + rollBurst
    return spin
  }

  function sliceLean(bodyZ, bN) {
    var t = bN <= 1 ? 0 : Math.max(0, bodyZ) / (bN - 1)
    var x = swayAmpFor() * Math.sin(swayPhase) * t * t
    var y = pitchAmpFor() * Math.sin(swayPhase * 0.8) * (t - 0.4)
    y += lean * 3.6 * t * t
    y += nod * 2.4 * (t - 0.35)
    y += nudge
    if (drawnShape === "football" && (moment === "play" || Math.abs(rollBurst) > 0.01))
      y += Math.sin((moment === "play" ? roll : 0) + rollBurst) * 1.8 * t
    return [x, y]
  }

  function syncMotion() {
    var run = moving
    if (run) {
      applySeat()
      return
    }
    idleTurn.stop()
    bobAnim.stop()
    glowAnim.stop()
    hopAnim.stop()
    shakeAnim.stop()
    turnAnim.stop()
    halfAnim.stop()
    faceAnim.stop()
    rollSpin.stop()
    rollBurstAnim.stop()
    idleWheel.stop()
    wheelBurst.stop()
    doorAnim.stop()
    swayAnim.stop()
    leanAnim.stop()
    nudgeAnim.stop()
    nodAnim.stop()
    poseTimer.stop()
    dribble.stop()
    dribbleOnce.stop()
    pawnHop.stop()
    hopLive = false
    shakeLive = false
    answerQueued = false
    hopP = 0
    shakeP = 0
    bob = 0
    extraYaw = 0
    hopY = 0
    shakeX = 0
    settleY = 0
    glow = 1
    roll = 0
    rollBurst = 0
    wheelBoost = 0
    doorAngle = 0
    swayPhase = 0
    lean = 0
    nudge = 0
    nod = 0
    pose = 0
    poseStep = 0
    faceHold = -1
    yaw = 32 * Math.PI / 180
    drawnShape = shape
    queuedShape = ""
    art.requestPaint()
  }

  function lookAt(target) {
    if (!seated) return
    if (Math.abs(faceHold - target) < 0.01 && !faceAnim.running && Math.abs(yaw - target) < 0.08)
      return
    faceHold = target
    if (idleTurn.running) idleTurn.pause()
    if (Math.abs(yaw - target) < 0.05) {
      yaw = target
      return
    }
    faceAnim.duration = Style.duration(420)
    faceAnim.from = yaw
    faceAnim.to = target
    faceAnim.restart()
  }

  function applySeat() {
    if (!moving) return
    var run = seated
    var frozen = heldStill()
    var freeTurn = run && !frozen && gaze === "free" && !shakeLive && !faceAnim.running
    if (!run || frozen || gaze === "child" || gaze === "story" || gaze === "pad") {
      if (idleTurn.running && !freeTurn) idleTurn.pause()
    }
    if (freeTurn) {
      if (idleTurn.paused) idleTurn.resume()
      else if (!idleTurn.running) startIdle()
    }
    var bobOn = run && !shakeLive && !frozen && (gaze === "free" || gaze === "pad")
    if (bobOn) {
      if (bobAnim.paused) bobAnim.resume()
      else if (!bobAnim.running) bobAnim.start()
    } else if (bobAnim.running || bob !== 0) {
      if (bobAnim.running) bobAnim.pause()
      bob = 0
    }
    if (run && gaze === "child") lookAt(0)
    else if (run && gaze === "pad") lookAt(32 * Math.PI / 180)
    else if (run && gaze === "story") lookAt(Math.PI * 0.5)
    else faceHold = -1

    var spinWheels = run && (drawnShape === "car" || drawnShape === "tractor")
        && moment !== "read" && moment !== "teach" && moment !== "verdict" && gaze !== "still"
    if (spinWheels) {
      if (!idleWheel.running) idleWheel.start()
    } else if (idleWheel.running) {
      idleWheel.pause()
    }
    var rolling = run && moment === "play" && isBall(drawnShape)
    if (rolling) {
      rollSpin.duration = Style.duration(drawnShape === "baseball" ? 900 : (drawnShape === "football" ? 2200 : 1600))
      if (!rollSpin.running) rollSpin.start()
    } else if (rollSpin.running) {
      rollSpin.stop()
      roll = 0
    }
    if (rolling && drawnShape === "basketball") {
      if (!dribble.running) dribble.start()
    } else {
      dribble.stop()
    }
    if (run && moment === "play" && drawnShape === "pawn") {
      if (!pawnHop.running) pawnHop.start()
    } else {
      pawnHop.stop()
    }
    if (run && swayAmpFor() > 0) {
      if (!swayAnim.running) swayAnim.start()
    } else if (swayAnim.running) {
      swayAnim.stop()
    }
    if (!run || moment === "read" || moment === "teach" || moment === "verdict") {
      if (doorAngle !== 0 && !doorAnim.running) doorAngle = 0
    }
    syncGlow()
    art.requestPaint()
  }

  function syncGlow() {
    var run = seated && speaking && drawnShape === "robot"
    if (run) {
      if (!glowAnim.running) glowAnim.start()
      return
    }
    glowAnim.stop()
    glow = 1
  }

  function startIdle() {
    idleTurn.from = yaw
    idleTurn.to = yaw + Math.PI * 2
    idleTurn.start()
  }

  function stopOthers(keep) {
    if (keep !== "hop") { hopAnim.stop(); hopLive = false; hopP = 0; hopY = 0 }
    if (keep !== "shake") { shakeAnim.stop(); shakeLive = false; shakeP = 0; shakeX = 0 }
    if (keep !== "wave") { turnAnim.stop(); halfAnim.stop(); extraYaw = 0 }
    if (keep !== "answer") {
      rollBurstAnim.stop(); rollBurst = 0
      wheelBurst.stop(); wheelBoost = 0
      doorAnim.stop(); doorAngle = 0
      nudgeAnim.stop(); nudge = 0
      nodAnim.stop(); nod = 0
      poseTimer.stop(); pose = 0; poseStep = 0
      dribbleOnce.stop()
    }
  }

  function startHop() {
    stopOthers("hop")
    hopLive = true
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

  function startAnswer() {
    if (!seated || moment === "verdict") return
    stopOthers("answer")
    var kind = drawnShape
    if (kind === "basketball") {
      startHop()
      return
    }
    if (kind === "football") {
      rollBurstAnim.to = Math.PI
      rollBurstAnim.duration = Style.duration(520)
      rollBurstAnim.restart()
      return
    }
    if (kind === "baseball") {
      rollBurstAnim.to = Math.PI * 2
      rollBurstAnim.duration = Style.duration(420)
      rollBurstAnim.restart()
      return
    }
    if (kind === "car") {
      wheelBurst.duration = Style.duration(700)
      wheelBurst.restart()
      doorAnim.restart()
      nudgeAnim.restart()
      return
    }
    if (kind === "tractor") {
      wheelBurst.duration = Style.duration(1400)
      wheelBurst.restart()
      return
    }
    if (kind === "robot") {
      nodAnim.restart()
      return
    }
    if (kind === "unicorn" || kind === "doll") {
      poseStep = 0
      pose = 0
      poseTimer.restart()
      nodAnim.restart()
      return
    }
    idleTurn.pause()
    faceAnim.duration = Style.duration(1100)
    faceAnim.from = yaw
    faceAnim.to = 0
    faceHold = 0
    faceAnim.restart()
  }

  function startPlay() {
    if (!seated || moment === "verdict") return
    if (drawnShape === "pawn") {
      startHop()
      return
    }
    if (drawnShape === "basketball") {
      startHop()
      dribbleOnce.restart()
      return
    }
    startAnswer()
  }

  function sheetFor(kind) {
    if (sheets[kind]) return sheets[kind]
    return sheets.pawn || null
  }

  function assetUrl(rel) {
    return Qt.resolvedUrl(rel).toString()
  }

  function bodyUrl(kind) {
    return assetUrl("pals/" + kind + "/" + kind + "-slices.png")
  }

  function partUrl(id) {
    var folder = String(id).split("-")[0]
    return assetUrl("pals/" + folder + "/" + id + ".png")
  }

  function poseUrl(kind) {
    return assetUrl("pals/" + kind + "/" + kind + "-pose.png")
  }

  function glowUrl(kind) {
    return assetUrl("pals/" + kind + "/" + kind + "-emissive.png")
  }

  function loadStrips() {
    var kinds = ["pawn", "football", "baseball", "basketball", "car", "unicorn", "tractor", "robot", "doll"]
    var i
    for (i = 0; i < kinds.length; i++) art.loadImage(bodyUrl(kinds[i]))
    art.loadImage(partUrl("car-wheel"))
    art.loadImage(partUrl("car-door"))
    art.loadImage(partUrl("tractor-wheel"))
    art.loadImage(poseUrl("unicorn"))
    art.loadImage(poseUrl("doll"))
    art.loadImage(glowUrl("robot"))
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
      var poseImg = poses[ids[i]]
      if (poseImg && poseImg.status === Image.Ready)
        assertPose(ids[i], poseImg)
      var glowImg = emissives[ids[i]]
      if (glowImg && glowImg.status === Image.Ready)
        assertEmissive(ids[i], glowImg)
    }
    var partIds = ["car-wheel", "car-door", "tractor-wheel"]
    for (i = 0; i < partIds.length; i++) {
      var pimg = parts[partIds[i]]
      if (pimg && pimg.status === Image.Ready)
        assertPart(partIds[i], pimg)
    }
    art.requestPaint()
  }

  function remember(map, id, img) {
    var next = {}
    var key
    for (key in map) next[key] = map[key]
    next[id] = img
    return next
  }

  function noteStrip(id, img) {
    if (img.status === Image.Error)
      throw new Error(id + " slice strip failed to load")
    if (img.status !== Image.Ready) return
    sheets = remember(sheets, id, img)
    if (stackMeta[id]) assertStrip(id, img)
    art.requestPaint()
  }

  function notePart(id, img) {
    if (img.status === Image.Error)
      throw new Error(id + " part strip failed to load")
    if (img.status !== Image.Ready) return
    parts = remember(parts, id, img)
    if (stackMeta.parts && stackMeta.parts[id]) assertPart(id, img)
    art.requestPaint()
  }

  function notePose(id, img) {
    if (img.status === Image.Error)
      throw new Error(id + " pose strip failed to load")
    if (img.status !== Image.Ready) return
    poses = remember(poses, id, img)
    assertPose(id, img)
    art.requestPaint()
  }

  function noteEmissive(id, img) {
    if (img.status === Image.Error)
      throw new Error(id + " emissive strip failed to load")
    if (img.status !== Image.Ready) return
    emissives = remember(emissives, id, img)
    assertEmissive(id, img)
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
    markAsserted(id)
  }

  function assertPart(id, img) {
    if (asserted[id]) return
    var meta = stackMeta.parts ? stackMeta.parts[id] : null
    if (!meta) return
    var rolls = meta.rolls || 1
    var width = img.sourceSize.width
    var height = img.sourceSize.height
    var expect = meta.W * meta.N * rolls
    if (width !== expect || height !== meta.H)
      throw new Error(id + ": part is " + width + "x" + height + ", expected " + expect + "x" + meta.H)
    markAsserted(id)
  }

  function assertPose(id, img) {
    var key = id + "-pose"
    if (asserted[key]) return
    var body = stackMeta[id]
    var meta = stackMeta.poses ? stackMeta.poses[id] : null
    if (!body || !meta) return
    var frames = meta.frames || 1
    var width = img.sourceSize.width
    var expect = body.W * body.N * frames
    if (width !== expect || img.sourceSize.height !== body.H)
      throw new Error(id + " pose is " + width + "x" + img.sourceSize.height + ", expected " + expect + "x" + body.H)
    markAsserted(key)
  }

  function assertEmissive(id, img) {
    var key = id + "-emissive"
    if (asserted[key]) return
    var body = stackMeta[id]
    if (!body) return
    var width = img.sourceSize.width
    if (width !== body.W * body.N || img.sourceSize.height !== body.H)
      throw new Error(id + " emissive does not match the body strip")
    markAsserted(key)
  }

  function markAsserted(id) {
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

  // Fit from the pal's footprint radius (manifest `radius`), with room for the
  // sway and the outline, so the scale does not change as the stack turns.
  function layoutFor(kind, w, h) {
    var meta = stackMeta[kind] || stackMeta.pawn
    var u = Math.min(w, h) / 100
    var ox = (w - u * 100) / 2
    var oy = (h - u * 100) / 2
    if (!meta || !(u > 0))
      return { fit: 0, x: w / 2, y: h / 2, bottom: h, reach: 0 }
    var reach = (meta.radius > 0 ? meta.radius : Math.hypot((meta.W + 1) * 0.5, (meta.H + 1) * 0.5)) + 1
    var spare = 4
    var up = (meta.N - 1) * stackSpacing + reach * stackSquash + spare
    var down = reach * stackSquash + 1.5
    var fit = Math.min(84 * u / (2 * (reach + spare)), 86 * u / (up + down))
    var bottom = oy + 95 * u
    return { fit: fit, x: ox + 50 * u, y: bottom - down * fit, bottom: bottom, reach: reach }
  }

  function blitSlice(ctx, url, sx, sw, sh, body, bodyZ, anchorX, anchorY, pivotX, pivotY, partAngle) {
    var bcx = (body.W - 1) * 0.5
    var bcy = (body.H - 1) * 0.5
    var shift = sliceLean(bodyZ, body.N)
    ctx.save()
    ctx.translate(0, -Math.round(bodyZ * stackSpacing))
    ctx.scale(1, stackSquash)
    ctx.rotate(bodyTurn())
    ctx.translate(anchorX - bcx + shift[0], anchorY - bcy + shift[1])
    ctx.rotate(partAngle)
    ctx.translate(-pivotX, -pivotY)
    ctx.drawImage(url, sx, 0, sw, sh, 0, 0, sw, sh)
    ctx.restore()
  }

  function paintStack(ctx, kind, meta, box, dx, dy, lit) {
    var n = meta.N
    var sw = meta.W
    var sh = meta.H
    var url = bodyUrl(kind)
    var posed = poseUrl(kind)
    var usePose = pose > 0 && art.isImageLoaded(posed)
    var frame = usePose ? Math.max(0, Math.min(3, pose)) : 0
    var src = usePose ? posed : url
    var bcx = (sw - 1) * 0.5
    var bcy = (sh - 1) * 0.5
    var z
    ctx.save()
    ctx.translate(box.x + dx, box.y + dy)
    ctx.scale(box.fit, box.fit)
    for (z = 0; z < n; z++)
      blitSlice(ctx, src, (frame * n + z) * sw, sw, sh, meta, z, bcx, bcy, bcx, bcy, 0)
    if (lit && kind === "robot" && seated && speaking) {
      var glowSrc = glowUrl("robot")
      if (art.isImageLoaded(glowSrc)) {
        ctx.globalAlpha = Math.max(0.6, Math.min(1, root.glow))
        for (z = 0; z < n; z++)
          blitSlice(ctx, glowSrc, z * sw, sw, sh, meta, z, bcx, bcy, bcx, bcy, 0)
        ctx.globalAlpha = 1
      }
    }
    paintHinges(ctx, kind, meta)
    ctx.restore()
  }

  function paintArt(ctx) {
    // reset() drops any transform left on the context. The paint device still
    // scales by its own ratio, so coordinates here stay logical pixels, and a
    // slice's source rect stays in strip pixels. Copying a second canvas would
    // use device pixels, and Screen.devicePixelRatio on this display is 3
    // while the output is 8/3, which cropped the stack down to a sliver.
    ctx.reset()
    ctx.imageSmoothingEnabled = false
    var w = art.width
    var h = art.height
    ctx.clearRect(0, 0, w, h)
    var kind = drawnShape || "pawn"
    if (!stackMeta[kind]) kind = "pawn"
    var meta = stackMeta[kind]
    if (!meta || !art.isImageLoaded(bodyUrl(kind))) return
    var img = sheetFor(kind)
    if (img && img.status === Image.Ready) {
      assertStrip(kind, img)
      if (!asserted[kind]) return
    }
    var box = layoutFor(kind, w, h)
    if (!(box.fit > 0)) return
    // One outline around the finished stack: the stack nudged one art pixel
    // each way, flattened to the outline colour, then the stack on top.
    var o = Math.max(0.5, box.fit)
    var offsets = [[-o, 0], [o, 0], [0, -o], [0, o]]
    var i
    ctx.save()
    ctx.globalCompositeOperation = "source-over"
    for (i = 0; i < offsets.length; i++)
      paintStack(ctx, kind, meta, box, offsets[i][0], offsets[i][1], false)
    ctx.globalCompositeOperation = "source-in"
    ctx.fillStyle = Qt.rgba(24 / 255, 28 / 255, 36 / 255, 1)
    ctx.fillRect(0, 0, w, h)
    ctx.globalCompositeOperation = "source-over"
    paintStack(ctx, kind, meta, box, 0, 0, true)
    ctx.restore()
  }

  function paintHinges(ctx, kind, body) {
    var rig = stackMeta.rig ? stackMeta.rig[kind] : null
    if (!rig || !stackMeta.parts) return
    var spins = wheelAngle + wheelBoost * Math.PI * 2
    var i
    var wheels = rig.wheels || []
    for (i = 0; i < wheels.length; i++) {
      var wheel = wheels[i]
      var meta = stackMeta.parts[wheel.part]
      var url = partUrl(wheel.part)
      if (!meta || !art.isImageLoaded(url)) continue
      var rolls = meta.rolls || 1
      var idx = Math.floor((spins / (Math.PI * 2)) * rolls) % rolls
      if (idx < 0) idx += rolls
      var z
      for (z = 0; z < meta.N; z++) {
        var sx = (idx * meta.N + z) * meta.W
        blitSlice(ctx, url, sx, meta.W, meta.H, body, wheel.z + z, wheel.x, wheel.y, meta.pivotX, meta.pivotY, 0)
      }
    }
    if (!rig.door) return
    var door = rig.door
    var dmeta = stackMeta.parts[door.part]
    var durl = partUrl(door.part)
    if (!dmeta || !art.isImageLoaded(durl)) return
    var dz
    for (dz = 0; dz < dmeta.N; dz++) {
      blitSlice(ctx, durl, dz * dmeta.W, dmeta.W, dmeta.H, body, door.z + dz, door.x, door.y, dmeta.pivotX, dmeta.pivotY, doorAngle)
    }
  }

  // Drawn once per shape, size and seat. Bob and hop scale and fade it.
  function paintGround(ctx, w, h) {
    ctx.reset()
    ctx.clearRect(0, 0, w, h)
    if (w < 30) return
    var box = fitBox
    if (!(box.fit > 0)) return
    var u = Math.min(w, h) / 100
    var childsGo = (moment === "teach" && gaze === "pad") || (moment === "read" && gaze === "story")
    var tight = speaking ? 0.7 : (childsGo ? 1.22 : 1)
    var rx = Math.min(36 * u, box.reach * box.fit * 0.95) * tight
    var cy = box.bottom - 3 * u
    traceEllipse(ctx, box.x, cy, rx, (speaking ? 3.2 : 4.5) * u, 0)
    ctx.fillStyle = Qt.rgba(0, 0, 0, shadowBase)
    ctx.fill()
    if (speaking) {
      traceEllipse(ctx, box.x, cy, rx * 16 / 18, 3.0 * u, 0)
      ctx.fillStyle = Qt.rgba(inkColor.r, inkColor.g, inkColor.b, 0.34)
      ctx.fill()
    }
  }

  Timer {
    id: swapWait
    interval: 40
    onTriggered: {
      if (!turnAnim.running && !halfAnim.running) {
        root.drawnShape = root.queuedShape !== "" ? root.queuedShape : root.shape
        root.queuedShape = ""
      }
    }
  }

  Timer {
    id: poseTimer
    interval: Style.duration(110)
    repeat: true
    onTriggered: {
      var steps = [0, 1, 2, 3, 2, 1, 0]
      root.poseStep = root.poseStep + 1
      if (root.poseStep >= steps.length) {
        stop()
        root.pose = 0
        root.poseStep = 0
        return
      }
      root.pose = steps[root.poseStep]
    }
  }

  Timer {
    id: dribble
    interval: Style.duration(1400)
    repeat: true
    onTriggered: if (root.seated && root.moment === "play" && !root.hopLive) root.startHop()
  }

  Timer {
    id: pawnHop
    interval: Style.duration(4200)
    repeat: true
    onTriggered: if (root.seated && root.moment === "play" && root.drawnShape === "pawn" && !root.hopLive) root.startHop()
  }

  Timer {
    id: dribbleOnce
    interval: Style.duration(280)
    onTriggered: if (root.seated) root.startHop()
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
    onFinished: {
      root.hopLive = false
      root.hopP = 0
      root.hopY = 0
      if (root.answerQueued) {
        root.answerQueued = false
        root.startAnswer()
      }
    }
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
      root.applySeat()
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
    id: halfAnim
    target: root
    property: "extraYaw"
    from: 0
    to: Math.PI
    duration: Style.duration(1100)
    easing.type: Easing.InOutCubic
  }

  NumberAnimation {
    id: faceAnim
    target: root
    property: "yaw"
    duration: Style.duration(420)
    easing.type: Easing.InOutCubic
    onFinished: root.applySeat()
  }

  NumberAnimation {
    id: rollBurstAnim
    target: root
    property: "rollBurst"
    from: 0
    to: Math.PI * 2
    duration: Style.duration(480)
    easing.type: Easing.InOutCubic
    onFinished: root.rollBurst = 0
  }

  NumberAnimation {
    id: wheelBurst
    target: root
    property: "wheelBoost"
    from: 0
    to: 1
    duration: Style.duration(700)
    easing.type: Easing.InOutCubic
    onFinished: root.wheelBoost = 0
  }

  SequentialAnimation {
    id: doorAnim
    running: false
    NumberAnimation { target: root; property: "doorAngle"; to: 0.9; duration: Style.duration(280); easing.type: Easing.OutCubic }
    NumberAnimation { target: root; property: "doorAngle"; to: 0; duration: Style.duration(420); easing.type: Easing.InOutCubic }
  }

  SequentialAnimation {
    id: nudgeAnim
    running: false
    NumberAnimation { target: root; property: "nudge"; to: 2.5; duration: Style.duration(180); easing.type: Easing.OutCubic }
    NumberAnimation { target: root; property: "nudge"; to: -2.2; duration: Style.duration(260); easing.type: Easing.InOutSine }
    NumberAnimation { target: root; property: "nudge"; to: 0; duration: Style.duration(220); easing.type: Easing.InOutCubic }
  }

  SequentialAnimation {
    id: nodAnim
    running: false
    NumberAnimation { target: root; property: "nod"; to: 1; duration: Style.duration(280); easing.type: Easing.OutCubic }
    NumberAnimation { target: root; property: "nod"; to: 0; duration: Style.duration(420); easing.type: Easing.InOutSine }
  }

  SequentialAnimation {
    id: leanAnim
    running: false
    NumberAnimation { target: root; property: "lean"; to: 1; duration: Style.duration(280); easing.type: Easing.OutCubic }
    NumberAnimation { target: root; property: "lean"; to: 0; duration: Style.duration(620); easing.type: Easing.InOutCubic }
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

  NumberAnimation {
    id: rollSpin
    target: root
    property: "roll"
    from: 0
    to: Math.PI * 2
    duration: Style.duration(1800)
    loops: Animation.Infinite
    running: false
  }

  NumberAnimation {
    id: idleWheel
    target: root
    property: "wheelAngle"
    from: 0
    to: Math.PI * 2
    duration: Style.duration(7000)
    loops: Animation.Infinite
    running: false
  }

  NumberAnimation {
    id: swayAnim
    target: root
    property: "swayPhase"
    from: 0
    to: Math.PI * 2
    duration: Style.duration(2800)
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
    Image { id: pawnSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/pawn/pawn-slices.png"); onStatusChanged: root.noteStrip("pawn", pawnSheet) }
    Image { id: footballSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/football/football-slices.png"); onStatusChanged: root.noteStrip("football", footballSheet) }
    Image { id: baseballSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/baseball/baseball-slices.png"); onStatusChanged: root.noteStrip("baseball", baseballSheet) }
    Image { id: basketballSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/basketball/basketball-slices.png"); onStatusChanged: root.noteStrip("basketball", basketballSheet) }
    Image { id: carSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/car/car-slices.png"); onStatusChanged: root.noteStrip("car", carSheet) }
    Image { id: unicornSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/unicorn/unicorn-slices.png"); onStatusChanged: root.noteStrip("unicorn", unicornSheet) }
    Image { id: tractorSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/tractor/tractor-slices.png"); onStatusChanged: root.noteStrip("tractor", tractorSheet) }
    Image { id: robotSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/robot/robot-slices.png"); onStatusChanged: root.noteStrip("robot", robotSheet) }
    Image { id: dollSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/doll/doll-slices.png"); onStatusChanged: root.noteStrip("doll", dollSheet) }
    Image { id: carWheelSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/car/car-wheel.png"); onStatusChanged: root.notePart("car-wheel", carWheelSheet) }
    Image { id: carDoorSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/car/car-door.png"); onStatusChanged: root.notePart("car-door", carDoorSheet) }
    Image { id: tractorWheelSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/tractor/tractor-wheel.png"); onStatusChanged: root.notePart("tractor-wheel", tractorWheelSheet) }
    Image { id: unicornPoseSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/unicorn/unicorn-pose.png"); onStatusChanged: root.notePose("unicorn", unicornPoseSheet) }
    Image { id: dollPoseSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/doll/doll-pose.png"); onStatusChanged: root.notePose("doll", dollPoseSheet) }
    Image { id: robotGlowSheet; asynchronous: false; cache: true; smooth: false; source: Qt.resolvedUrl("pals/robot/robot-emissive.png"); onStatusChanged: root.noteEmissive("robot", robotGlowSheet) }
  }

  Canvas {
    id: ground
    anchors.fill: parent
    visible: root.width >= 30
    antialiasing: false
    opacity: root.shadowFade
    transform: Scale {
      origin.x: root.fitBox.x
      origin.y: root.fitBox.bottom
      xScale: root.shadowSpread
    }
    onPaint: root.paintGround(getContext("2d"), width, height)
  }

  Canvas {
    id: art
    width: root.width
    height: root.height
    x: root.liftX
    y: root.liftY
    antialiasing: false
    smooth: false
    transform: Scale {
      origin.x: root.fitBox.x
      origin.y: root.fitBox.bottom
      yScale: root.hopSquash
    }
    onImageLoaded: requestPaint()
    onPaint: root.paintArt(getContext("2d"))
    Component.onCompleted: {
      root.loadStrips()
      requestPaint()
      ground.requestPaint()
      root.syncMotion()
    }
  }
}
