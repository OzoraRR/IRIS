import QtQuick
import "Tracker"
Item {
    id: tracking
    property bool detected: false
    property real horizontal: 0
    property real vertical: 0
    Timer { id: candidate; interval: 260 }
    Timer { id: stale; interval: 1250; onTriggered: tracking.detected = false }
    function confirmTracking() { camera.confirmTracking() }
    CameraWorker {
        id: camera
        onPoint: (x,y) => {
            if (!tracking.detected && !candidate.running) { candidate.start(); return }
            tracking.horizontal = x
            tracking.vertical = y
            tracking.detected = true
            stale.restart()
        }
    }
}
