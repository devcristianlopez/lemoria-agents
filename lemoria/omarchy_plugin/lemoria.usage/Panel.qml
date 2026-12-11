import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

// Lemoria's own usage widget.
//
// The omarchy.agents panel has nowhere to put an all-time token total or the
// model an agent runs on, and that contract is Omarchy's to widen, not ours.
// So this reads the same record and draws the parts the record actually has:
// one agent (the one OpenCode starts with), the totals it produced, and
// whether the optional memory connection is alive.
//
// Everything shown here is already computed by `lemoria omarchy record`. The
// plugin does no arithmetic beyond formatting, which is why it needs no Python.
Panel {
  id: root
  moduleName: "lemoria.usage"
  ipcTarget: "lemoria.usage"
  // Base Panel answers ipcTarget, so `omarchy-shell lemoria.usage toggle` works.
  manageIpc: true

  readonly property color foreground: bar ? bar.foreground : Color.foreground
  readonly property color urgent: bar ? bar.urgent : Color.urgent
  readonly property color dim: Qt.darker(foreground, 1.55)
  readonly property color surface: Color.popups.background
  readonly property color tile: Qt.lighter(surface, 1.09)
  readonly property color track: Style.selectedFillFor(foreground, Color.accent)
  readonly property string fontFamily: bar ? bar.fontFamily : Style.font.family
  // Make the gap part of the clickable/rendered item itself. BarIconButton is
  // intentionally a fixed icon slot, so adding a sibling spacer can still look
  // collapsed in the shell row; WidgetButton sizes from its text plus margins.
  readonly property real textMargin: 11.5

  readonly property string stateHome: Quickshell.env("XDG_STATE_HOME")
    || (Quickshell.env("HOME") + "/.local/state")
  readonly property string recordPath: root.stateHome + "/lemoria/omarchy/usage.json"

  // Same ladder the collector uses: green under 80%, amber approaching, red
  // past. Amber is the one that matters -- it is the warning you can still act
  // on instead of reading about a budget that is already gone.
  readonly property color budgetColor: !usage.budgeted ? dim
    : root.budget.status === "over" ? urgent
    : root.budget.status === "warn" ? Style.selectedFillFor(foreground, Color.urgent)
    : foreground

  // Memory is optional, so "no key" is not an error: it is a different state
  // from "configured but the last check failed".
  readonly property color memoryColor: !usage.memory.key ? dim
    : usage.memory.online === true ? Color.accent
    : usage.memory.online === false ? urgent
    : dim

  // 293M, 1.2B. Precise enough to act on, short enough for a bar.
  function compact(n) {
    if (!n) return "0"
    if (n >= 1e9) return (n / 1e9).toFixed(1).replace(/\.0$/, "") + "B"
    if (n >= 1e6) return (n / 1e6).toFixed(1).replace(/\.0$/, "") + "M"
    if (n >= 1e3) return (n / 1e3).toFixed(1).replace(/\.0$/, "") + "K"
    return String(n)
  }

  // Long counts ("12,640") read better in a stat tile than "12.6K".
  function thousands(n) {
    var value = Math.round(Number(n) || 0)
    return String(value).replace(/\B(?=(\d{3})+(?!\d))/g, ",")
  }

  function pct(part, whole) {
    if (!whole) return 0
    return Math.max(0, Math.min(1, part / whole))
  }

  function shortModel(modelName) {
    return modelName ? String(modelName).split("/").pop() : "—"
  }

  // "hace 3 min" for the last MCP check. A stale check must not look live.
  function ago(iso) {
    if (!iso) return ""
    var then = Date.parse(iso)
    if (isNaN(then)) return ""
    var seconds = Math.max(0, (Date.now() - then) / 1000)
    if (seconds < 90) return "just now"
    var minutes = Math.round(seconds / 60)
    if (minutes < 60) return minutes + " min ago"
    var hours = Math.round(minutes / 60)
    if (hours < 48) return hours + " h ago"
    return Math.round(hours / 24) + " d ago"
  }

  function memoryText() {
    var m = usage.memory
    if (m.online === true) {
      return "Connected · " + (m.tools || 0) + " tools · checked " + root.ago(m.checkedAt)
    }
    if (m.online === false) {
      return "Last check failed" + (m.checkedAt ? " · " + root.ago(m.checkedAt) : "")
    }
    if (!m.key) return "No API key · memory is optional"
    if (m.configured) return "Configured · not checked yet"
    return "Not configured"
  }

  Record {
    id: usage
    path: root.recordPath
  }

  readonly property var record: usage.record || ({})
  readonly property var budget: usage.budget || ({
    funded: null, used: 0, remaining: null, percent: null, status: "unset"
  })
  // Every agent that still exists: the one OpenCode starts with plus the
  // built-ins (build, plan, explore, general). Retired names and OpenCode's
  // internal helpers stay out; their tokens still count in the totals.
  readonly property var agentRows: {
    var hidden = { "title": true, "summary": true, "compaction": true, "(none)": true, "": true }
    var order = []
    var groups = {}
    for (var i = 0; i < usage.agents.length; i++) {
      var entry = usage.agents[i]
      if (!entry || entry.retired) continue
      var name = String(entry.agent || "")
      if (hidden[name]) continue
      if (!groups[name]) { groups[name] = { all: [], recent: [] }; order.push(name) }
      groups[name].all.push(entry)
      if (Number(entry.activeSessions || 0) > 0 || Number(entry.todayTokens || 0) > 0) {
        groups[name].recent.push(entry)
      }
    }
    var out = []
    for (var g = 0; g < order.length; g++) {
      var group = groups[order[g]]
      // Every folder worked on today (or right now) gets its own row; an agent
      // with nothing recent collapses to its heaviest folder so the list does
      // not turn into one row per repository ever opened.
      if (group.recent.length > 0) out = out.concat(group.recent)
      else out.push(group.all[0])
    }
    out.sort(function(left, right) {
      if (!!left.primary !== !!right.primary) return left.primary ? -1 : 1
      var active = Number(right.activeSessions || 0) - Number(left.activeSessions || 0)
      if (active !== 0) return active
      return Number(right.tokens || 0) - Number(left.tokens || 0)
    })
    return out
  }

  // A session touched in the last few minutes and not marked idle is the
  // closest thing to "working right now" the database can tell us. More than
  // one project can be working at the same time, so this is a list.
  readonly property var working: {
    var out = []
    for (var i = 0; i < root.agentRows.length; i++) {
      if (Number(root.agentRows[i].activeSessions || 0) > 0) out.push(root.agentRows[i])
    }
    return out
  }

  readonly property string workingLabel: {
    if (root.working.length === 0) return ""
    if (root.working.length === 1) {
      var one = root.working[0]
      return String(one.agent)
        + (one.project ? " (" + String(one.project) + ")" : "")
        + " · "
        + (one.observedModel ? root.shortModel(one.observedModel) : root.shortModel(one.model))
        + " · working now"
    }
    var names = []
    for (var i = 0; i < root.working.length && i < 3; i++) {
      var item = root.working[i]
      names.push(String(item.agent) + (item.project ? " (" + String(item.project) + ")" : ""))
    }
    var extra = root.working.length > 3 ? " +" + (root.working.length - 3) : ""
    return names.join(" + ") + extra + " · working now"
  }

  // Style.duration is 0 when the user turned animations off; a 0ms infinite
  // animation would spin, so the pulse is disabled with it.
  readonly property int pulseMs: Style.duration(1100)
  readonly property var recentDays: Array.isArray(root.record.recentDays) ? root.record.recentDays : []
  readonly property int recentMax: {
    var max = 1
    for (var i = 0; i < root.recentDays.length; i++)
      max = Math.max(max, Number(root.recentDays[i].messageCount || 0))
    return max
  }
  readonly property string dateRange: root.record.activeDates && root.record.activeDates.length > 1
    ? root.record.activeDates[0] + " → " + root.record.activeDates[root.record.activeDates.length - 1]
    : ""

  // Bar.qml sizes a plugin slot from the root item's implicit size. Without
  // this contract the widget is registered and present in shell.json, but its
  // slot collapses to 0x0 and the user sees no Lemoria panel.
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  WidgetButton {
    id: button
    anchors.left: parent.left
    anchors.verticalCenter: parent.verticalCenter
    width: root.width > 0 ? root.width : implicitWidth
    height: root.height > 0 ? root.height : implicitHeight
    bar: root.bar
    fontSize: Style.bar.iconFont
    horizontalMargin: root.textMargin
    // The all-time total, always on the bar. It is the number the user asked
    // to see without clicking anything, so it never hides.
    text: usage.hasUsage ? root.compact(root.record.totalTokens) : "0"
    tooltipText: "Lemoria · " + root.compact(root.record.totalTokens) + " tokens"
    active: usage.alarming
    useActiveColor: true
    onPressed: function(buttonCode) {
      if (buttonCode === Qt.MiddleButton) root.toggle()
      else if (buttonCode === Qt.RightButton) {
        if (root.bar) root.bar.run("lemoria usage")
      } else root.toggle()
    }
  }

  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: keyCatcher
    contentWidth: panel.fittedContentWidth(Style.space(400))
    contentHeight: panel.fittedContentHeight(column.implicitHeight, Style.space(640))

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      onCloseRequested: root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }
      onActivateRequested: if (root.bar) root.bar.run("lemoria usage")
    }

    // A stat tile: one label, one number, one optional note.
    component StatTile: Rectangle {
      id: tile
      property string label: ""
      property string value: ""
      property string note: ""
      implicitHeight: tileColumn.implicitHeight + Style.space(20)
      radius: Style.space(10)
      color: root.tile

      Column {
        id: tileColumn
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: Style.space(11)
        anchors.rightMargin: Style.space(11)
        spacing: Style.space(2)

        Text {
          textFormat: Text.PlainText
          text: tile.label
          color: root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
        }
        Text {
          textFormat: Text.PlainText
          text: tile.value
          color: root.foreground
          font.family: root.fontFamily
          font.pixelSize: Style.font.subtitle
          font.bold: true
          elide: Text.ElideRight
          width: parent.width
        }
        Text {
          textFormat: Text.PlainText
          visible: tile.note !== ""
          text: tile.note
          color: root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
          elide: Text.ElideRight
          width: parent.width
        }
      }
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
      ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

      Column {
        id: column
        width: flick.width
        spacing: Style.space(14)

        // --------------------------------------------------------- empty state
        Column {
          width: parent.width
          spacing: Style.space(6)
          visible: !usage.hasUsage

          PanelSectionHeader {
            width: parent.width
            text: "lemoria"
          }

          Text {
            width: parent.width
            textFormat: Text.PlainText
            text: root.record.authHelpText || "Waiting for opencode usage data."
            color: root.dim
            font.family: root.fontFamily
            font.pixelSize: Style.font.body
            wrapMode: Text.WordWrap
          }
        }

        // ------------------------------------------------ brand + memory chip
        Item {
          width: parent.width
          height: Math.max(brand.implicitHeight, chip.implicitHeight)
          visible: usage.hasUsage

          Text {
            id: brand
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            textFormat: Text.PlainText
            text: "lemoria"
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Style.font.title
            font.bold: true
          }

          Rectangle {
            id: chip
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            implicitWidth: chipRow.implicitWidth + Style.space(20)
            implicitHeight: chipRow.implicitHeight + Style.space(8)
            radius: height / 2
            color: root.tile

            Row {
              id: chipRow
              anchors.centerIn: parent
              spacing: Style.space(6)

              Rectangle {
                width: Style.space(6)
                height: width
                radius: width / 2
                color: root.memoryColor
                anchors.verticalCenter: parent.verticalCenter
              }
              Text {
                textFormat: Text.PlainText
                text: "MCP"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }
            }
          }
        }

        // --------------------------------------------------- working right now
        Rectangle {
          width: parent.width
          visible: root.working.length > 0
          implicitHeight: workingRow.implicitHeight + Style.space(16)
          radius: Style.space(9)
          color: Qt.lighter(root.surface, 1.14)

          Row {
            id: workingRow
            anchors.centerIn: parent
            spacing: Style.space(8)

            Item {
              width: Style.space(12)
              height: Style.space(12)
              anchors.verticalCenter: parent.verticalCenter

              Rectangle {
                width: Style.space(6)
                height: width
                radius: width / 2
                anchors.centerIn: parent
                color: root.foreground
                SequentialAnimation on opacity {
                  running: root.working.length > 0 && root.pulseMs > 0
                  loops: Animation.Infinite
                  NumberAnimation { from: 1; to: 0.3; duration: root.pulseMs / 2 }
                  NumberAnimation { from: 0.3; to: 1; duration: root.pulseMs / 2 }
                }
              }
              Rectangle {
                width: Style.space(6)
                height: width
                radius: width / 2
                anchors.centerIn: parent
                color: "transparent"
                border.width: 1
                border.color: root.foreground
                opacity: 0
                visible: root.working.length > 0 && root.pulseMs > 0
                SequentialAnimation on scale {
                  running: root.working.length > 0 && root.pulseMs > 0
                  loops: Animation.Infinite
                  NumberAnimation { from: 1; to: 2.4; duration: root.pulseMs; easing.type: Easing.OutCubic }
                }
                SequentialAnimation on opacity {
                  running: root.working.length > 0 && root.pulseMs > 0
                  loops: Animation.Infinite
                  NumberAnimation { from: 0.7; to: 0; duration: root.pulseMs; easing.type: Easing.OutCubic }
                }
              }
            }

            Text {
              textFormat: Text.PlainText
              anchors.verticalCenter: parent.verticalCenter
              text: root.workingLabel
              // A width bound to the Row would loop; the column's width is
              // known, and long labels wrap instead of pushing the card.
              width: column.width - Style.space(48)
              wrapMode: Text.WordWrap
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.bodySmall
            }
          }
        }

        // ---------------------------------------------------- all-time total
        PanelHero {
          width: parent.width
          visible: usage.hasUsage
          title: root.compact(root.record.totalTokens) + " tokens"
          meta: (root.dateRange !== "" ? root.dateRange + " · " : "")
            + root.record.activeDays + " active days"
        }

        // ------------------------------------------------------------ tiles
        Row {
          width: parent.width
          spacing: Style.space(8)
          visible: usage.hasUsage

          StatTile {
            width: (parent.width - Style.space(16)) / 3
            label: "Today"
            value: root.compact(root.record.todayTotalTokens)
            note: root.thousands(root.record.todayPrompts) + " prompts"
          }
          StatTile {
            width: (parent.width - Style.space(16)) / 3
            label: "This month"
            value: root.compact(root.record.monthTokens)
            note: root.budgeted
              ? Math.round(root.pct(root.budget.used, root.budget.funded) * 100) + "% of budget"
              : "since the 1st"
          }
          StatTile {
            width: (parent.width - Style.space(16)) / 3
            label: "Cost"
            value: "$" + Number(root.record.totalCost || 0).toFixed(2)
            note: "all time"
          }
        }

        PanelSeparator {
          width: parent.width
          visible: usage.hasUsage
        }

        // ------------------------------------------------------------ agents
        Column {
          width: parent.width
          spacing: Style.space(4)
          visible: usage.hasUsage && root.agentRows.length > 0

          PanelSectionHeader {
            width: parent.width
            text: "Agents"
          }

          Repeater {
            model: root.agentRows

            delegate: Rectangle {
              id: agentRow
              required property var modelData
              width: column.width
              implicitHeight: agentRowBody.implicitHeight + Style.space(12)
              radius: Style.space(9)
              color: agentRow.active ? Qt.lighter(root.surface, 1.16) : "transparent"

              readonly property var entry: modelData
              readonly property bool active: Number(entry.activeSessions || 0) > 0
              readonly property bool primary: !!entry.primary
              readonly property string modelName: entry.observedModel
                ? root.shortModel(entry.observedModel)
                : (entry.model ? root.shortModel(entry.model) : "session model")
              readonly property string projectName: entry.project ? String(entry.project) : ""

              Item {
                id: agentRowBody
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.leftMargin: Style.space(8)
                anchors.rightMargin: Style.space(8)
                implicitHeight: Math.max(Style.space(14), nameText.implicitHeight, tokensText.implicitHeight)

                Item {
                  id: dotItem
                  width: Style.space(14)
                  height: Style.space(14)
                  anchors.left: parent.left
                  anchors.verticalCenter: parent.verticalCenter

                  // Halo: the part that says "working" without a word.
                  Rectangle {
                    width: Style.space(6)
                    height: width
                    radius: width / 2
                    anchors.centerIn: parent
                    color: "transparent"
                    border.width: 1
                    border.color: root.foreground
                    opacity: 0
                    visible: agentRow.active && root.pulseMs > 0
                    SequentialAnimation on scale {
                      running: agentRow.active && root.pulseMs > 0
                      loops: Animation.Infinite
                      NumberAnimation { from: 1; to: 2.4; duration: root.pulseMs; easing.type: Easing.OutCubic }
                    }
                    SequentialAnimation on opacity {
                      running: agentRow.active && root.pulseMs > 0
                      loops: Animation.Infinite
                      NumberAnimation { from: 0.7; to: 0; duration: root.pulseMs; easing.type: Easing.OutCubic }
                    }
                  }

                  Rectangle {
                    width: Style.space(6)
                    height: width
                    radius: width / 2
                    anchors.centerIn: parent
                    color: agentRow.active ? root.foreground : Qt.darker(root.dim, 1.4)
                    SequentialAnimation on opacity {
                      running: agentRow.active && root.pulseMs > 0
                      loops: Animation.Infinite
                      NumberAnimation { from: 1; to: 0.35; duration: root.pulseMs / 2 }
                      NumberAnimation { from: 0.35; to: 1; duration: root.pulseMs / 2 }
                    }
                  }
                }

                Column {
                  id: nameColumn
                  anchors.left: dotItem.right
                  anchors.leftMargin: Style.space(8)
                  anchors.verticalCenter: parent.verticalCenter
                  width: parent.width - dotItem.width - Style.space(8)
                    - tokensText.implicitWidth - Style.space(10)
                  spacing: 1

                  Text {
                    id: nameText
                    width: parent.width
                    textFormat: Text.PlainText
                    text: String(agentRow.entry.agent)
                    color: agentRow.active || agentRow.primary ? root.foreground : root.dim
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.bodySmall
                    font.bold: agentRow.active || agentRow.primary
                    elide: Text.ElideRight
                  }

                  // Folder first: with two projects open, "where" is the
                  // question the model name cannot answer.
                  Text {
                    id: modelText
                    width: parent.width
                    textFormat: Text.PlainText
                    text: (agentRow.projectName !== "" ? agentRow.projectName + " · " : "")
                      + agentRow.modelName
                    color: root.dim
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.caption
                    elide: Text.ElideRight
                  }
                }

                Text {
                  id: tokensText
                  anchors.right: parent.right
                  anchors.verticalCenter: parent.verticalCenter
                  textFormat: Text.PlainText
                  text: root.compact(agentRow.entry.tokens)
                  color: agentRow.active || agentRow.primary ? root.foreground : root.dim
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.bodySmall
                  font.bold: agentRow.primary
                }
              }
            }
          }
        }

        // ----------------------------------------------------------- memory
        Column {
          width: parent.width
          spacing: Style.space(6)
          visible: usage.hasUsage

          PanelSectionHeader {
            width: parent.width
            text: "Memory"
          }

          Row {
            width: parent.width
            spacing: Style.space(8)

            Rectangle {
              width: Style.space(6)
              height: width
              radius: width / 2
              color: root.memoryColor
              anchors.verticalCenter: parent.verticalCenter
            }
            Text {
              textFormat: Text.PlainText
              width: parent.width - Style.space(14)
              text: root.memoryText()
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.bodySmall
              wrapMode: Text.WordWrap
            }
          }

          Text {
            textFormat: Text.PlainText
            width: parent.width
            visible: usage.memory.online !== true
            text: usage.memory.key
              ? "Run lemoria doctor --online to check it now."
              : "Add an API key with ./install.sh to give the agent memory."
            color: root.dim
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            wrapMode: Text.WordWrap
          }
        }

        // --------------------------------------------------------- seven days
        Column {
          width: parent.width
          spacing: Style.space(6)
          visible: usage.hasUsage && root.recentDays.length > 0

          PanelSectionHeader {
            width: parent.width
            text: "Last 7 days"
          }

          Repeater {
            model: root.recentDays

            delegate: Row {
              required property var modelData
              width: column.width
              spacing: Style.space(8)

              Text {
                width: Style.space(76)
                textFormat: Text.PlainText
                text: String(modelData.date || "").slice(5)
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }

              // A track behind the bar keeps the empty days readable instead of
              // leaving a blank row that looks broken.
              Rectangle {
                width: column.width - Style.space(150)
                height: Style.space(7)
                radius: height / 2
                color: Qt.lighter(root.surface, 1.14)
                anchors.verticalCenter: parent.verticalCenter

                Rectangle {
                  width: parent.width * root.pct(Number(modelData.messageCount || 0), root.recentMax)
                  height: parent.height
                  radius: height / 2
                  color: root.foreground
                }
              }

              Text {
                textFormat: Text.PlainText
                text: root.compact(Number(modelData.messageCount || 0))
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                anchors.verticalCenter: parent.verticalCenter
              }
            }
          }
        }

        // ------------------------------------------------------- budget meter
        Column {
          width: parent.width
          spacing: Style.space(6)
          visible: usage.budgeted

          PanelSectionHeader {
            width: parent.width
            text: "Monthly budget"
          }

          Text {
            textFormat: Text.PlainText
            text: root.compact(root.budget.used) + " of " + root.compact(root.budget.funded) + " tokens"
              + "  ·  " + root.budget.percent + "%"
            color: root.budgetColor
            font.family: root.fontFamily
            font.pixelSize: Style.font.body
          }

          // The bar itself: spent on top, room left underneath. Past the limit
          // the fill just stops at the edge -- `remaining` can be negative and
          // a negative width would draw backwards.
          Rectangle {
            id: budgetTrack
            width: parent.width
            height: Style.space(8)
            radius: height / 2
            color: root.tile

            Rectangle {
              width: budgetTrack.width * root.pct(root.budget.used, root.budget.funded)
              height: parent.height
              radius: height / 2
              color: root.budgetColor
              Behavior on width { NumberAnimation { duration: Style.duration(180) } }
            }
          }

          Text {
            textFormat: Text.PlainText
            text: root.budget.status === "over"
              ? root.compact(-root.budget.remaining) + " over budget"
              : root.compact(root.budget.remaining) + " left"
            color: root.dim
            font.family: root.fontFamily
            font.pixelSize: Style.font.bodySmall
          }
        }
      }
    }
  }
}
