import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// A small notice with the kid's pal. It is not on the bar. Clicks pass
// through. The card sits at the bottom-left, on the Top layer, so it does
// not cover the notification deck or stay above the open panel.
Item {
  id: root

  property var state: ({})
  property string home: Quickshell.env("HOME")
  readonly property string cli: home + "/.config/omarchy/plugins/kids.watch/daemon/kids-watch.py"
  // A moment stays up for a few seconds, then the card is gone.
  readonly property int holdMs: 4000
  property bool open: false
  property string kind: ""
  property string headline: ""
  property string detail: ""
  property string seenToken: ""
  property string retiredToken: ""
  property int hopToken: 0
  property int waveToken: 0
  property int shakeToken: 0

  readonly property string shape: String((state && state.active_kid_shape) || "pawn")
  readonly property bool palMotion: !(state && state.pal_motion === false)
  // A full-screen video fills this corner. The line stays; the pal stays out.
  readonly property bool overVideo: !!(state && state.video_fullscreen)

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function plain(text) {
    return String(text || "").replace(/[<>&]/g, "").slice(0, 180)
  }

  function headlineFor(kind) {
    if (kind === "turn") return strings.t("notice.turn")
    if (kind === "checking") return strings.t("notice.checking")
    if (kind === "approved") return strings.t("notice.approved")
    if (kind === "declined") return strings.t("notice.declined")
    if (kind === "time-low") return strings.t("notice.timeLow")
    if (kind === "time-up") return strings.t("notice.timeUp")
    if (kind === "game-won") return strings.t("notice.won")
    return ""
  }

  function ageOf(token) {
    var n = Number(token)
    if (!isFinite(n) || n <= 0) return 999999999
    return Date.now() - n
  }

  function retireToken(token) {
    var value = String(token || "")
    if (!/^[0-9]{1,16}$/.test(value) || value === retiredToken || retire.running) return
    retiredToken = value
    retire.command = ["python3", root.cli, "retire-notice", value]
    retire.running = true
  }

  function noteMoment(raw) {
    var parsed
    try {
      parsed = JSON.parse(String(raw || ""))
    } catch (e) {
      return
    }
    if (!parsed || typeof parsed !== "object") return
    var token = String(parsed.token || "")
    // An empty file means the toast is the notice. This card has to go,
    // or it stays peeking under the next one.
    if (!token) {
      if (open) {
        open = false
        hideTimer.stop()
      }
      return
    }
    var age = ageOf(token)
    // A moment that has passed closes, including one left over from before
    // this shell started. The file is cleared so a restart cannot bring it back.
    if (age >= holdMs) {
      if (open && token === seenToken) {
        open = false
        hideTimer.stop()
      }
      retireToken(token)
      return
    }
    // A clock that is ahead of the token is not a notice to show.
    if (age < -2000) return
    var next = String(parsed.kind || "")
    if (headlineFor(next) === "") return
    // The one-second reread of the same moment must not keep the card up.
    if (token === seenToken) return
    // A new moment replaces the card. There is only one.
    seenToken = token
    kind = next
    headline = headlineFor(next)
    detail = plain(parsed.body || "")
    open = true
    hideTimer.interval = Math.max(400, holdMs - Math.max(0, age))
    hideTimer.restart()
    Qt.callLater(play)
  }

  function play() {
    if (!open) return
    if (kind === "turn") waveToken = waveToken + 1
    else if (kind === "declined" || kind === "time-up") shakeToken = shakeToken + 1
    else hopToken = hopToken + 1
  }

  Timer {
    id: hideTimer
    interval: root.holdMs
    onTriggered: {
      root.open = false
      root.retireToken(root.seenToken)
    }
  }

  Process {
    id: retire
    stdout: StdioCollector { waitForEnd: true }
    stderr: StdioCollector { waitForEnd: true }
    onExited: function(code) {
      if (code !== 0) root.retiredToken = ""
    }
  }

  FileView {
    id: momentFile
    path: root.home + "/.local/state/kids-watch/moment.json"
    watchChanges: true
    printErrors: false
    blockLoading: true
    onLoaded: root.noteMoment(text())
    onFileChanged: reload()
  }

  Timer {
    interval: 1000
    running: true
    repeat: true
    onTriggered: momentFile.reload()
  }

  // A card-sized window, not a fullscreen overlay. Top sits under the
  // panel and the notification deck, both of which are Overlay.
  PanelWindow {
    id: noticeWindow
    screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
    visible: root.open
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "kids-watch-notice"
    WlrLayershell.layer: WlrLayer.Top
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    // Clicks go to the window underneath.
    mask: Region {}

    anchors {
      left: true
      bottom: true
    }
    margins {
      left: Style.space(16)
      bottom: Style.space(16)
    }

    implicitWidth: Style.space(320)
    implicitHeight: card.height

    BorderSurface {
      id: card
      width: parent.width
      x: 0
      y: 0
      color: Qt.rgba(Commons.Color.notifications.background.r, Commons.Color.notifications.background.g, Commons.Color.notifications.background.b, 0.96)
      borderSpec: Border.surfaceSpec("notifications", "border", Commons.Color.notifications.border, Math.max(1, Style.space(2)))
      radius: Style.cornerRadius
      padding: Style.space(12)
      height: row.implicitHeight + contentTopInset + contentBottomInset
      opacity: root.open ? 1 : 0
      scale: root.open ? 1 : 0.97

      Behavior on opacity {
        NumberAnimation { duration: Style.duration(180); easing.type: Easing.OutCubic }
      }
      Behavior on scale {
        NumberAnimation { duration: Style.duration(180); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut }
      }

      Row {
        id: row
        width: parent.width
        spacing: root.overVideo ? 0 : Style.space(10)

        Pal {
          id: noticePal
          visible: !root.overVideo
          width: root.overVideo ? 0 : Style.space(56)
          height: width
          shape: root.shape
          motion: root.palMotion && root.open && !root.overVideo
          moment: "react"
          speaking: root.open && !root.overVideo
          hopToken: root.hopToken
          waveToken: root.waveToken
          shakeToken: root.shakeToken
        }

        Column {
          width: row.width - noticePal.width - row.spacing
          spacing: Style.space(2)

          Text {
            width: parent.width
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            text: root.headline
            color: Commons.Color.notifications.text
            font.family: Style.font.family
            font.pixelSize: Style.font.title
            font.bold: true
          }

          Text {
            width: parent.width
            visible: root.detail !== "" && root.detail !== root.headline
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            maximumLineCount: 3
            elide: Text.ElideRight
            text: root.detail
            color: Qt.darker(Commons.Color.notifications.text, 1.15)
            font.family: Style.font.family
            font.pixelSize: Style.font.body
          }
        }
      }
    }
  }
}
