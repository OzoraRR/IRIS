import QtQuick
import Quickshell
import Quickshell.Io

Item {
    id: tracker
    property bool requested: false
    readonly property bool detected: requested && fresh
    property bool fresh: false
    readonly property bool active: worker.running
    property real horizontal: 0
    property real vertical: 0
    onRequestedChanged: {
        if (!requested) { fresh = false; stale.stop(); candidate.stop() }
    }
    // Ignore isolated false detections before switching out of the video.
    Timer { id: candidate; interval: 260 }
    Timer { id: stale; interval: 1250; onTriggered: tracker.fresh = false }
    Process {
        id: worker
        command: ["/usr/bin/python", "-I", Quickshell.shellDir + "/track.py"]
        running: tracker.requested
        stdout: SplitParser {
            onRead: line => {
                if (!tracker.requested) return
                const values = line.trim().split(" ").map(Number)
                if (values.length !== 2 || !values.every(v => isFinite(v) && Math.abs(v) <= 1)) return
                if (!tracker.fresh && !candidate.running) { candidate.start(); return }
                tracker.horizontal = values[0]
                tracker.vertical = values[1]
                tracker.fresh = true
                stale.restart()
            }
        }
    }
}
