import QtQuick
import Quickshell.Io

// The record Lemoria's collector writes, read exactly the way Omarchy's own
// Agent.qml reads one: a watcher on a JSON file in the usage directory. The
// panel never learns how the numbers were made, and a file that is missing or
// half-written simply reads as "nothing to show" rather than as an error.
Item {
  id: root
  visible: false

  property string path: ""
  property var record: null

  FileView {
    path: root.path
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: root.parse(text())
    onLoadFailed: root.record = null
  }

  // The collector replaces the file (temp + rename), so the inode a watcher
  // followed is gone: a panel left open froze on the first read while the bar
  // total kept its old number. A cheap poll keeps it current without trusting
  // the watcher to survive the rename.
  Timer {
    interval: 20000
    repeat: true
    running: true
    onTriggered: root.reload()
  }

  function parse(content) {
    try {
      var parsed = JSON.parse(String(content || ""))
      root.record = parsed && typeof parsed === "object" ? parsed : null
    } catch (e) {
      // A torn read is normal: the collector writes atomically, but a panel
      // that hard-fails on one bad frame would blink itself off the bar.
      console.warn("lemoria.usage", "Ignoring bad usage record", root.path, e)
      root.record = null
    }
  }

  readonly property bool hasUsage: !!record && !!record.ready
  readonly property var agents: (record && Array.isArray(record.agents)) ? record.agents : []
  readonly property var budget: (record && record.budget) ? record.budget : null
  readonly property bool budgeted: !!(budget && budget.funded)
  readonly property bool alarming: budgeted && (budget.status === "warn" || budget.status === "over")

  // The panel shows one agent: the one OpenCode starts with. History from the
  // 0.1.0 crew stays counted in every total, but it is not a running agent and
  // does not belong in a card that answers "what am I using right now".
  readonly property var primary: {
    var i
    for (i = 0; i < agents.length; i++) {
      if (agents[i] && agents[i].primary) return agents[i]
    }
    var wanted = record && record.primaryAgent ? String(record.primaryAgent) : ""
    for (i = 0; i < agents.length; i++) {
      if (agents[i] && String(agents[i].agent) === wanted) return agents[i]
    }
    return null
  }

  readonly property var memory: (record && record.mcp) ? record.mcp : ({
    configured: false, url: null, key: false, online: null, tools: null, checkedAt: null, error: ""
  })
}
