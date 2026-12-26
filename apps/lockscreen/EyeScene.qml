import QtQuick
import QtMultimedia

Rectangle {
    id: scene
    color: "black"
    readonly property real unit: Math.min(width / 1536, height / 960)
    property date now: new Date()
    Timer { interval: 1000; running: true; repeat: true; onTriggered: scene.now = new Date() }
    property bool tracking: false
    property real gazeX: 0
    property real gazeY: 0
    // Hold the gaze during the short IR camera handoff back from Howdy.
    onScanningChanged: if (!scanning) handoffGrace.restart()
    Timer { id: handoffGrace; interval: 650 }
    readonly property bool gazeVisible: (tracking || scanning || handoffGrace.running) && eyeShader.status !== ShaderEffect.Error && eyeTexture.status === Image.Ready && scleraTexture.status === Image.Ready
    property bool showingGaze: false
    property real closure: 0
    onGazeVisibleChanged: if (!blink.running && gazeVisible !== showingGaze) blink.start()

    // Never dissolve between two different pupil positions. Switch sources
    // only after the upper and lower lids meet, including during a handoff.
    SequentialAnimation {
        id: blink
        NumberAnimation { target: scene; property: "closure"; to: 1; duration: 93; easing.type: Easing.InOutQuad }
        ScriptAction { script: scene.showingGaze = scene.gazeVisible }
        PauseAnimation { duration: 35 }
        NumberAnimation { target: scene; property: "closure"; to: 0; duration: 168; easing.type: Easing.OutCubic }
        onFinished: {
            if (scene.gazeVisible !== scene.showingGaze) blink.start()
            else rest.interval = 4700 + Math.floor(Math.random() * 3900)
        }
    }
    Timer {
        id: rest
        interval: 5700
        running: scene.showingGaze && !blink.running && !scene.scanning
        onTriggered: blink.start()
    }
    Video {
        id: idleVideo
        anchors.fill: parent
        source: Qt.resolvedUrl("eye.mp4")
        loops: MediaPlayer.Infinite
        muted: true
        fillMode: VideoOutput.PreserveAspectFit
        visible: !scene.showingGaze
        Component.onCompleted: if (visible) play()
        onVisibleChanged: visible ? play() : pause()
    }
    Image {
        id: eyeTexture
        visible: false
        source: "gaze.png"
    }
    Image {
        id: scleraTexture
        visible: false
        source: "sclera.png"
    }
    ShaderEffect {
        id: eyeShader
        visible: scene.showingGaze
        anchors.centerIn: parent
        width: 512 * scene.unit
        height: 320 * scene.unit
        property var source: eyeTexture
        property var veins: scleraTexture
        property real droop: motion.droop
        property vector2d direction: Qt.vector2d(motion.x, motion.y)
        fragmentShader: Qt.resolvedUrl("gaze.frag.qsb")
    }
    FrameAnimation {
        id: motion
        running: scene.showingGaze || scene.gazeVisible
        property real x: 0
        property real y: 0
        property real vx: 0
        property real vy: 0
        property real droop: 0
        property real waitTime: 1.6 + Math.random() * 1.2
        property real holdTime: 0
        property real amount: 0
        onTriggered: {
            if (!scene.gazeVisible) return
            const tx = scene.scanning || !scene.tracking ? 0 : scene.gazeX
            const ty = scene.scanning || !scene.tracking ? 0 : scene.gazeY
            // Closed form of a critically damped spring. Retain velocity
            // between camera frames even when the target reverses.
            const dt = Math.min(frameTime, 0.05)
            // Brief, irregular changes in lid tension, independent of blinks.
            if (!scene.tracking || scene.scanning || blink.running) {
                holdTime = 0
                waitTime = Math.max(waitTime, 0.85)
            } else if (holdTime > 0) {
                holdTime -= dt
            } else if ((waitTime -= dt) <= 0) {
                amount = 0.52 + Math.random() * 0.48
                holdTime = 0.38 + Math.random() * 0.50
                waitTime = 2.6 + Math.random() * 3.7
            }
            const target = holdTime > 0 ? amount : 0
            droop += (target - droop) * (1 - Math.exp(-dt * (target > droop ? 7 : 4)))
            const dx = x - tx, dy = y - ty
            const rate = 20 + 12 * Math.min(1, Math.hypot(dx,dy)*2)
            const decay = Math.exp(-rate * dt)
            const ax = (vx + rate*dx)*dt, ay = (vy + rate*dy)*dt
            vx = (vx - rate*ax) * decay
            vy = (vy - rate*ay) * decay
            x = tx + (dx + ax) * decay
            y = ty + (dy + ay) * decay
        }
    }
    ShaderEffect {
        anchors.centerIn: parent
        width: 563.2 * scene.unit
        height: 352 * scene.unit
        visible: closed > 0
        property real closed: scene.closure
        fragmentShader: Qt.resolvedUrl("lid.frag.qsb")
    }
    MouseArea {
        anchors.centerIn: parent
        anchors.horizontalCenterOffset: 12 * scene.unit
        width: 422 * scene.unit
        height: 252 * scene.unit
        enabled: scene.interactive && scene.faceEnabled && !scene.busy && !scene.scanning
        acceptedButtons: Qt.LeftButton
        containmentMask: QtObject {
            function contains(point: point): bool {
                const x = point.x / (211 * scene.unit) - 1
                const y = point.y / (126 * scene.unit) - 1
                return x*x + y*y <= 1
            }
        }
        onDoubleClicked: {
            entry.clear()
            entry.forceActiveFocus()
            scene.scanRequested()
        }
    }
    Column {
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.leftMargin: 68 * scene.unit
        anchors.bottomMargin: 58 * scene.unit
        spacing: 4 * scene.unit
        Text {
            text: Qt.formatTime(scene.now, "HH:mm")
            font.family: "Fira Sans"
            font.weight: Font.Light
            font.pixelSize: 94 * scene.unit
            color: "#f1f1f1"
        }
        Text {
            x: 5 * scene.unit
            text: scene.now.toLocaleDateString(Qt.locale("en_GB"), "dddd, d MMMM yyyy").toUpperCase()
            font.family: "Fira Sans"
            font.pixelSize: 14 * scene.unit
            font.letterSpacing: 2 * scene.unit
            color: "#aaa"
        }
    }
    property bool faceEnabled: false
    property bool scanning: false
    signal trackingToggle()
    signal scanRequested()
    signal cancelRequested()
    property bool interactive: false
    property bool busy: false
    property string statusText: ""
    signal submit(string password)
    Item {
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height / 2 + 299 * scene.unit
        width: 252 * scene.unit
        height: 46 * scene.unit
        Text {
            anchors.centerIn: parent
            visible: entry.length === 0
            text: scene.busy ? "Checking…" : (scene.statusText || "Password")
            font.family: "Fira Sans"
            font.pixelSize: 17 * scene.unit
            font.letterSpacing: 1 * scene.unit
            color: "#aaa"
        }
        TextInput {
            id: entry
            anchors.fill: parent
            focus: scene.interactive
            readOnly: !scene.interactive || scene.busy
            echoMode: TextInput.Password
            passwordMaskDelay: 0
            cursorVisible: false
            color: "white"
            font.pixelSize: 18 * scene.unit
            horizontalAlignment: TextInput.AlignHCenter
            verticalAlignment: TextInput.AlignVCenter
            clip: true
            Keys.onEscapePressed: { clear(); scene.cancelRequested() }
            Keys.onPressed: event => {
                if (event.key === Qt.Key_F7 && !readOnly && !scene.scanning) {
                    event.accepted = true
                    if (!event.isAutoRepeat) scene.trackingToggle()
                }
                const enter = event.key === Qt.Key_Return || event.key === Qt.Key_Enter
                if ((event.key === Qt.Key_F8 || enter) && scene.faceEnabled && !readOnly && !length) {
                    event.accepted = true
                    if (!event.isAutoRepeat && !scene.scanning) scene.scanRequested()
                }
            }
            onTextEdited: if (length) scene.cancelRequested()
            onAccepted: {
                if (!readOnly && length) {
                    scene.submit(text)
                    clear()
                }
            }
            onTextChanged: expiry.restart()
            Timer { id: expiry; interval: 30000; onTriggered: entry.clear() }
        }
        Text {
            anchors.top: parent.bottom
            anchors.topMargin: 12 * scene.unit
            anchors.horizontalCenter: parent.horizontalCenter
            visible: scene.scanning && scene.faceEnabled && !scene.busy && !entry.length
            text: "ESC  ·  Cancel"
            font.family: "Fira Sans"
            font.pixelSize: 13 * scene.unit
            color: "#888"
        }
        Rectangle {
            width: parent.width
            anchors.bottom: parent.bottom
            height: 0.8 * scene.unit
            opacity: 0.5
            color: "#666"
        }
    }
}
