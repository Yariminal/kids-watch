import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons as Commons
import qs.Ui
import "ChallengeBank.js" as Bank

// Full-screen question box while a video is paused for a check.
// Five separate Escape presses close it. A held key repeats and must not
// count, and nothing on screen mentions that shortcut. One press is not enough.
Item {
  id: root

  property string home: Quickshell.env("HOME")
  property var state: ({})
  property int escapeCount: 0
  property bool leaving: false
  // The page that five Esc presses left. A video id is optional.
  property bool heldOff: false
  property string heldId: ""
  property string heldTitle: ""
  property string heldPlayer: ""
  property bool heldBlank: false
  property int index: 0
  property var question: ({})
  property var choiceList: []
  property string feedback: ""
  property bool inputLocked: false
  property string playKey: ""
  property string seenResult: ""
  property string dismissedKey: ""
  property int misses: 0
  property bool offerDismissed: false
  property var reportQueue: []
  property int hopToken: 0
  property int shakeToken: 0
  property int answerToken: 0
  property string palMoment: "teach"
  property string palGaze: "child"
  property bool palSpeaking: false

  readonly property string phase: String((state && state.challenge) || "")
  readonly property string challengeId: String((state && state.challenge_id) || "")
  readonly property int nonce: Number((state && state.challenge_nonce) || 0)
  readonly property bool sessionLocked: !!(state && state.session_locked)
  // The password box takes the keyboard while a turn is waiting.
  readonly property bool turnGate: !!(state && state.handoff_pending)
    && !(state && state.turn_lock === false)
    && !(state && state.over_day)
  readonly property int levelOffset: {
    var n = Number(state && state.active_question_level)
    return isFinite(n) ? Math.round(n) : 0
  }
  readonly property int age: {
    var picked = state && state.active_kid_age
    if (!(picked > 0)) picked = state && state.judge_age
    var n = Number(picked)
    var years = isFinite(n) && n > 0 ? Math.round(n) : 6
    return Bank.clampAge(years + levelOffset)
  }
  readonly property bool asking: !!(state && state.level_offer) && !offerDismissed
  readonly property string palShape: String((state && state.active_kid_shape) || "pawn")
  readonly property string roundKey: phase + ":" + challengeId + ":" + nonce
  readonly property string pageTitle: plain((state && state.live_title) || (state && state.video && state.video.title) || "")
  readonly property string pagePlayer: String((state && (state.live_player || state.player || state.held_player)) || "")
  readonly property bool heldHere: {
    if (!heldOff) return false
    if (heldId && challengeId === heldId) return true
    if (heldTitle && pageTitle === heldTitle) return true
    // The page had no name. The same player, still without a different title, stays closed.
    if (heldBlank && heldPlayer && pagePlayer === heldPlayer && (!challengeId || !pageTitle || pageTitle === heldTitle)) return true
    if (heldBlank && !heldPlayer && !challengeId && !pageTitle) return true
    return false
  }
  readonly property bool active: (phase === "play" || phase === "ok" || phase === "nok")
    && !sessionLocked
    && !turnGate
    && !(state && state.armed === false)
    && !heldHere
    && dismissedKey !== roundKey
  readonly property string reason: plain((state && state.video && state.video.reason) || "")

  // The pal sits on this box, never on the video. A verdict holds it still:
  // an allowed video does not hop, and a refused one does not shake.
  onPhaseChanged: root.seatPal()
  onAskingChanged: root.seatPal()
  onFeedbackChanged: {
    if (root.phase === "play" && root.feedback === "yes") {
      root.hopToken = root.hopToken + 1
      root.answerToken = root.answerToken + 1
    } else if (root.phase === "play" && root.feedback === "again") {
      root.shakeToken = root.shakeToken + 1
    }
    root.seatPal()
  }

  function seatPal() {
    if (phase === "ok" || phase === "nok") {
      palMoment = "verdict"
      palGaze = "still"
      palSpeaking = false
      goTimer.stop()
      return
    }
    if (phase !== "play") return
    palMoment = "teach"
    if (asking) {
      palGaze = "child"
      palSpeaking = true
      goTimer.stop()
      return
    }
    if (feedback === "yes" || feedback === "again" || feedback === "easier") {
      palGaze = "child"
      palSpeaking = false
      goTimer.stop()
      return
    }
    palGaze = "child"
    palSpeaking = true
    goTimer.restart()
  }

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function plain(text) {
    return String(text || "").replace(/[<>&%]/g, "").slice(0, 80)
  }

  function formattedNumber(value) {
    var n = Number(value)
    if (!isFinite(n)) return ""
    return Commons.I18n.formatNumber(n)
  }

  function promptText() {
    if (asking) return strings.t("level.ask")
    if (feedback === "yes") return strings.t("challenge.yes")
    if (feedback === "easier") return strings.t("level.easier")
    if (feedback === "again") return strings.t("challenge.again")
    var kind = question.kind
    if (kind === "count") return strings.t("challenge.count")
    if (kind === "bigger") return strings.t("challenge.bigger")
    if (kind === "shape") return strings.t("challenge.shape")
    if (kind === "color") return strings.t("challenge.color")
    if (kind === "more") return strings.t("challenge.more")
    if (kind === "add") return strings.t("challenge.add").arg(formattedNumber(question.a)).arg(formattedNumber(question.b))
    if (kind === "sub") return strings.t("challenge.sub").arg(formattedNumber(question.a)).arg(formattedNumber(question.b))
    if (kind === "times") return strings.t("challenge.times").arg(formattedNumber(question.a)).arg(formattedNumber(question.b))
    if (kind === "div") return strings.t("challenge.div").arg(formattedNumber(question.a)).arg(formattedNumber(question.b))
    if (kind === "words") return strings.t(question.promptKey || "challenge.while")
    return strings.t("challenge.while")
  }

  function choiceLabel(choice) {
    if (!choice) return ""
    if (choice.key) return strings.t(choice.key)
    var raw = choice.text
    if (raw === undefined || raw === "") return ""
    var text = String(raw).trim()
    var n = Number(text)
    if (text !== "" && isFinite(n) && String(n) === text) return formattedNumber(n)
    return plain(text)
  }

  function mixedIndex(text) {
    var hash = 0
    for (var i = 0; i < text.length; i++)
      hash = (hash * 33 + text.charCodeAt(i)) >>> 0
    return hash % 409
  }

  function loadQuestion() {
    var next = Bank.question(age, index)
    question = next
    choiceList = next.choices || []
    feedback = ""
    inputLocked = false
    misses = 0
  }

  function report(command) {
    reportQueue.push(command)
    pumpReport()
  }

  function pumpReport() {
    if (reportProc.running || reportQueue.length === 0) return
    var command = reportQueue[0]
    reportQueue = reportQueue.slice(1)
    reportProc.command = ["python3", home + "/.config/omarchy/plugins/kids.watch/daemon/kids-watch.py", command]
    reportProc.running = true
  }

  function chooseLevel(yes) {
    offerDismissed = true
    report(yes ? "level-yes" : "level-not-yet")
  }

  function sync() {
    if (phase === "play") {
      var key = challengeId + ":" + nonce
      if (playKey !== key) {
        playKey = key
        index = mixedIndex(key)
        loadQuestion()
      }
    }
    if (phase === "ok" && active && seenResult !== roundKey) {
      seenResult = roundKey
      okTimer.restart()
    }
    if (phase !== "ok") okTimer.stop()
  }

  function answer(choiceIndex) {
    if (!active || phase !== "play" || inputLocked) return
    var choice = choiceList[choiceIndex]
    if (!choice) return
    if (choice.ok) {
      if (misses === 0) report("question-easy")
      feedback = "yes"
      inputLocked = true
      nextTimer.restart()
    } else {
      misses += 1
      if (misses >= 3) {
        report("question-hard")
        feedback = "easier"
        inputLocked = true
        nextTimer.restart()
      } else {
        feedback = "again"
      }
    }
  }

  function dismiss() {
    dismissedKey = roundKey
    okTimer.stop()
  }

  function leave() {
    if (leaving) return
    leaving = true
    escapeCount = 0
    heldId = challengeId
    heldTitle = pageTitle
    heldPlayer = pagePlayer
    heldBlank = !heldId && !heldTitle
    heldOff = true
    // Hide first. The daemon remembers this page, video id or not, so the
    // next tick and a reboot do not put the box back.
    dismiss()
    if (!leaveProc.running) leaveProc.running = true
  }

  onStateChanged: {
    if (!(state && state.level_offer)) offerDismissed = false
    sync()
  }
  onAgeChanged: if (phase === "play" && !inputLocked) loadQuestion()
  Component.onCompleted: sync()
  onActiveChanged: {
    if (active) Qt.callLater(function() { if (root.active) catcher.forceActiveFocus() })
    else escapeCount = 0
  }

  Timer {
    id: nextTimer
    interval: 700
    onTriggered: {
      root.index += 1
      root.loadQuestion()
    }
  }

  Timer {
    id: goTimer
    interval: 700
    onTriggered: {
      if (root.phase !== "play" || root.asking || root.feedback !== "") return
      root.palGaze = "pad"
      root.palSpeaking = false
    }
  }

  Timer {
    id: okTimer
    interval: 2200
    onTriggered: root.dismiss()
  }

  Process {
    id: leaveProc
    command: ["python3", root.home + "/.config/omarchy/plugins/kids.watch/daemon/kids-watch.py", "challenge-dismiss"]
    onExited: root.leaving = false
  }

  Process {
    id: reportProc
    onExited: root.pumpReport()
  }

  OverlayWindow {
    id: panel
    shown: root.active
    shownKeyboardFocus: WlrKeyboardFocus.Exclusive
    WlrLayershell.namespace: "kids-watch-challenge"

    Rectangle {
      anchors.fill: parent
      // Opaque. The theme scrim is half clear, so a playing video showed through.
      color: Commons.Color.background
    }

    MouseArea {
      anchors.fill: parent
      onClicked: if (root.phase === "ok" || root.phase === "nok") root.dismiss()
    }

    BorderSurface {
      id: card
      width: Math.min(parent.width - Commons.Style.space(48), Commons.Style.space(560))
      radius: Commons.Style.cornerRadius
      anchors.centerIn: parent
      color: Commons.Color.menu.background
      borderSpec: Commons.Border.surfaceSpec("menu", "border", Commons.Color.menu.border, Math.max(1, Commons.Style.space(2)))
      padding: Commons.Style.space(28)
      height: body.implicitHeight + contentTopInset + contentBottomInset
      opacity: root.active ? 1 : 0
      scale: root.active ? 1 : 0.97

      Behavior on opacity {
        NumberAnimation { duration: Commons.Style.duration(180); easing.type: Easing.OutCubic }
      }
      Behavior on scale {
        NumberAnimation {
          duration: Commons.Style.duration(180)
          easing.type: Easing.Bezier
          easing.bezierCurve: Commons.Style.easeOut
        }
      }

      MouseArea { anchors.fill: parent }

      Item {
        id: catcher
        anchors.fill: parent
        focus: true
        Keys.onPressed: function(event) {
          if (event.key === Qt.Key_Escape) {
            if (!event.isAutoRepeat) {
              root.escapeCount += 1
              if (root.escapeCount >= 5) root.leave()
            }
            event.accepted = true
            return
          }
          if (!event.isAutoRepeat)
            root.escapeCount = 0
          if (root.phase === "nok" && (event.key === Qt.Key_Return || event.key === Qt.Key_Enter)) {
            root.dismiss()
            event.accepted = true
            return
          }
          if (root.asking || root.phase !== "play" || root.inputLocked) return
          var pick = -1
          if (event.key === Qt.Key_1) pick = 0
          else if (event.key === Qt.Key_2) pick = 1
          else if (event.key === Qt.Key_3) pick = 2
          if (pick >= 0) {
            root.answer(pick)
            event.accepted = true
          }
        }
      }

      Column {
        id: body
        width: card.width - card.contentLeftInset - card.contentRightInset
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: card.contentTopInset
        spacing: Commons.Style.space(16)

        Item {
          visible: root.phase === "play" || root.phase === "ok" || root.phase === "nok"
          width: parent.width
          height: quizPal.height
          Pal {
            id: quizPal
            anchors.horizontalCenter: parent.horizontalCenter
            width: Commons.Style.space(56)
            height: width
            shape: root.palShape
            motion: !(root.state && root.state.pal_motion === false) && (root.phase === "play" || root.phase === "ok" || root.phase === "nok")
            moment: root.palMoment
            gaze: root.palGaze
            speaking: root.palSpeaking && root.phase === "play"
            hopToken: root.hopToken
            shakeToken: root.shakeToken
            answerToken: root.answerToken
          }
        }

        Text {
          visible: root.phase === "play" && !root.asking
          width: parent.width
          textFormat: Text.PlainText
          text: strings.t("challenge.while")
          color: Commons.Color.menu.text
          opacity: 0.7
          font.family: Commons.Style.font.family
          font.pixelSize: Commons.Style.font.title
          horizontalAlignment: Text.AlignHCenter
          wrapMode: Text.WordWrap
        }

        Item {
          visible: root.phase !== "play"
          width: parent.width
          height: resultTitle.implicitHeight + resultBody.implicitHeight + Commons.Style.space(8)
          Text {
            id: resultTitle
            anchors.horizontalCenter: parent.horizontalCenter
            textFormat: Text.PlainText
            text: root.phase === "nok" ? strings.t("challenge.nokTitle") : strings.t("challenge.okTitle")
            color: root.phase === "nok" ? Commons.Color.urgent : Commons.Color.accent
            font.family: Commons.Style.font.family
            font.bold: true
            font.pixelSize: Commons.Style.font.displayLarge * 2
          }
          Text {
            id: resultBody
            anchors.top: resultTitle.bottom
            anchors.topMargin: Commons.Style.space(8)
            width: parent.width
            textFormat: Text.PlainText
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: root.phase === "nok"
              ? (root.reason || strings.t("challenge.nokBody"))
              : strings.t("challenge.okBody")
            color: Commons.Color.menu.text
            font.family: Commons.Style.font.family
            font.pixelSize: Commons.Style.font.heading
          }
        }

        Text {
          visible: root.phase === "play"
          width: parent.width
          textFormat: Text.PlainText
          text: root.promptText()
          color: root.feedback === "again" ? Commons.Color.urgent : Commons.Color.menu.text
          font.family: Commons.Style.font.family
          font.bold: true
          font.pixelSize: Commons.Style.font.displayLarge
          horizontalAlignment: Text.AlignHCenter
          wrapMode: Text.WordWrap
        }

        Item {
          visible: root.phase === "play" && !root.asking && (root.question.kind === "color" || root.question.kind === "shape")
          width: parent.width
          height: Commons.Style.space(72)
          ShapeMark {
            anchors.centerIn: parent
            width: Commons.Style.space(72)
            height: width
            shape: root.question.kind === "color" ? "circle" : (root.question.promptShape || "circle")
            fill: root.question.kind === "color" ? (root.question.promptColor || Commons.Color.accent) : Commons.Color.accent
          }
        }

        Item {
          visible: root.phase === "play" && !root.asking && root.question.kind === "count"
          width: parent.width
          height: countRow.implicitHeight
          Row {
            id: countRow
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: Commons.Style.space(12)
            Repeater {
              model: Math.max(0, Number(root.question.count) || 0)
              delegate: Rectangle {
                required property int index
                width: Commons.Style.space(28)
                height: width
                radius: width / 2
                color: root.question.promptColor || Commons.Color.accent
              }
            }
          }
        }

        Column {
          visible: root.phase === "play" && root.asking
          width: parent.width
          spacing: Commons.Style.space(12)
          Button {
            width: parent.width
            fontSize: Commons.Style.font.heading
            fontFamily: Commons.Style.font.family
            foreground: Commons.Color.menu.text
            bordered: true
            text: strings.t("level.yes")
            onClicked: root.chooseLevel(true)
          }
          Button {
            width: parent.width
            fontSize: Commons.Style.font.heading
            fontFamily: Commons.Style.font.family
            foreground: Commons.Color.menu.text
            bordered: true
            text: strings.t("level.notYet")
            onClicked: root.chooseLevel(false)
          }
        }

        Column {
          visible: root.phase === "play" && !root.asking
          width: parent.width
          spacing: Commons.Style.space(12)
          Repeater {
            model: root.choiceList
            delegate: Button {
              required property var modelData
              required property int index
              width: parent.width
              height: Commons.Style.space(72)
              fontSize: root.choiceLabel(modelData).length > 8 ? Commons.Style.font.heading : Commons.Style.font.displayLarge
              fontFamily: Commons.Style.font.family
              foreground: modelData && modelData.color ? "#102018" : Commons.Color.menu.text
              background: modelData && modelData.color ? modelData.color : "transparent"
              bordered: true
              text: root.choiceLabel(modelData)
              onClicked: root.answer(index)
              Row {
                id: pile
                // `&&` returns its last value. A missing field is undefined, and
                // visible cannot be undefined, so the fallback has to be a real bool.
                visible: modelData && modelData.dots > 0 ? true : false
                anchors.centerIn: parent
                spacing: Commons.Style.space(4)
                property color ink: (modelData && modelData.dotColor) ? modelData.dotColor : Commons.Color.accent
                Repeater {
                  model: pile.visible ? modelData.dots : 0
                  delegate: Rectangle {
                    required property int index
                    width: Commons.Style.space(16)
                    height: width
                    radius: width / 2
                    color: pile.ink
                  }
                }
              }
              ShapeMark {
                visible: modelData && modelData.shape ? true : false
                anchors.centerIn: parent
                width: Commons.Style.space(36)
                height: width
                shape: modelData && modelData.shape ? modelData.shape : "circle"
                fill: Commons.Color.menu.text
              }
            }
          }
        }

        Button {
          visible: root.phase === "nok"
          width: parent.width
          fontSize: Commons.Style.font.heading
          fontFamily: Commons.Style.font.family
          foreground: Commons.Color.menu.text
          bordered: true
          text: strings.t("challenge.close")
          onClicked: root.dismiss()
        }
      }
    }
  }
}
