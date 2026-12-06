import QtQuick
import qs.Commons
import qs.Commons as Commons

// Toy cutout. One thick side-view piece in a 100-unit box, with a slab edge
// so a turn reads as a solid. Balls stay round and roll their seams.
// Motion off holds a three-quarter view. No face, no image files.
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

  readonly property bool moving: motion && visible && width >= 30 && Style.duration(1000) > 0
  readonly property bool darkGround: {
    var bg = Commons.Color.background
    return ((bg.r + bg.g + bg.b) / 3) < 0.45
  }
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

  Component.onCompleted: drawnShape = shape

  onShapeChanged: holdShape()
  onYawChanged: body.requestPaint()
  onExtraYawChanged: {
    if (queuedShape !== "" && extraYaw >= Math.PI)
      drawnShape = queuedShape
    body.requestPaint()
  }
  onBobChanged: body.requestPaint()
  onHopPChanged: body.requestPaint()
  onShakePChanged: body.requestPaint()
  onGlowChanged: if (drawnShape === "robot") body.requestPaint()
  onDrawnShapeChanged: {
    if (moving && drawnShape === "robot" && !glowAnim.running) glowAnim.start()
    body.requestPaint()
  }
  onWidthChanged: { syncMotion(); body.requestPaint() }
  onHeightChanged: body.requestPaint()
  onVisibleChanged: syncMotion()
  onMotionChanged: syncMotion()
  onDarkGroundChanged: body.requestPaint()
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
    body.requestPaint()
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

  function mix(a, b, t) {
    var ca = Qt.color(a)
    var cb = Qt.color(b)
    return Qt.rgba(ca.r + (cb.r - ca.r) * t, ca.g + (cb.g - ca.g) * t, ca.b + (cb.b - ca.b) * t, 1)
  }

  function palette(kind) {
    var ink = "#8E949E"
    var base = ink
    var shade = "#646A74"
    var hi = "#C9CED6"
    var accent = "#E6C15A"
    if (kind === "football") { ink = "#8C4A22"; base = ink; shade = "#63330F"; hi = "#B8703E"; accent = "#F2EDE4" }
    else if (kind === "baseball") { ink = "#C23B3B"; base = "#F6F1E8"; shade = "#D4CBB8"; hi = "#FFFFFF"; accent = ink }
    else if (kind === "basketball") { ink = "#E07A2F"; base = ink; shade = "#B05A1A"; hi = "#F2A25E"; accent = "#2B1B12" }
    else if (kind === "car") { ink = "#E23A3A"; base = ink; shade = "#A92424"; hi = "#FF7A6E"; accent = "#F5F5F5" }
    else if (kind === "unicorn") { ink = "#E6C15A"; base = ink; shade = "#BF9A36"; hi = "#FFF1B8"; accent = "#E36B9A" }
    else if (kind === "tractor") { ink = "#3C8F46"; base = ink; shade = "#2A6A33"; hi = "#7CC784"; accent = "#E6C15A" }
    else if (kind === "robot") { ink = "#6E7C92"; base = ink; shade = "#4B576A"; hi = "#A9B6C9"; accent = "#4FD1E0" }
    else if (kind === "doll") { ink = "#E36B9A"; base = ink; shade = "#B84877"; hi = "#F6A6C6"; accent = "#F2D3B3" }
    return {
      ink: ink, base: base, shade: shade, hi: hi, accent: accent,
      edge: mix(base, "#000000", 0.55),
      line: mix(ink, "#000000", 0.55)
    }
  }

  function traceRound(ctx, x, y, w, h, r) {
    var rr = Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2)
    ctx.beginPath()
    ctx.moveTo(x + rr, y)
    ctx.lineTo(x + w - rr, y)
    ctx.arcTo(x + w, y, x + w, y + rr, rr)
    ctx.lineTo(x + w, y + h - rr)
    ctx.arcTo(x + w, y + h, x + w - rr, y + h, rr)
    ctx.lineTo(x + rr, y + h)
    ctx.arcTo(x, y + h, x, y + h - rr, rr)
    ctx.lineTo(x, y + rr)
    ctx.arcTo(x, y, x + rr, y, rr)
    ctx.closePath()
  }

  function tracePoly(ctx, pts) {
    ctx.beginPath()
    ctx.moveTo(pts[0], pts[1])
    var i
    for (i = 2; i < pts.length; i += 2) ctx.lineTo(pts[i], pts[i + 1])
    ctx.closePath()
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

  function fillTrace(ctx, color, trace) {
    trace()
    ctx.fillStyle = color
    ctx.fill()
  }

  function strokeTrace(ctx, color, widthUnits, unit, trace) {
    trace()
    ctx.lineWidth = Math.max(widthUnits, 1.2 / unit)
    ctx.strokeStyle = color
    ctx.lineJoin = "round"
    ctx.lineCap = "round"
    ctx.stroke()
  }

  function shadeClip(ctx, trace, color, x, y, w, h) {
    ctx.save()
    trace()
    ctx.clip()
    ctx.fillStyle = color
    ctx.fillRect(x, y, w, h)
    ctx.restore()
  }

  function paintToy(ctx, w, h) {
    var kind = drawnShape || "pawn"
    var ball = kind === "football" || kind === "baseball" || kind === "basketball"
    var unit = Math.min(w, h) / 100
    var showHi = w >= 30
    var showDetail = w >= 48
    var showAccent = w >= 30
    var colors = palette(kind)
    var angle = yaw + extraYaw
    var raw = Math.cos(angle)
    var mag = Math.max(0.14, Math.abs(raw))
    var turn = raw < 0 ? -mag : mag
    var back = turn < 0
    var slab = Math.sin(angle) * 7
    var look = {
      ctx: ctx, kind: kind, colors: colors, back: back, hi: showHi, detail: showDetail,
      accent: showAccent, unit: unit, angle: angle, dark: darkGround
    }

    ctx.clearRect(0, 0, w, h)
    ctx.save()
    ctx.translate((w - unit * 100) / 2, (h - unit * 100) / 2)
    ctx.scale(unit, unit)

    if (w >= 30) {
      var lift = bob < 0 ? Math.min(1, -bob / 3.5) : 0
      var apex = hopLive ? (4 * hopP * (1 - hopP)) : 0
      var shadowW = (1 - 0.2 * lift) * (hopLive ? (1 - 0.3 * apex) : 1)
      var shadowA = 0.22 - 0.10 * Math.max(lift, apex * 0.45)
      ctx.save()
      ctx.translate(50, 91)
      ctx.scale(shadowW, 1)
      traceEllipse(ctx, 0, 0, 28, 4.5, 0)
      ctx.fillStyle = Qt.rgba(0, 0, 0, Math.max(0.08, shadowA))
      ctx.fill()
      ctx.restore()
    }

    var yOff = bob + settleY / unit
    if (hopLive) yOff += -14 * 4 * hopP * (1 - hopP)
    if (shakeLive) yOff = settleY / unit
    var xOff = shakeLive ? (8 * Math.sin(shakeP * Math.PI * 6) * (1 - shakeP)) : 0
    ctx.translate(xOff, shakeLive ? (settleY / unit) : yOff)
    var squash = (hopLive && (hopP < 0.12 || hopP > 0.88)) ? 0.9 : 1
    ctx.translate(0, 88)
    ctx.scale(1, squash)
    ctx.translate(0, -88)

    if (!ball) {
      ctx.save()
      ctx.translate(slab, 0)
      ctx.translate(50, 0)
      ctx.scale(Math.abs(turn), 1)
      ctx.translate(-50, 0)
      drawKind(look, "edge")
      ctx.restore()
    }

    ctx.save()
    if (!ball) {
      ctx.translate(50, 0)
      ctx.scale(turn, 1)
      ctx.translate(-50, 0)
    }
    drawKind(look, back && !ball ? "back" : "front")
    ctx.restore()
    ctx.restore()
  }

  function drawKind(look, phase) {
    var kind = look.kind
    if (kind === "football") drawFootball(look, phase)
    else if (kind === "baseball") drawBaseball(look, phase)
    else if (kind === "basketball") drawBasketball(look, phase)
    else if (kind === "car") drawCar(look, phase)
    else if (kind === "unicorn") drawUnicorn(look, phase)
    else if (kind === "tractor") drawTractor(look, phase)
    else if (kind === "robot") drawRobot(look, phase)
    else if (kind === "doll") drawDoll(look, phase)
    else drawPawn(look, phase)
  }

  function bodyFill(look, phase) {
    if (phase === "edge") return look.colors.edge
    if (phase === "back") return look.colors.shade
    return look.colors.base
  }

  function paintOutlined(look, phase, trace, fill) {
    var ctx = look.ctx
    var line = look.colors.line
    fillTrace(ctx, fill, trace)
    if (phase !== "edge")
      strokeTrace(ctx, line, phase === "back" ? 3 : 4, look.unit, trace)
  }

  function drawPawn(look, phase) {
    var ctx = look.ctx
    var fill = bodyFill(look, phase)
    var parts = [
      function() { traceRound(ctx, 22, 76, 56, 12, 6) },
      function() { tracePoly(ctx, [30, 76, 70, 76, 62, 60, 38, 60]) },
      function() { traceRound(ctx, 40, 40, 20, 26, 4) },
      function() { ctx.beginPath(); ctx.arc(50, 22, 15, 0, Math.PI * 2); ctx.closePath() }
    ]
    var i
    for (i = 0; i < parts.length; i++) paintOutlined(look, phase, parts[i], fill)
    if (phase !== "edge" && look.accent) {
      paintOutlined(look, phase, function() { traceRound(ctx, 30, 34, 40, 8, 4) }, look.colors.accent)
      if (phase !== "back") {
        for (i = 0; i < parts.length; i++)
          shadeClip(ctx, parts[i], look.colors.shade, 58, 0, 42, 100)
      }
    }
    if (phase === "front" && look.hi) {
      fillTrace(ctx, look.colors.hi, function() { traceEllipse(ctx, 43, 17, 5, 4, 0) })
      if (look.detail)
        fillTrace(ctx, look.colors.hi, function() { traceRound(ctx, 42, 48, 3, 14, 1.5) })
    }
    if (phase !== "edge" && look.dark && phase !== "back")
      strokeTrace(ctx, Qt.rgba(1, 1, 1, 0.18), 7, look.unit, function() { ctx.beginPath(); ctx.arc(50, 22, 15, 0, Math.PI * 2); ctx.closePath() })
  }

  function drawFootball(look, phase) {
    var ctx = look.ctx
    var shift = Math.sin(look.angle) * 18
    var rot = -18 * Math.PI / 180
    function axis(lx, ly) {
      var x = lx + shift
      return [50 + x * Math.cos(rot) - ly * Math.sin(rot), 56 + x * Math.sin(rot) + ly * Math.cos(rot)]
    }
    function body() { traceEllipse(ctx, 50, 56, 40, 25, -18) }
    paintOutlined(look, phase, body, bodyFill(look, phase))
    if (phase === "front" && !look.back) {
      shadeClip(ctx, body, look.colors.shade, 0, 62, 100, 30)
      if (look.accent) {
        var fade = Math.max(0, 1 - Math.abs(shift) / 22)
        ctx.save()
        ctx.globalAlpha = fade
        ctx.strokeStyle = look.colors.accent
        ctx.lineWidth = 4
        ctx.lineCap = "round"
        var a = axis(26, -10)
        var b = axis(26, 10)
        var c = axis(-26, -10)
        var d = axis(-26, 10)
        ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke()
        ctx.beginPath(); ctx.moveTo(c[0], c[1]); ctx.lineTo(d[0], d[1]); ctx.stroke()
        if (look.detail) {
          ctx.lineWidth = 3
          var p0 = axis(-14, 0)
          var p1 = axis(14, 0)
          ctx.beginPath(); ctx.moveTo(p0[0], p0[1]); ctx.lineTo(p1[0], p1[1]); ctx.stroke()
          var n
          for (n = -1; n <= 2; n++) {
            var up = axis(-8 + n * 6, -4)
          var dn = axis(-8 + n * 6, 4)
          ctx.beginPath(); ctx.moveTo(up[0], up[1]); ctx.lineTo(dn[0], dn[1]); ctx.stroke()
          }
        }
        ctx.restore()
      }
      if (look.hi) {
        var spot = axis(-8, -6)
        fillTrace(ctx, look.colors.hi, function() { traceEllipse(ctx, spot[0], spot[1], 8, 3.5, -18) })
      }
    }
  }

  function clipBall(ctx) {
    ctx.beginPath()
    ctx.arc(50, 52, 36, 0, Math.PI * 2)
    ctx.clip()
  }

  function drawBaseball(look, phase) {
    var ctx = look.ctx
    var shift = Math.sin(look.angle) * 30
    function body() { ctx.beginPath(); ctx.arc(50, 52, 36, 0, Math.PI * 2); ctx.closePath() }
    paintOutlined(look, phase, body, phase === "edge" ? look.colors.edge : "#F6F1E8")
    if (phase !== "front") return
    shadeClip(ctx, body, "#D4CBB8", 40, 48, 50, 46)
    if (look.accent) {
      ctx.save()
      clipBall(ctx)
      ctx.strokeStyle = look.colors.ink
      ctx.lineWidth = 3
      ctx.lineCap = "round"
      ctx.beginPath()
      ctx.arc(90 + shift, 52, 28, Math.PI * 0.55, Math.PI * 1.45)
      ctx.stroke()
      ctx.beginPath()
      ctx.arc(10 + shift, 52, 28, -Math.PI * 0.45, Math.PI * 0.45)
      ctx.stroke()
      if (look.detail) {
        ctx.lineWidth = 2
        var s
        for (s = 0; s < 5; s++) {
          var t1 = Math.PI * (0.7 + s * 0.14)
          stitch(ctx, 90 + shift, 52, 28, t1)
          var t2 = -Math.PI * 0.3 + s * 0.14
          stitch(ctx, 10 + shift, 52, 28, t2)
        }
      }
      ctx.restore()
    }
    if (look.hi) {
      ctx.save()
      ctx.globalAlpha = 0.8
      fillTrace(ctx, "#FFFFFF", function() { ctx.beginPath(); ctx.arc(38, 38, 5, 0, Math.PI * 2); ctx.closePath() })
      ctx.restore()
    }
  }

  function stitch(ctx, cx, cy, r, t) {
    var x = cx + Math.cos(t) * r
    var y = cy + Math.sin(t) * r
    var nx = Math.cos(t + Math.PI / 2) * 2.5
    var ny = Math.sin(t + Math.PI / 2) * 2.5
    ctx.beginPath()
    ctx.moveTo(x - nx, y - ny)
    ctx.lineTo(x + nx, y + ny)
    ctx.stroke()
  }

  function drawBasketball(look, phase) {
    var ctx = look.ctx
    var shift = Math.sin(look.angle) * 30
    function body() { ctx.beginPath(); ctx.arc(50, 52, 36, 0, Math.PI * 2); ctx.closePath() }
    paintOutlined(look, phase, body, bodyFill(look, phase))
    if (phase !== "front") return
    shadeClip(ctx, body, look.colors.shade, 40, 48, 50, 46)
    if (look.accent) {
      ctx.save()
      clipBall(ctx)
      ctx.strokeStyle = look.colors.accent
      ctx.lineWidth = 3.5
      ctx.lineCap = "round"
      ctx.beginPath(); ctx.moveTo(50 + shift, 16); ctx.lineTo(50 + shift, 88); ctx.stroke()
      ctx.beginPath(); ctx.moveTo(14, 52); ctx.lineTo(86, 52); ctx.stroke()
      ctx.beginPath(); ctx.arc(50 - 36 + shift, 52, 36, -Math.PI * 0.45, Math.PI * 0.45); ctx.stroke()
      ctx.beginPath(); ctx.arc(50 + 36 + shift, 52, 36, Math.PI * 0.55, Math.PI * 1.45); ctx.stroke()
      ctx.restore()
    }
    if (look.hi)
      fillTrace(ctx, look.colors.hi, function() { traceEllipse(ctx, 38, 36, 7, 4, -30) })
  }

  function drawCar(look, phase) {
    var ctx = look.ctx
    var fill = bodyFill(look, phase)
    function wedge() { tracePoly(ctx, [14, 62, 20, 50, 44, 48, 60, 42, 84, 52, 92, 62, 84, 68, 18, 68]) }
    paintOutlined(look, phase, wedge, fill)
    if (phase !== "edge" && look.accent) {
      paintOutlined(look, phase, function() { traceRound(ctx, 10, 36, 18, 5, 2) }, phase === "back" ? look.colors.shade : "#F5F5F5")
      paintOutlined(look, phase, function() { traceRound(ctx, 16, 38, 4, 18, 1) }, look.colors.shade)
    }
    if (phase === "front") {
      shadeClip(ctx, wedge, look.colors.shade, 10, 62, 84, 12)
      if (look.accent)
        shadeClip(ctx, wedge, "#F5F5F5", 30, 56, 48, 4)
      if (look.hi) {
        paintOutlined(look, phase, function() { traceEllipse(ctx, 52, 44, 10, 7, 0) }, look.colors.hi)
      }
    }
    wheel(look, phase, 28, 75, 13, 5)
    wheel(look, phase, 72, 75, 13, 5)
  }

  function wheel(look, phase, cx, cy, r, hub) {
    var ctx = look.ctx
    function tyre() { ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.closePath() }
    paintOutlined(look, phase, tyre, "#2B2F36")
    if (phase === "edge") return
    if (look.dark)
      strokeTrace(ctx, Qt.rgba(1, 1, 1, 0.18), 7, look.unit, tyre)
    fillTrace(ctx, "#A9B0BA", function() { ctx.beginPath(); ctx.arc(cx, cy, hub, 0, Math.PI * 2); ctx.closePath() })
    if (phase === "front" && look.detail && look.kind !== "tractor") {
      ctx.strokeStyle = "#2B2F36"
      ctx.lineWidth = 2
      ctx.lineCap = "round"
      var spin = look.angle * 3
      var k
      for (k = 0; k < 3; k++) {
        var t = spin + k * Math.PI / 3
        ctx.beginPath()
        ctx.moveTo(cx + Math.cos(t) * (hub - 1), cy + Math.sin(t) * (hub - 1))
        ctx.lineTo(cx - Math.cos(t) * (hub - 1), cy - Math.sin(t) * (hub - 1))
        ctx.stroke()
      }
    }
  }

  function drawUnicorn(look, phase) {
    var ctx = look.ctx
    var fill = bodyFill(look, phase)
    var far = look.colors.shade
    paintOutlined(look, phase, function() { traceRound(ctx, 24, 44, 44, 26, 13) }, fill)
    var legs = [28, 36, 56, 63]
    var i
    for (i = 0; i < legs.length; i++) {
      var legFill = (i === 1 || i === 2) ? far : fill
      if (phase === "back") legFill = (i === 0 || i === 3) ? far : fill
      var x = legs[i]
      paintOutlined(look, phase, function() { traceRound(ctx, x, 64, 7, 22, 3.5) }, legFill)
    }
    paintOutlined(look, phase, function() { tracePoly(ctx, [58, 46, 66, 24, 80, 30, 72, 50]) }, fill)
    paintOutlined(look, phase, function() { traceEllipse(ctx, 82, 28, 12, 9, 20) }, fill)
    if (phase === "front" && look.hi)
      fillTrace(ctx, look.colors.hi, function() { traceEllipse(ctx, 89, 32, 4, 3, 20) })
    paintOutlined(look, phase, function() { tracePoly(ctx, [78, 22, 84, 22, 82, 4]) }, "#FFF1B8")
    if (phase === "front" && look.detail) {
      ctx.strokeStyle = "#E6C15A"
      ctx.lineWidth = 2
      ctx.beginPath(); ctx.moveTo(79, 18); ctx.lineTo(83, 16); ctx.stroke()
      ctx.beginPath(); ctx.moveTo(79, 14); ctx.lineTo(83, 12); ctx.stroke()
    }
    paintOutlined(look, phase, function() { tracePoly(ctx, [73, 21, 77, 21, 75, 14]) }, look.colors.shade)
    if (phase !== "edge") {
      var mane = [[64, 22], [68, 30], [66, 38]]
      for (i = 0; i < mane.length; i++) {
        var mx = mane[i][0]
        var my = mane[i][1]
        fillTrace(ctx, look.colors.accent, function() { ctx.beginPath(); ctx.arc(mx, my, 6, 0, Math.PI * 2); ctx.closePath() })
      }
      fillTrace(ctx, look.colors.accent, function() { ctx.beginPath(); ctx.arc(22, 48, 6, 0, Math.PI * 2); ctx.closePath() })
      fillTrace(ctx, look.colors.accent, function() { ctx.beginPath(); ctx.arc(18, 58, 5, 0, Math.PI * 2); ctx.closePath() })
      fillTrace(ctx, "#C04A86", function() { ctx.beginPath(); ctx.arc(14, 68, 4, 0, Math.PI * 2); ctx.closePath() })
    }
    if (phase === "front" && look.hi)
      fillTrace(ctx, look.colors.hi, function() { traceEllipse(ctx, 40, 52, 10, 4, 0) })
  }

  function drawTractor(look, phase) {
    var ctx = look.ctx
    var fill = bodyFill(look, phase)
    function hood() { traceRound(ctx, 52, 46, 34, 18, 5) }
    function cab() { traceRound(ctx, 24, 26, 30, 38, 5) }
    paintOutlined(look, phase, cab, fill)
    paintOutlined(look, phase, hood, fill)
    if (phase === "front") {
      shadeClip(ctx, cab, look.colors.shade, 24, 50, 30, 16)
      shadeClip(ctx, hood, look.colors.shade, 52, 56, 34, 10)
      fillTrace(ctx, "#CFE8F5", function() { traceRound(ctx, 29, 31, 20, 18, 3) })
      if (look.detail)
        fillTrace(ctx, look.colors.hi, function() { traceRound(ctx, 31, 33, 6, 14, 2) })
    }
    paintOutlined(look, phase, function() { traceRound(ctx, 20, 22, 38, 6, 3) }, look.colors.shade)
    paintOutlined(look, phase, function() { traceRound(ctx, 76, 32, 5, 16, 2) }, "#2B2F36")
    paintOutlined(look, phase, function() { traceRound(ctx, 24, 62, 62, 6, 2) }, look.colors.shade)
    tractorWheel(look, phase, 36, 70, 18, 8)
    tractorWheel(look, phase, 76, 76, 12, 5)
  }

  function tractorWheel(look, phase, cx, cy, r, hub) {
    var ctx = look.ctx
    function tyre() { ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.closePath() }
    paintOutlined(look, phase, tyre, "#2B2F36")
    if (phase === "edge") return
    fillTrace(ctx, look.colors.accent, function() { ctx.beginPath(); ctx.arc(cx, cy, hub, 0, Math.PI * 2); ctx.closePath() })
    fillTrace(ctx, "#2B2F36", function() { ctx.beginPath(); ctx.arc(cx, cy, hub * 0.32, 0, Math.PI * 2); ctx.closePath() })
    if (phase === "front" && look.detail) {
      ctx.strokeStyle = "#3A3A3A"
      ctx.lineWidth = 2
      var spin = look.angle * 2
      var k
      for (k = 0; k < 8; k++) {
        var t = spin + k * Math.PI / 4
        ctx.beginPath()
        ctx.moveTo(cx + Math.cos(t) * (r - 3), cy + Math.sin(t) * (r - 3))
        ctx.lineTo(cx + Math.cos(t) * (r - 0.5), cy + Math.sin(t) * (r - 0.5))
        ctx.stroke()
      }
    }
  }

  function drawRobot(look, phase) {
    var ctx = look.ctx
    var fill = bodyFill(look, phase)
    paintOutlined(look, phase, function() { traceRound(ctx, 48, 4, 4, 12, 1) }, look.colors.shade)
    if (phase !== "edge")
      fillTrace(ctx, look.colors.accent, function() { ctx.beginPath(); ctx.arc(50, 5, 4, 0, Math.PI * 2); ctx.closePath() })
    function head() { traceRound(ctx, 28, 14, 44, 28, 7) }
    paintOutlined(look, phase, head, fill)
    if (phase === "front") {
      fillTrace(ctx, "#1F2937", function() { traceRound(ctx, 34, 22, 32, 8, 4) })
      var alpha = 0.6 + 0.4 * Math.max(0, Math.min(1, root.glow))
      ctx.save()
      ctx.globalAlpha = root.moving ? alpha : 1
      fillTrace(ctx, look.colors.accent, function() { traceRound(ctx, 36, 24, 18, 4, 2) })
      ctx.restore()
      if (look.hi)
        fillTrace(ctx, look.colors.hi, function() { traceRound(ctx, 32, 16, 6, 10, 3) })
    } else if (phase === "back" && look.detail) {
      fillTrace(ctx, look.colors.shade, function() { ctx.beginPath(); ctx.arc(40, 26, 2.5, 0, Math.PI * 2); ctx.closePath() })
      fillTrace(ctx, look.colors.shade, function() { ctx.beginPath(); ctx.arc(60, 26, 2.5, 0, Math.PI * 2); ctx.closePath() })
    }
    paintOutlined(look, phase, function() { traceRound(ctx, 44, 42, 12, 5, 2) }, look.colors.shade)
    function torso() { traceRound(ctx, 24, 47, 52, 26, 6) }
    paintOutlined(look, phase, torso, fill)
    if (phase === "front") {
      ctx.save()
      ctx.globalAlpha = 0.6 + 0.4 * (root.moving ? root.glow : 1)
      fillTrace(ctx, look.colors.accent, function() { ctx.beginPath(); ctx.arc(50, 60, 5, 0, Math.PI * 2); ctx.closePath() })
      ctx.restore()
      if (look.detail)
        strokeTrace(ctx, look.colors.hi, 2, look.unit, function() { ctx.beginPath(); ctx.arc(50, 60, 7, 0, Math.PI * 2); ctx.closePath() })
    }
    paintOutlined(look, phase, function() { traceRound(ctx, 12, 50, 10, 20, 5) }, look.colors.shade)
    paintOutlined(look, phase, function() { traceRound(ctx, 78, 50, 10, 20, 5) }, look.colors.shade)
    paintOutlined(look, phase, function() { traceRound(ctx, 31, 73, 14, 15, 4) }, look.colors.shade)
    paintOutlined(look, phase, function() { traceRound(ctx, 55, 73, 14, 15, 4) }, look.colors.shade)
    if (phase !== "edge" && look.dark)
      strokeTrace(ctx, Qt.rgba(1, 1, 1, 0.18), 7, look.unit, head)
  }

  function drawDoll(look, phase) {
    var ctx = look.ctx
    var fill = bodyFill(look, phase)
    var skin = "#F2D3B3"
    var hair = "#8A5A3C"
    function dress() { tracePoly(ctx, [36, 40, 64, 40, 78, 86, 22, 86]) }
    paintOutlined(look, phase, dress, fill)
    if (phase === "front") {
      shadeClip(ctx, dress, look.colors.shade, 22, 80, 56, 8)
      if (look.detail) {
        var d
        for (d = 0; d < 3; d++)
          fillTrace(ctx, skin, function() { ctx.beginPath(); ctx.arc(34 + d * 16, 84, 2.2, 0, Math.PI * 2); ctx.closePath() })
      }
      if (look.detail)
        fillTrace(ctx, look.colors.hi, function() { traceRound(ctx, 38, 48, 4, 22, 2) })
    }
    if (phase === "front") {
      paintOutlined(look, phase, function() { traceEllipse(ctx, 28, 52, 5, 10, -18) }, skin)
      paintOutlined(look, phase, function() { traceEllipse(ctx, 72, 52, 5, 10, 18) }, skin)
    }
    paintOutlined(look, phase, function() { traceRound(ctx, 45, 32, 10, 9, 3) }, skin)
    paintOutlined(look, phase, function() { ctx.beginPath(); ctx.arc(50, 22, 15, 0, Math.PI * 2); ctx.closePath() }, skin)
    ctx.save()
    ctx.beginPath(); ctx.arc(50, 22, 15, 0, Math.PI * 2); ctx.clip()
    ctx.fillStyle = hair
    if (phase === "back") ctx.fillRect(35, 6, 30, 32)
    else ctx.fillRect(35, 6, 30, 14)
    ctx.restore()
    fillTrace(ctx, hair, function() { ctx.beginPath(); ctx.arc(33, 17, 6, 0, Math.PI * 2); ctx.closePath() })
    fillTrace(ctx, hair, function() { ctx.beginPath(); ctx.arc(67, 17, 6, 0, Math.PI * 2); ctx.closePath() })
    if (phase !== "edge") {
      fillTrace(ctx, look.colors.base, function() { ctx.beginPath(); ctx.arc(50, 10, 4, 0, Math.PI * 2); ctx.closePath() })
      if (phase === "front" && look.detail) {
        fillTrace(ctx, look.colors.base, function() { tracePoly(ctx, [46, 10, 42, 16, 48, 14]) })
        fillTrace(ctx, look.colors.base, function() { tracePoly(ctx, [54, 10, 58, 16, 52, 14]) })
      }
    }
    if (phase === "front" && look.hi) {
      ctx.save()
      ctx.globalAlpha = 0.6
      fillTrace(ctx, "#FFFFFF", function() { traceEllipse(ctx, 44, 12, 4, 2.5, 0) })
      ctx.restore()
    }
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

  Item {
    anchors.fill: parent

    Canvas {
      id: body
      anchors.fill: parent
      antialiasing: true
      onPaint: root.paintToy(getContext("2d"), width, height)
      Component.onCompleted: {
        requestPaint()
        root.syncMotion()
      }
    }
  }
}
