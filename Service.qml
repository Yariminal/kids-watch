import QtQuick
import Quickshell
import Quickshell.Io

// Starts the screen-time daemon, the question box, and the box that waits
// between turns. The bar panel can be closed; all of these keep going.
Item {
  id: root

  property string home: Quickshell.env("HOME")
  property var state: ({})
  readonly property string cli: home + "/.config/omarchy/plugins/kids.watch/daemon/kids-watch.py"

  function applyState(raw) {
    try {
      var parsed = JSON.parse(String(raw || ""))
      state = parsed && typeof parsed === "object" ? parsed : ({})
    } catch (e) {
      state = ({})
    }
  }

  FileView {
    id: stateFile
    path: root.home + "/.local/state/kids-watch/state.json"
    watchChanges: true
    printErrors: false
    blockLoading: true
    onLoaded: root.applyState(text())
    onFileChanged: reload()
  }

  // The daemon replaces this file every second. A watch on that replace
  // often does not fire, so the question box would stay on the first read.
  Timer {
    interval: 1000
    running: true
    repeat: true
    onTriggered: stateFile.reload()
  }

  ChallengeOverlay {
    state: root.state
  }

  TurnGate {
    state: root.state
  }

  Notice {
    state: root.state
  }

  Component.onCompleted: boot.running = true

  Process {
    id: boot
    command: ["systemctl", "--user", "start", "kids-watch.service"]
    onExited: function(code) {
      if (code !== 0 && !fallback.running) fallback.running = true
    }
  }

  Process {
    id: fallback
    command: ["python3", root.cli, "run"]
  }

  Timer {
    interval: 60000
    running: true
    repeat: true
    onTriggered: if (!boot.running && !fallback.running) boot.running = true
  }
}
