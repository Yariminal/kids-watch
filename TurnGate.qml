import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons as Commons
import qs.Ui

// Full-screen box when a turn ends. The password is the parent PIN.
// Five separate Escape presses close it. A held key repeats and must not
// count, and nothing on screen mentions that shortcut.
Item {
  id: root

  property var state: ({})
  property int escapeCount: 0
  property bool wrong: false
  property bool released: false
  property bool submitting: false
  property bool dismissing: false
  property int waveToken: 0

  property string home: Quickshell.env("HOME")
  readonly property string cli: home + "/.config/omarchy/plugins/kids.watch/daemon/kids-watch.py"

  readonly property bool handoffPending: !!(state && state.handoff_pending)
  readonly property bool gateOn: !state || state.turn_lock !== false
  readonly property bool overDay: !!(state && state.over_day)
  readonly property bool sessionLocked: !!(state && state.session_locked)
  readonly property bool armed: !state || state.armed !== false
  readonly property bool waiting: handoffPending && !released && gateOn && !overDay && !sessionLocked && armed
  readonly property string finishedName: plain(state && state.handoff_from_name)
  readonly property string nextName: plain(state && state.active_kid_name)

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function plain(text) {
    return String(text || "").replace(/[<>&%]/g, "").slice(0, 24)
  }

  function noteKey(event) {
    if (!waiting) return
    if (event.key === Qt.Key_Escape) {
      if (!event.isAutoRepeat) {
        escapeCount += 1
        if (escapeCount >= 5) dismiss()
      }
      event.accepted = true
      return
    }
    if (!event.isAutoRepeat)
      escapeCount = 0
  }

  function submit() {
    if (!waiting || submitting) return
    escapeCount = 0
    var typed = String(passwordField.text || "").trim()
    passwordField.text = ""
    if (!typed.length) return
    submitting = true
    wrong = false
    var env = ({})
    env["KIDS_WATCH_PIN"] = typed
    gate.environment = env
    gate.command = ["python3", root.cli, "handoff-password"]
    gate.running = true
  }

  function dismiss() {
    if (!waiting || dismissing) return
    dismissing = true
    escapeCount = 0
    dismissProc.command = ["python3", root.cli, "handoff-dismiss"]
    dismissProc.running = true
  }

  onHandoffPendingChanged: if (!handoffPending) released = false

  onWaitingChanged: {
    if (waiting) {
      escapeCount = 0
      wrong = false
      passwordField.text = ""
      Qt.callLater(function() {
        if (!root.waiting) return
        passwordField.forceActiveFocus()
        root.waveToken = root.waveToken + 1
      })
    } else {
      passwordField.text = ""
      gate.environment = ({})
      escapeCount = 0
      wrong = false
    }
  }

  Process {
    id: gate
    stdout: StdioCollector { waitForEnd: true }
    stderr: StdioCollector { waitForEnd: true }
    onExited: function(code) {
      gate.environment = ({})
      root.submitting = false
      if (code === 0) {
        root.released = true
        root.wrong = false
        passwordField.text = ""
        return
      }
      if (root.waiting) {
        root.wrong = true
        passwordField.text = ""
        passwordField.forceActiveFocus()
      }
    }
  }

  Process {
    id: dismissProc
    stdout: StdioCollector { waitForEnd: true }
    stderr: StdioCollector { waitForEnd: true }
    onExited: function(code) {
      root.dismissing = false
      if (code === 0) {
        root.released = true
        passwordField.text = ""
      } else if (root.waiting) {
        passwordField.forceActiveFocus()
      }
    }
  }

  OverlayWindow {
    id: panel
    shown: root.waiting
    shownKeyboardFocus: WlrKeyboardFocus.Exclusive
    WlrLayershell.namespace: "kids-watch-turn"

    Rectangle {
      anchors.fill: parent
      color: Commons.Color.background
    }

    MouseArea {
      anchors.fill: parent
      onClicked: passwordField.forceActiveFocus()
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
      opacity: root.waiting ? 1 : 0
      scale: root.waiting ? 1 : 0.97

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

      MouseArea {
        anchors.fill: parent
        onClicked: passwordField.forceActiveFocus()
      }

      Item {
        id: catcher
        anchors.fill: parent
        focus: true
        Keys.onPressed: function(event) { root.noteKey(event) }
      }

      Column {
        id: body
        width: card.width - card.contentLeftInset - card.contentRightInset
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: card.contentTopInset
        spacing: Commons.Style.space(16)

        Pal {
          anchors.horizontalCenter: parent.horizontalCenter
          width: Commons.Style.space(56)
          height: width
          shape: String((root.state && root.state.active_kid_shape) || "pawn")
          motion: !(root.state && root.state.pal_motion === false) && root.waiting
          moment: "react"
          speaking: root.waiting
          waveToken: root.waveToken
        }

        Text {
          width: parent.width
          textFormat: Text.PlainText
          wrapMode: Text.WordWrap
          horizontalAlignment: Text.AlignHCenter
          text: root.finishedName !== ""
            ? strings.t("turn.over").arg(root.finishedName)
            : strings.t("turn.overPlain")
          color: Commons.Color.menu.text
          font.family: Commons.Style.font.family
          font.bold: true
          font.pixelSize: Commons.Style.font.title
        }

        Text {
          width: parent.width
          textFormat: Text.PlainText
          wrapMode: Text.WordWrap
          horizontalAlignment: Text.AlignHCenter
          text: root.nextName !== ""
            ? strings.t("turn.password").arg(root.nextName)
            : strings.t("turn.passwordPlain")
          color: Commons.Color.menu.text
          font.family: Commons.Style.font.family
          font.pixelSize: Commons.Style.font.body
        }

        TextField {
          id: passwordField
          width: parent.width
          password: true
          maximumLength: 64
          selectByMouse: true
          inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
          placeholderText: strings.t("turn.placeholder")
          foreground: Commons.Color.menu.text
          font.pixelSize: Commons.Style.font.body
          onAccepted: root.submit()
          Keys.onPressed: function(event) { root.noteKey(event) }
        }

        Text {
          width: parent.width
          height: Math.max(implicitHeight, font.pixelSize)
          textFormat: Text.PlainText
          wrapMode: Text.WordWrap
          horizontalAlignment: Text.AlignHCenter
          text: root.wrong ? strings.t("turn.wrong") : ""
          color: Commons.Color.urgent
          font.family: Commons.Style.font.family
          font.pixelSize: Commons.Style.font.body
        }

        Button {
          anchors.horizontalCenter: parent.horizontalCenter
          text: strings.t("turn.ok")
          bordered: true
          focusable: false
          foreground: Commons.Color.menu.text
          fontFamily: Commons.Style.font.family
          fontSize: Commons.Style.font.body
          onClicked: root.submit()
        }
      }
    }
  }
}
