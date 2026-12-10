import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// A small notice with the kid's pal. It is not on the bar, and it does not
// cover the video: clicks pass through, and the card sits in the corner.
Item {
  id: root

  property var state: ({})
  property string home: Quickshell.env("HOME")
  property bool open: false
  property string kind: ""
  property string headline: ""
  property string detail: ""
  property string seenToken: ""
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

  function fresh(token) {
    var n = Number(token)
    if (!isFinite(n) || n <= 0) return false
    var age = Date.now() - n
    return age >= -2000 && age < 8000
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
    if (!token || token === seenToken || !fresh(parsed.token)) return
    var next = String(parsed.kind || "")
    if (headlineFor(next) === "") return
    seenToken = token
    kind = next
    headline = headlineFor(next)
    detail = plain(parsed.body || "")
    open = true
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
    interval: 3200
    onTriggered: root.open = false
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

  OverlayWindow {
    id: panel
    shown: root.open
    shownKeyboardFocus: WlrKeyboardFocus.None
    WlrLayershell.namespace: "kids-watch-notice"
    // Clicks go to the window underneath. This card never covers a video.
    mask: Region {}

    BorderSurface {
      id: card
      width: Math.min(parent.width - Style.space(24), Style.space(420))
      anchors.right: parent.right
      anchors.top: parent.top
      anchors.rightMargin: Style.space(16)
      anchors.topMargin: Style.space(56)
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
