import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Services.Pam

ShellRoot {
    id: root
    Component.onCompleted: Quickshell.watchFiles = false
    FileView {
        id: heartbeat
        path: Quickshell.env("EYE_HEARTBEAT") || ""
        watchChanges: false
        atomicWrites: false
    }
    Timer {
        interval: 2000
        repeat: true
        running: locker.secure && heartbeat.path !== ""
        triggeredOnStart: true
        onTriggered: heartbeat.setText(String(Date.now()))
    }
    property string pending: ""
    property string message: ""
    property bool checking: false

    readonly property bool faceEnabled: Quickshell.env("EYE_FACE") === "1"
    property bool scanning: false
    property bool follow: true

    GazeTracker {
        id: gaze
        requested: root.follow && locker.secure && !root.scanning && !face.active && !root.checking && !finish.running
    }
    // Give the kernel time to release the camera before Howdy opens it.
    Timer {
        id: handoff
        interval: 130
        onTriggered: {
            if (!root.scanning || !locker.secure) return
            if (gaze.active) { restart(); return }
            if (!face.start()) {
                root.cancelScan()
                root.message = "Camera unavailable"
            }
        }
    }
    function cancelScan(): void {
        if (!scanning) return
        scanning = false
        deadline.stop()
        handoff.stop()
        if (face.active) face.abort()
    }
    function scan(): void {
        if (!faceEnabled || !locker.secure || checking || scanning || face.active || finish.running) return
        scanning = true
        message = ""
        deadline.restart()
        handoff.restart()
    }
    Timer {
        id: deadline
        interval: 7000
        onTriggered: {
            root.cancelScan()
            root.message = "Scan timed out"
        }
    }
    PamContext {
        id: face
        config: "eye-lock-face"
        onPamMessage: {
            // Never forward typed credentials to the camera service.
            if (responseRequired) root.cancelScan()
        }
        onCompleted: result => {
            if (!root.scanning) return
            deadline.stop()
            if (result === PamResult.Success && locker.secure && !root.checking) {
                locker.locked = false
                finish.start()
            } else {
                root.scanning = false
                root.message = "Use password or retry"
            }
        }
    }

    function authenticate(password: string): void {
        if (!locker.secure || checking || pam.active || !password.length) return
        cancelScan()
        checking = true
        pending = password
        message = ""
        if (!pam.start()) {
            pending = ""
            checking = false
            Qt.exit(2)
        }
    }
    // Do not leave the input field read-only if a PAM helper hangs.
    Timer { interval: 20000; running: root.checking && !finish.running; onTriggered: Qt.exit(2) }
    PamContext {
        id: pam
        config: "hyprlock"
        onPamMessage: {
            if (!responseRequired) return
            if (!root.pending.length || responseVisible) {
                root.pending = ""
                abort()
                root.checking = false
                Qt.exit(2)
                return
            }
            respond(root.pending)
            root.pending = ""
        }
        onCompleted: result => {
            root.pending = ""
            if (result === PamResult.Success && root.checking && locker.secure) {
                locker.locked = false
                finish.start()
                return
            }
            root.checking = false
            if (result === PamResult.Error) Qt.exit(2)
            else root.message = "Try again"
        }
    }
    Timer { id: finish; interval: 150; onTriggered: Qt.exit(42) }
    Timer { interval: 5000; running: !locker.secure && !finish.running; onTriggered: Qt.exit(2) }
    WlSessionLock {
        id: locker
        locked: true
        WlSessionLockSurface {
            EyeScene {
                anchors.fill: parent
                focus: true
                interactive: locker.secure
                tracking: gaze.detected
                gazeX: gaze.horizontal
                gazeY: gaze.vertical
                busy: root.checking
                faceEnabled: root.faceEnabled
                scanning: root.scanning
                statusText: root.scanning ? "Scanning…" : root.message
                onTrackingToggle: {
                    root.follow = !root.follow
                    root.message = root.follow ? "" : "Tracking paused"
                }
                onScanRequested: root.scan()
                onCancelRequested: {
                    root.cancelScan()
                    root.message = ""
                }
                onSubmit: password => root.authenticate(password)
            }
        }
    }
}
