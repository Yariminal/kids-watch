import QtQuick
import Quickshell
import Quickshell.Io

// Starts the screen-time daemon. The bar panel can be closed; the daemon
// keeps the clock and the video check going.
Item {
  id: root

  property string home: Quickshell.env("HOME")
  readonly property string cli: home + "/.config/omarchy/plugins/kids.watch/daemon/kids-watch.py"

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
