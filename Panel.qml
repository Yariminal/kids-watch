import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui

Panel {
  id: root
  moduleName: "kids.watch"
  ipcTarget: "kids.watch"
  manageIpc: false

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  property string home: Quickshell.env("HOME")
  readonly property string cli: home + "/.config/omarchy/plugins/kids.watch/daemon/kids-watch.py"
  property var state: ({})
  property double nowMs: Date.now()
  property string page: ""
  property string pinBuffer: ""
  property string pinFirst: ""
  property string pinMode: "create"
  property string unlockedPin: ""
  property double unlockedUntil: 0
  property string notice: ""
  property string kidName: ""
  property int kidAge: 7
  property int cursorIndex: 0
  property var jobs: []
  property var currentJob: null
  property string gameAnswer: ""
  property string seenKidId: ""
  property string seenGameStatus: ""
  property bool lowLatched: false
  property bool timeUpSeen: false
  property int hopToken: 0
  property int waveToken: 0
  property int shakeToken: 0
  property int settleToken: 0
  property int answerToken: 0
  property int playToken: 0
  property int leanToken: 0
  property var introDone: []
  property bool introBusy: false

  readonly property bool parentOpen: unlockedPin !== "" && nowMs < unlockedUntil
  readonly property bool daemonLive: Number(state.updated_at || 0) > 0 && (nowMs / 1000 - Number(state.updated_at)) < 8
  readonly property color foreground: bar ? bar.foreground : Commons.Color.foreground
  readonly property color urgent: bar ? bar.urgent : Commons.Color.urgent
  readonly property string fontFamily: bar ? bar.fontFamily : Style.font.family
  readonly property int dayLeft: liveSeconds(state.remaining_day)
  readonly property int turnLeft: liveSeconds(state.remaining_turn)
  readonly property bool hasDay: state.remaining_day !== null && state.remaining_day !== undefined
  readonly property bool hasTurn: state.remaining_turn !== null && state.remaining_turn !== undefined
  readonly property int heroSeconds: {
    if (!state.armed) return -1
    if (hasDay && hasTurn) return Math.min(dayLeft, turnLeft)
    if (hasDay) return dayLeft
    if (hasTurn) return turnLeft
    return -1
  }
  readonly property string barText: {
    if (!state.armed || heroSeconds < 0) return ""
    var minutes = Math.ceil(heroSeconds / 60)
    if (minutes >= 60) return strings.t("bar.hours").arg(Commons.I18n.formatNumber(Math.floor(minutes / 60)))
    return strings.t("bar.minutes").arg(Commons.I18n.formatNumber(minutes))
  }
  readonly property bool alert: state.over_day === true || !!(state.video && state.video.id && state.video.status === "blocked")
  readonly property var actionItems: buildActions()
  readonly property string heroTitle: {
    if (!daemonLive && !state.pin_set) return strings.t("hero.starting")
    if (!state.pin_set || !(state.kids && state.kids.length)) return strings.t("hero.setup")
    if (state.over_day === true) return strings.t("hero.timeUp")
    if (heroSeconds < 0) return strings.t("hero.noLimit")
    return clockText(heroSeconds)
  }
  readonly property int earnedLeft: Number(state.earned_sec || 0)
  readonly property var game: state.game || ({})
  readonly property bool gamePlaying: !!(game.kind && (game.status === "playing" || game.status === "try_again" || game.status === "listening"))
  readonly property string heroSub: {
    if (page === "games" && earnedLeft > 0) return strings.t("hero.earned").arg(clockText(earnedLeft))
    if (state.video && state.video.status === "checking") return strings.t("hero.checking")
    if (earnedLeft > 0 && state.armed) return strings.t("hero.earned").arg(clockText(earnedLeft))
    if (state.kid_count > 1 && state.active_kid_name) return strings.t("hero.turn").arg(state.active_kid_name)
    if (state.armed && hasDay) return strings.t("hero.dayLeft").arg(clockText(dayLeft))
    if (!daemonLive) return strings.t("hero.starting")
    return strings.t("hero.watching")
  }
  readonly property real budgetFraction: {
    var left = hasTurn && (!hasDay || turnLeft < dayLeft) ? turnLeft : dayLeft
    var budget = hasTurn && (!hasDay || turnLeft < dayLeft)
      ? Number(state.turn_minutes || 0) * 60
      : Number(state.daily_minutes || 0) * 60
    if (!state.armed || budget <= 0) return 0
    return Math.max(0, Math.min(1, left / budget))
  }
  readonly property bool kidWatch: page === "" && state.armed === true
  readonly property string activeShape: state.active_kid_shape || "pawn"
  readonly property bool palMotion: state.pal_motion !== false
  readonly property var loudItems: actionItems.filter(function(item) { return item && item.quiet === false })
  readonly property var quietItems: actionItems.filter(function(item) { return !item || item.quiet !== false })

  function liveSeconds(base) {
    if (base === null || base === undefined || base === "") return 0
    var left = Number(base)
    if (state.counting === true && daemonLive) {
      var elapsed = nowMs / 1000 - Number(state.updated_at || 0)
      if (elapsed > 0 && elapsed < 8) left -= elapsed
    }
    return Math.max(0, Math.floor(left))
  }

  function clockText(total) {
    var sec = Math.max(0, Number(total) || 0)
    var h = Math.floor(sec / 3600)
    var m = Math.floor((sec % 3600) / 60)
    var s = Math.floor(sec % 60)
    function pair(n) {
      return Commons.I18n.formatNumber(Math.floor(n / 10)) + Commons.I18n.formatNumber(n % 10)
    }
    if (h > 0) return Commons.I18n.formatNumber(h) + ":" + pair(m) + ":" + pair(s)
    return pair(m) + ":" + pair(s)
  }

  function videoLine() {
    var video = state.video || ({})
    var title = String(video.title || video.id || "")
    if (video.status === "checking") {
      if (!title) return strings.t("hero.checking")
      return strings.t("video.checking").arg(title)
    }
    if (!video.id) return strings.t("video.none")
    if (video.status === "blocked") return strings.t("video.blocked").arg(String(video.reason || title))
    if (video.status === "ok") return strings.t("video.ok").arg(String(video.reason || title))
    return title
  }

  function minutesText(value) {
    if (!value) return strings.t("parent.off")
    return strings.t("parent.minutes").arg(Commons.I18n.formatNumber(value))
  }

  function palName(shape) {
    if (shape === "football") return strings.t("pal.football")
    if (shape === "baseball") return strings.t("pal.baseball")
    if (shape === "basketball") return strings.t("pal.basketball")
    if (shape === "car") return strings.t("pal.car")
    if (shape === "unicorn") return strings.t("pal.unicorn")
    if (shape === "tractor") return strings.t("pal.tractor")
    if (shape === "robot") return strings.t("pal.robot")
    if (shape === "doll") return strings.t("pal.doll")
    return strings.t("pal.pawn")
  }

  function buildActions() {
    var items = []
    var _page = page
    var _open = parentOpen
    var _state = state
    var _game = _state.game || ({})
    if (_page === "pin") return items
    if (_page === "games") {
      var playing = _game.kind && (_game.status === "playing" || _game.status === "try_again" || _game.status === "listening")
      if (!playing && _state.level_offer) {
        items.push({ id: "level-yes", label: strings.t("level.yes"), value: "", quiet: false })
        items.push({ id: "level-not-yet", label: strings.t("level.notYet"), value: "", quiet: true })
      }
      if (!playing) {
        items.push({ id: "game-math", label: _game.status === "won" ? strings.t("games.another") : strings.t("games.math"), value: "", quiet: false })
        items.push({ id: "game-reading", label: strings.t("games.reading"), value: "", quiet: false })
      } else if (_game.kind === "reading") {
        var listening = _game.status === "listening"
        items.push({
          id: listening ? "game-listening" : "game-listen",
          label: listening ? strings.t("games.listening") : strings.t("games.listen"),
          value: listening ? "" : strings.t("games.reward").arg(clockText(_game.reward_sec || 0)),
          quiet: false
        })
      }
      items.push({ id: "back", label: strings.t("games.back"), value: "", quiet: true })
      if (playing) items.push({ id: "game-cancel", label: strings.t("games.cancel"), value: "", quiet: true })
      return items
    }
    if (_page === "parent") {
      items.push({ id: "back", label: strings.t("action.back"), value: "" })
      items.push({ id: "daily", label: strings.t("parent.daily"), value: minutesText(_state.daily_minutes), adjustable: true })
      items.push({ id: "turn", label: strings.t("parent.turn"), value: minutesText(_state.turn_minutes), adjustable: true })
      items.push({ id: "videos", label: strings.t("parent.videos"), value: _state.moderator ? "On" : "Off" })
      items.push({ id: "turn-lock", label: strings.t("parent.turnLock"), value: _state.turn_lock === false ? "Off" : "On" })
      items.push({ id: "lock", label: strings.t("parent.lock"), value: _state.enforce_time ? "On" : "Off" })
      items.push({ id: "pause", label: strings.t("parent.pause"), value: _state.enforce_video ? "On" : "Off" })
      items.push({ id: "judge", label: strings.t("parent.judge"), value: _state.judge === "active" ? strings.t("parent.active") : strings.t("parent.youngest") })
      items.push({ id: "pal-motion", label: strings.t("parent.palMotion"), value: _state.pal_motion === false ? "Off" : "On" })
      items.push({ id: "add-time", label: strings.t("action.addTime"), value: "" })
      if (_state.video && _state.video.id) items.push({ id: "allow", label: strings.t("action.allow"), value: "" })
      items.push({ id: "add-kid", label: strings.t("action.addKid"), value: "" })
      var kids = _state.kids || []
      for (var i = 0; i < kids.length; i++) {
        items.push({
          id: "age:" + kids[i].id,
          label: String(kids[i].name || ""),
          value: strings.t("parent.age").arg(Commons.I18n.formatNumber(kids[i].age)),
          adjustable: true
        })
        items.push({
          id: "pal:" + kids[i].id,
          label: strings.t("parent.pal"),
          value: palName(kids[i].shape),
          adjustable: true,
          markShape: String(kids[i].shape || "pawn")
        })
        items.push({ id: "remove:" + kids[i].id, label: strings.t("parent.remove").arg(String(kids[i].name || "")), value: "" })
      }
      items.push({ id: "lock-parent", label: strings.t("action.lockParent"), value: "" })
      return items
    }
    if (_page === "" && _state.armed) {
      if (_state.level_offer) {
        items.push({ id: "level-yes", label: strings.t("level.yes"), value: "", quiet: false })
        items.push({ id: "level-not-yet", label: strings.t("level.notYet"), value: "", quiet: true })
      }
      items.push({ id: "games", label: strings.t("action.games"), value: "", quiet: false })
      if (_state.kid_count > 1) items.push({ id: "end", label: strings.t("action.done"), value: "", quiet: false })
      items.push({ id: "parent", label: strings.t("action.parent"), value: "", quiet: true })
      return items
    }
    if (!_state.pin_set) items.push({ id: "setpin", label: strings.t("action.setPin"), value: "" })
    else items.push({ id: "parent", label: strings.t("action.parent"), value: "" })
    if (_state.kid_count > 1) items.push({ id: "end", label: strings.t("action.done"), value: "" })
    return items
  }

  function envPin(extra) {
    var env = extra || ({})
    if (unlockedPin !== "") env["KIDS_WATCH_PIN"] = unlockedPin
    return env
  }

  function enqueue(args, env, kind) {
    jobs.push({ args: args, env: env || ({}), kind: kind || "" })
    pump()
  }

  function pump() {
    if (cmd.running || jobs.length === 0) return
    currentJob = jobs.shift()
    cmd.environment = currentJob.env
    cmd.command = ["python3", cli].concat(currentJob.args)
    cmd.running = true
  }

  function flash(text) {
    notice = text
    noticeTimer.restart()
  }

  function rememberPin(pin) {
    unlockedPin = pin
    unlockedUntil = Date.now() + 180000
    pinBuffer = ""
    pinFirst = ""
  }

  function openPin(mode) {
    pinMode = mode
    pinBuffer = ""
    if (mode !== "confirm") pinFirst = ""
    page = "pin"
    cursorIndex = 0
  }

  function submitPin() {
    if (pinBuffer.length < 4) {
      flash(strings.t("pin.short"))
      return
    }
    if (pinMode === "create") {
      pinFirst = pinBuffer
      pinBuffer = ""
      pinMode = "confirm"
      return
    }
    if (pinMode === "confirm") {
      if (pinBuffer !== pinFirst) {
        flash(strings.t("pin.mismatch"))
        pinBuffer = ""
        pinFirst = ""
        pinMode = "create"
        return
      }
      var env = ({})
      env["KIDS_WATCH_NEW_PIN"] = pinBuffer
      if (unlockedPin !== "") env["KIDS_WATCH_PIN"] = unlockedPin
      var created = pinBuffer
      enqueue(["set-pin"], env, "set-pin")
      pinFirst = created
      return
    }
    var check = ({})
    check["KIDS_WATCH_PIN"] = pinBuffer
    pinFirst = pinBuffer
    enqueue(["check-pin"], check, "check-pin")
  }

  function pushDigit(digit) {
    if (page !== "pin" || pinBuffer.length >= 8) return
    pinBuffer = pinBuffer + digit
  }

  function activate(id) {
    if (id === "setpin") openPin("create")
    else if (id === "parent") {
      if (parentOpen) page = "parent"
      else openPin("unlock")
    } else if (id === "back") page = ""
    else if (id === "games") {
      page = "games"
      gameAnswer = ""
      cursorIndex = 0
    } else if (id === "game-math") {
      gameAnswer = ""
      enqueue(["game-start", "math"], ({}), "game")
    } else if (id === "game-reading") enqueue(["game-start", "reading"], ({}), "game")
    else if (id === "game-cancel") {
      gameAnswer = ""
      enqueue(["game-cancel"], ({}), "game")
    } else if (id === "game-submit") submitGameAnswer()
    else if (id === "game-listen") enqueue(["game-listen"], ({}), "game-listen")
    else if (id === "game-listening") return
    else if (id === "level-yes") enqueue(["level-yes"], ({}), "level")
    else if (id === "level-not-yet") enqueue(["level-not-yet"], ({}), "level")
    else if (id === "turn-lock") enqueue(["set-choice", "turn_lock", state.turn_lock === false ? "on" : "off"], envPin(), "choice")
    else if (id === "pal-motion") enqueue(["set-choice", "pal_motion", state.pal_motion === false ? "on" : "off"], envPin(), "choice")
    else if (id === "end") enqueue(["end-turn"], ({}), "end-turn")
    else if (id === "lock-parent") {
      unlockedPin = ""
      unlockedUntil = 0
      page = ""
    } else if (id === "add-time") enqueue(["add-time", "15"], envPin(), "add-time")
    else if (id === "allow") enqueue(["allow-video"], envPin(), "allow")
    else if (id === "videos") enqueue(["set-choice", "moderator", state.moderator ? "off" : "on"], envPin(), "choice")
    else if (id === "lock") enqueue(["set-choice", "enforce_time", state.enforce_time ? "off" : "on"], envPin(), "choice")
    else if (id === "pause") enqueue(["set-choice", "enforce_video", state.enforce_video ? "off" : "on"], envPin(), "choice")
    else if (id === "judge") enqueue(["set-choice", "judge", state.judge === "active" ? "youngest" : "active"], envPin(), "choice")
    else if (id === "add-kid") addKid()
    else if (String(id).indexOf("remove:") === 0) enqueue(["remove-kid", String(id).substring(7)], envPin(), "remove")
  }

  function submitGameAnswer() {
    if (!gameAnswer.length) {
      flash(strings.t("games.submit"))
      return
    }
    enqueue(["game-answer", gameAnswer], ({}), "game")
    gameAnswer = ""
  }

  function pushGameDigit(digit) {
    if (page !== "games" || gameAnswer.length >= 6) return
    gameAnswer = gameAnswer + digit
  }

  function nudge(id, direction) {
    if (id === "daily") {
      var daily = Math.max(0, Math.min(600, Number(state.daily_minutes || 0) + direction * 15))
      enqueue(["set-minutes", "daily_minutes", String(daily)], envPin(), "minutes")
    } else if (id === "turn") {
      var turn = Math.max(0, Math.min(180, Number(state.turn_minutes || 0) + direction * 5))
      enqueue(["set-minutes", "turn_minutes", String(turn)], envPin(), "minutes")
    } else if (String(id).indexOf("age:") === 0) {
      var kidId = String(id).substring(4)
      var age = 7
      var kids = state.kids || []
      for (var i = 0; i < kids.length; i++) if (kids[i].id === kidId) age = Number(kids[i].age)
      age = Math.max(1, Math.min(17, age + direction))
      enqueue(["set-age", kidId, String(age)], envPin(), "age")
    } else if (String(id).indexOf("pal:") === 0) {
      enqueue(["set-pal", String(id).substring(4), "shape", String(direction)], envPin(), "pal")
    }
  }

  function rowSelected(id) {
    if (page === "pin" || !actionItems.length) return false
    var item = actionItems[Math.max(0, Math.min(actionItems.length - 1, cursorIndex))]
    return !!(item && item.id === id)
  }

  function noteKidAndGame() {
    var id = String(state.active_kid || "")
    if (id === "") {
      seenKidId = ""
    } else {
      if (seenKidId !== "" && id !== seenKidId && (page === "" || page === "games"))
        waveToken = waveToken + 1
      seenKidId = id
    }
    var st = String((state.game && state.game.status) || "")
    if (page === "games") {
      var missed = heardNothing()
      if (st === "won" && seenGameStatus !== "won") {
        hopToken = hopToken + 1
        answerToken = answerToken + 1
      }
      if (st === "try_again" && seenGameStatus !== "try_again") {
        if (missed) leanToken = leanToken + 1
        else shakeToken = shakeToken + 1
      }
    }
    seenGameStatus = st
    refreshIntro()
  }

  function heardNothing() {
    return String((game && game.message) || "").indexOf("did not catch") >= 0
  }

  readonly property bool readingNow: {
    var kind = String((game && game.kind) || "")
    var st = String((game && game.status) || "")
    var prompt = String((game && game.prompt) || "")
    return kind === "reading" && prompt.length > 0
        && (st === "playing" || st === "listening" || st === "try_again" || st === "won")
  }
  readonly property string gameMoment: {
    if (page !== "games") return "free"
    if (state.level_offer && !gamePlaying) return "teach"
    if (readingNow) return "read"
    if (gamePlaying) return "play"
    return "free"
  }
  readonly property string gameGaze: {
    var st = String((game && game.status) || "")
    if (page === "games" && state.level_offer && !gamePlaying) return "child"
    if (gameMoment !== "read") return "free"
    if (st === "listening") return "story"
    if (st === "try_again" && String((game && game.message) || "").indexOf("did not catch") < 0) return "story"
    return "child"
  }
  readonly property bool gameSpeaking: {
    if (page === "games" && state.level_offer && !gamePlaying) return true
    if (gameMoment !== "read") return false
    if (String((game && game.status) || "") !== "playing") return false
    return String((game && game.hint) || "").length > 0
  }

  function controlSeen(control) {
    var remote = state.pal_seen || []
    var i
    for (i = 0; i < remote.length; i++) if (remote[i] === control) return true
    var key = String(state.active_kid || "") + ":" + control
    for (i = 0; i < introDone.length; i++) if (introDone[i] === key) return true
    return false
  }

  function markIntro(control) {
    var kid = String(state.active_kid || "")
    if (!palMotion || !kid || introBusy || controlSeen(control)) return false
    var next = introDone.slice()
    next.push(kid + ":" + control)
    introDone = next
    introBusy = true
    leanToken = leanToken + 1
    enqueue(["pal-seen", control], ({}), "pal")
    introTimer.restart()
    return true
  }

  // The first time a kid meets one of the five lesson controls, the pal
  // leans toward it once. Pad, Check, Read aloud, Learning games, Done.
  function refreshIntro() {
    if (!palMotion || introBusy || state.level_offer) return
    if (page === "" && kidWatch) {
      if (markIntro("games")) return
      if (state.kid_count > 1 && markIntro("done")) return
      return
    }
    if (page === "games" && gamePlaying && game.kind === "math") {
      if (markIntro("pad")) return
      if (markIntro("check")) return
      return
    }
    if (page === "games" && gamePlaying && game.kind === "reading")
      markIntro("read")
  }

  function noteTimeUp() {
    var over = state.over_day === true
    if (over && !timeUpSeen && (kidWatch || page === "games"))
      shakeToken = shakeToken + 1
    timeUpSeen = over
  }

  function noteLowTime() {
    if (budgetFraction >= 0.2) {
      lowLatched = false
      return
    }
    if (!opened || page !== "" || !state.armed || state.over_day === true || budgetFraction <= 0) return
    if (lowLatched) return
    lowLatched = true
    hopToken = hopToken + 1
  }

  function addKid() {
    var name = kidName.replace(/^\s+|\s+$/g, "")
    if (!name.length) return
    enqueue(["add-kid", name, String(kidAge)], envPin(), "add-kid")
    kidName = ""
    nameField.text = ""
  }

  function moveCursor(dx, dy) {
    if (page === "pin") return
    if (dx !== 0 && actionItems.length) {
      var item = actionItems[Math.max(0, Math.min(actionItems.length - 1, cursorIndex))]
      if (item && item.adjustable) nudge(item.id, dx)
      return
    }
    if (dy === 0 || !actionItems.length) return
    cursorIndex = Math.max(0, Math.min(actionItems.length - 1, cursorIndex + dy))
  }

  function applyRaw(raw) {
    try {
      var parsed = JSON.parse(raw || "")
      if (parsed && typeof parsed === "object") state = parsed
    } catch (e) {}
  }

  function finishJob(code) {
    var job = currentJob || ({})
    var err = String(cmdErr.text || "").trim()
    if (job.kind === "check-pin") {
      if (code === 0) {
        rememberPin(pinFirst)
        page = "parent"
      } else flash(strings.t("pin.wrong"))
      pinBuffer = ""
    } else if (job.kind === "set-pin") {
      if (code === 0) {
        rememberPin(pinFirst)
        page = "parent"
      } else flash(err || strings.t("error.command"))
    } else if (code !== 0 && err) flash(err)
    var out = String(cmdOut.text || "").trim()
    if (code === 0 && out.charAt(0) === "{") applyRaw(out)
    currentJob = null
    pump()
  }

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  onActionItemsChanged: if (cursorIndex >= actionItems.length) cursorIndex = 0
  onStateChanged: {
    noteKidAndGame()
    noteTimeUp()
  }
  onPageChanged: {
    noteLowTime()
    refreshIntro()
  }
  onGameAnswerChanged: refreshIntro()
  onBudgetFractionChanged: noteLowTime()
  onOpenedChanged: if (opened) {
    settleToken = settleToken + 1
    noteLowTime()
  }

  Timer {
    interval: 1000
    running: true
    repeat: true
    onTriggered: root.nowMs = Date.now()
  }

  Timer {
    id: noticeTimer
    interval: 2800
    onTriggered: root.notice = ""
  }

  Timer {
    id: introTimer
    interval: 1100
    onTriggered: {
      root.introBusy = false
      root.refreshIntro()
    }
  }

  Timer {
    interval: 60000
    repeat: true
    running: root.opened && root.palMotion && root.kidWatch && !root.introBusy
        && root.state.level_offer !== true
        && !(root.state.playing || root.state.live_playing)
    onTriggered: root.playToken = root.playToken + 1
  }

  Timer {
    interval: 2000
    running: true
    repeat: true
    onTriggered: stateFile.reload()
  }

  FileView {
    id: stateFile
    path: root.home + "/.local/state/kids-watch/state.json"
    watchChanges: true
    printErrors: false
    blockLoading: true
    onLoaded: root.applyRaw(text())
    onFileChanged: reload()
  }

  Process {
    id: cmd
    stdout: StdioCollector { id: cmdOut; waitForEnd: true }
    stderr: StdioCollector { id: cmdErr; waitForEnd: true }
    onExited: function(code) { root.finishJob(code) }
  }

  ShellIpc {
    target: root.ipcTarget
    function open(): void { root.open() }
    function close(): void { root.close() }
    function show(): void { root.open() }
    function hide(): void { root.close() }
    function toggle(): void { root.toggle() }
  }

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰔛"
    labelText: vertical ? "" : root.barText
    slotSize: vertical ? Style.bar.iconSlot : Style.bar.iconSlot * 2
    active: root.alert
    tooltipText: strings.t("bar.tooltip")
    onPressed: function(buttonCode) { root.toggle() }
  }

  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: panel.loadedContent
    contentWidth: panel.fittedContentWidth(Style.space(400))
    contentHeight: panel.fittedContentHeight(panel.loadedContentHeight, Style.space(620))

    content: PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      implicitHeight: column.implicitHeight
      blocked: nameField.activeFocus
      onMoveRequested: function(dx, dy) { root.moveCursor(dx, dy) }
      onActivateRequested: {
        if (root.page === "pin") root.submitPin()
        else if (root.page === "games" && root.gamePlaying && root.game.kind === "math") root.submitGameAnswer()
        else if (root.actionItems.length) root.activate(root.actionItems[root.cursorIndex].id)
      }
      onCloseRequested: {
        if (root.page !== "") root.page = ""
        else root.close()
      }
      onDeleteRequested: {
        if (root.page === "pin" && root.pinBuffer.length) root.pinBuffer = root.pinBuffer.slice(0, -1)
        else if (root.page === "games" && root.gameAnswer.length) root.gameAnswer = root.gameAnswer.slice(0, -1)
      }
      onTextKey: function(text) {
        if (root.page === "pin" && text >= "0" && text <= "9") root.pushDigit(text)
        else if (root.page === "games" && text >= "0" && text <= "9") root.pushGameDigit(text)
      }

      Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: column.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        flickableDirection: Flickable.VerticalFlick
        interactive: contentHeight > height

        Column {
          id: column
          width: flick.width
          spacing: Style.space(12)

          Item {
            width: parent.width
            implicitHeight: Math.max(root.kidWatch ? kidHero.implicitHeight : heroText.implicitHeight, heroTime.implicitHeight)

            Row {
              id: kidHero
              visible: root.kidWatch
              width: parent.width - heroTime.width - Style.space(10)
              spacing: Style.space(10)

              Pal {
                id: watchPal
                width: Math.max(Style.space(56), Style.font.display + Style.font.body)
                height: width
                shape: root.activeShape
                motion: root.palMotion && root.kidWatch
                liveSeat: root.kidWatch
                pokeable: root.palMotion && root.kidWatch
                beats: true
                moment: (root.page === "" && root.state.level_offer) ? "teach" : "free"
                gaze: (root.page === "" && root.state.level_offer) ? "child" : "free"
                speaking: root.page === "" && root.state.level_offer === true
                hopToken: root.hopToken
                waveToken: root.waveToken
                shakeToken: root.shakeToken
                settleToken: root.settleToken
                playToken: root.playToken
                leanToken: root.leanToken
              }

              Column {
                width: kidHero.width - watchPal.width - kidHero.spacing
                spacing: Style.space(2)

                Text {
                  textFormat: Text.PlainText
                  text: root.state.active_kid_name || ""
                  color: root.foreground
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.title
                  font.bold: true
                  width: parent.width
                  elide: Text.ElideRight
                }
                Text {
                  visible: root.state.kid_count > 1
                  textFormat: Text.PlainText
                  text: strings.t("hero.turn").arg(root.state.active_kid_name || "")
                  color: Qt.darker(root.foreground, 1.25)
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.body
                  width: parent.width
                  elide: Text.ElideRight
                }
              }
            }

            Column {
              id: heroText
              visible: !root.kidWatch
              width: parent.width - heroTime.width - Style.space(10)
              spacing: Style.space(2)
              Text {
                textFormat: Text.PlainText
                text: root.page === "pin"
                  ? (root.pinMode === "confirm" ? strings.t("pin.confirm") : root.pinMode === "unlock" ? strings.t("pin.unlock") : strings.t("pin.create"))
                  : root.page === "games" ? strings.t("games.title") : strings.t("bar.tooltip")
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.title
                font.bold: true
                width: parent.width
                elide: Text.ElideRight
              }
              Text {
                visible: root.page !== "games"
                textFormat: Text.PlainText
                text: root.heroSub.toUpperCase()
                color: Qt.darker(root.foreground, 1.4)
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                font.bold: true
                font.letterSpacing: 1.1
                width: parent.width
                elide: Text.ElideRight
              }
            }

            Text {
              id: heroTime
              textFormat: Text.PlainText
              text: root.heroTitle
              color: root.alert ? root.urgent : root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.display
              font.bold: true
              anchors.right: parent.right
              anchors.verticalCenter: parent.verticalCenter
            }
          }

          Text {
            visible: root.page === ""
            width: parent.width
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
            color: root.kidWatch && root.alert ? root.urgent : Qt.darker(root.foreground, 1.25)
            font.family: root.fontFamily
            font.pixelSize: root.kidWatch ? Style.font.title : Style.font.body
            text: {
              if (!root.state.pin_set) return strings.t("status.setupPin")
              if (!(root.state.kids && root.state.kids.length)) return strings.t("status.setupKid")
              if (root.state.over_day === true) return strings.t("status.timeUp")
              if (root.state.video && root.state.video.id && root.state.video.status === "blocked") return strings.t("status.blocked")
              if (root.state.video && root.state.video.status === "checking") return strings.t("status.checkingPlay")
              if (root.state.handoff_from_name)
                return strings.t("status.handoff").arg(String(root.state.handoff_from_name)).arg(String(root.state.active_kid_name || ""))
              return root.videoLine()
            }
          }

          Item {
            width: parent.width
            implicitHeight: (root.kidWatch || root.page === "games") ? Style.space(12) : Style.space(8)
            visible: root.page !== "pin" && root.state.armed === true

            Rectangle {
              anchors.fill: parent
              radius: height / 2
              color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.12)
            }
            Rectangle {
              anchors.left: parent.left
              anchors.verticalCenter: parent.verticalCenter
              height: parent.height
              radius: height / 2
              color: (root.kidWatch || root.page === "games") ? gamePal.inkColor : (root.alert ? root.urgent : root.foreground)
              width: Math.max(height, parent.width * root.budgetFraction)
            }
          }

          Row {
            visible: root.kidWatch && root.state.kid_count > 1 && !!root.state.next_kid_name
            width: parent.width
            spacing: Style.space(6)

            Pal {
              id: nextPal
              width: Style.space(22)
              height: width
              shape: root.state.next_kid_shape || "pawn"
              motion: false
            }

            Text {
              anchors.verticalCenter: parent.verticalCenter
              width: parent.width - nextPal.width - parent.spacing
              textFormat: Text.PlainText
              text: strings.t("turn.next").arg(String(root.state.next_kid_name || ""))
              color: Qt.darker(root.foreground, 1.35)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              elide: Text.ElideRight
            }
          }

          Text {
            visible: root.page === "" && root.state.level_offer === true
            width: parent.width
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
            text: strings.t("level.ask")
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Style.font.title
            font.bold: true
          }

          Text {
            visible: root.page === "" && root.earnedLeft > 0
            width: parent.width
            textFormat: Text.PlainText
            color: Qt.darker(root.foreground, 1.35)
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            text: strings.t("games.earned").arg(root.clockText(root.earnedLeft))
          }

          Text {
            visible: root.notice !== ""
            width: parent.width
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
            text: root.notice
            color: root.urgent
            font.family: root.fontFamily
            font.pixelSize: Style.font.body
          }

          Column {
            id: gameColumn
            visible: root.page === "games"
            width: parent.width
            spacing: Style.space(8)
            property int storyPx: Math.max(Style.font.display, Style.font.title + 8)
            property bool readingStory: root.game.kind === "reading" && !!(root.game.prompt && root.game.prompt.length)

            Text {
              visible: root.state.level_offer === true && !root.gamePlaying
              width: parent.width
              wrapMode: Text.WordWrap
              textFormat: Text.PlainText
              text: strings.t("level.ask")
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.title
              font.bold: true
            }

            Pal {
              id: gamePal
              width: gameColumn.readingStory ? Math.max(28, Math.round(gameColumn.storyPx * 0.85)) : Style.space(36)
              height: width
              shape: root.activeShape
              motion: root.palMotion && root.page === "games"
              liveSeat: root.page === "games"
              moment: root.gameMoment
              gaze: root.gameGaze
              speaking: root.gameSpeaking
              hopToken: root.hopToken
              waveToken: root.waveToken
              shakeToken: root.shakeToken
              settleToken: root.settleToken
              answerToken: root.answerToken
              leanToken: root.leanToken
            }

            Text {
              width: parent.width
              wrapMode: Text.WordWrap
              textFormat: Text.PlainText
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: gameColumn.readingStory ? gameColumn.storyPx : Style.font.title
              font.bold: gameColumn.readingStory
              visible: text !== ""
              text: {
                if ((root.gamePlaying || root.game.status === "won") && root.game.prompt)
                  return String(root.game.prompt)
                if (root.game.status === "won") return ""
                return strings.t("games.pick")
              }
            }

            Text {
              visible: !!(root.game.message && root.game.message.length)
              width: parent.width
              wrapMode: Text.WordWrap
              textFormat: Text.PlainText
              color: root.game.status === "won" ? gamePal.inkColor : root.urgent
              font.family: root.fontFamily
              font.pixelSize: Style.font.title
              text: String(root.game.message || "")
            }

            Text {
              visible: root.gamePlaying && !!(root.game.hint && root.game.hint.length)
              width: parent.width
              wrapMode: Text.WordWrap
              textFormat: Text.PlainText
              color: Qt.darker(root.foreground, 1.45)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              text: String(root.game.hint || "")
            }

            Text {
              visible: root.earnedLeft > 0
              width: parent.width
              textFormat: Text.PlainText
              color: Qt.darker(root.foreground, 1.35)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              text: strings.t("games.earned").arg(root.clockText(root.earnedLeft))
            }

            Text {
              visible: root.gamePlaying && root.game.kind === "math"
              textFormat: Text.PlainText
              text: root.gameAnswer.length ? root.gameAnswer : " "
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Math.max(gameColumn.storyPx, Style.space(48))
              font.bold: true
              width: parent.width
              horizontalAlignment: Text.AlignHCenter
            }

            Grid {
              visible: root.gamePlaying && root.game.kind === "math"
              columns: 3
              columnSpacing: Style.space(6)
              rowSpacing: Style.space(6)
              width: parent.width

              Repeater {
                model: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", strings.t("games.submit")]
                delegate: Rectangle {
                  required property string modelData
                  required property int index
                  width: (parent.width - Style.space(12)) / 3
                  height: Style.space(60)
                  radius: Math.min(8, Style.cornerRadius)
                  color: gamePadHover.hovered ? Style.hoverFillFor(root.foreground, Commons.Color.accent) : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.08)

                  HoverHandler { id: gamePadHover; cursorShape: Qt.PointingHandCursor }
                  TapHandler {
                    onTapped: {
                      if (modelData === "⌫") {
                        if (root.gameAnswer.length) root.gameAnswer = root.gameAnswer.slice(0, -1)
                      } else if (index === 11) root.submitGameAnswer()
                      else root.pushGameDigit(modelData)
                    }
                  }

                  Text {
                    anchors.centerIn: parent
                    textFormat: Text.PlainText
                    text: modelData
                    color: root.foreground
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.title
                  }
                }
              }
            }
          }

          Column {
            visible: root.page === "pin"
            width: parent.width
            spacing: Style.space(8)

            Text {
              textFormat: Text.PlainText
              text: root.pinBuffer.length ? "●".repeat(root.pinBuffer.length) : " "
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.title
              width: parent.width
              horizontalAlignment: Text.AlignHCenter
            }

            Grid {
              columns: 3
              columnSpacing: Style.space(6)
              rowSpacing: Style.space(6)
              width: parent.width

              Repeater {
                model: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", strings.t("pin.ok")]
                delegate: Rectangle {
                  required property string modelData
                  required property int index
                  width: (parent.width - Style.space(12)) / 3
                  height: Style.space(40)
                  radius: Math.min(4, Style.cornerRadius)
                  color: padHover.hovered ? Style.hoverFillFor(root.foreground, Commons.Color.accent) : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.08)

                  HoverHandler { id: padHover; cursorShape: Qt.PointingHandCursor }
                  TapHandler {
                    onTapped: {
                      if (modelData === "⌫") {
                        if (root.pinBuffer.length) root.pinBuffer = root.pinBuffer.slice(0, -1)
                      } else if (index === 11) root.submitPin()
                      else root.pushDigit(modelData)
                    }
                  }

                  Text {
                    anchors.centerIn: parent
                    textFormat: Text.PlainText
                    text: modelData
                    color: root.foreground
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.body
                  }
                }
              }
            }
          }

          Column {
            visible: root.page === "parent"
            width: parent.width
            spacing: Style.space(8)

            Text {
              width: parent.width
              wrapMode: Text.WordWrap
              textFormat: Text.PlainText
              text: root.state.model_ready === false ? strings.t("parent.modelMissing") : strings.t("status.local")
              color: Qt.darker(root.foreground, 1.35)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }

            Text {
              visible: Number(root.state.judge_age) > 0
              width: parent.width
              textFormat: Text.PlainText
              color: Qt.darker(root.foreground, 1.45)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              text: strings.t("video.age").arg(Commons.I18n.formatNumber(root.state.judge_age || 0))
            }

            Row {
              width: parent.width
              spacing: Style.space(8)

              TextField {
                id: nameField
                width: parent.width - ageBox.width - parent.spacing
                placeholderText: strings.t("parent.name")
                foreground: root.foreground
                font.family: root.fontFamily
                onTextChanged: root.kidName = text
                onAccepted: root.addKid()
              }

              Text {
                id: ageBox
                textFormat: Text.PlainText
                text: strings.t("parent.age").arg(Commons.I18n.formatNumber(root.kidAge))
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.body
                anchors.verticalCenter: parent.verticalCenter

                HoverHandler { cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: root.kidAge = root.kidAge >= 17 ? 1 : root.kidAge + 1 }
              }
            }
          }

          Repeater {
            model: root.page === "pin" ? [] : root.loudItems
            delegate: Rectangle {
              required property var modelData
              required property int index
              width: column.width
              height: Style.space(54)
              radius: Math.min(8, Style.cornerRadius)
              color: tileHover.hovered || root.rowSelected(modelData.id)
                ? Style.hoverFillFor(root.foreground, Commons.Color.accent)
                : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.1)

              HoverHandler { id: tileHover; cursorShape: Qt.PointingHandCursor }
              TapHandler { onTapped: root.activate(modelData.id) }

              Column {
                anchors.centerIn: parent
                width: parent.width - Style.space(16)
                spacing: 0

                Text {
                  width: parent.width
                  horizontalAlignment: Text.AlignHCenter
                  textFormat: Text.PlainText
                  text: modelData.label
                  color: root.foreground
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.title
                  font.bold: true
                  elide: Text.ElideRight
                }
                Text {
                  visible: !!(modelData.value && String(modelData.value).length)
                  width: parent.width
                  horizontalAlignment: Text.AlignHCenter
                  textFormat: Text.PlainText
                  text: String(modelData.value || "")
                  color: Qt.darker(root.foreground, 1.25)
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                  elide: Text.ElideRight
                }
              }
            }
          }

          Repeater {
            model: root.page === "pin" ? [] : root.quietItems
            delegate: ActionRow {
              required property var modelData
              required property int index
              width: column.width
              label: modelData.label
              value: modelData.value || ""
              adjustable: modelData.adjustable === true
              markShape: modelData.markShape || ""
              selected: root.rowSelected(modelData.id)
              foreground: root.foreground
              fontFamily: root.fontFamily
              onTriggered: root.activate(modelData.id)
              onValueTapped: root.activate(modelData.id)
              onMinus: root.nudge(modelData.id, -1)
              onPlus: root.nudge(modelData.id, 1)
            }
          }

          Column {
            visible: root.page === "parent" && !!(root.state.recent && root.state.recent.length)
            width: parent.width
            spacing: Style.space(4)

            Text {
              textFormat: Text.PlainText
              text: strings.t("recent.title").toUpperCase()
              color: Qt.darker(root.foreground, 1.45)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              font.bold: true
              font.letterSpacing: 1.1
            }

            Repeater {
              model: root.state.recent || []
              delegate: Text {
                required property var modelData
                width: column.width
                elide: Text.ElideRight
                textFormat: Text.PlainText
                color: modelData.status === "blocked" ? root.urgent : Qt.darker(root.foreground, 1.25)
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                text: (modelData.status === "blocked" ? "Paused: " : "Ok: ") + String(modelData.title || modelData.reason || "")
              }
            }
          }
        }
      }
    }
  }
}
