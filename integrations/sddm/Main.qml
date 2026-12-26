import QtQuick
import QtQuick.Controls
import QtQuick.Window

Rectangle {
    id: root
    color: "black"
    property bool follow: true
    property bool pending: false
    property bool face: false
    property string message: ""
    readonly property string account: users.editText.trim()
    readonly property bool valid: account.length > 0 && sessions.currentIndex >= 0
    function login(password) {
        if (pending || !valid) return
        hideKeyboard()
        pending = true
        message = ""
        sddm.login(account, password, sessions.currentIndex)
    }
    function cancel() {
        if (pending) return
        handoff.stop()
        face = false
        message = ""
    }
    Connections {
        target: sddm
        function onLoginFailed() {
            root.message = root.face ? "Face unavailable · Use password" : "Login failed"
            root.pending = false
            root.face = false
            scene.refocus()
        }
        function onLoginSucceeded() { root.pending = true }
    }
    // Keep the password form independent of camera/plugin availability.
    Loader {
        id: tracker
        active: root.follow && !root.pending && !root.face && root.Window.active
        source: "Tracking.qml"
    }
    Timer {
        id: handoff
        interval: 650
        onTriggered: if (root.face) root.login("")
    }
    EyeScene {
        id: scene
        anchors.fill: parent
        anchors.bottomMargin: root.panelHeight
        interactive: true
        readonly property bool receivingGaze: tracking && showingGaze
        onReceivingGazeChanged: if (receivingGaze && tracker.item) tracker.item.confirmTracking()
        tracking: tracker.item ? tracker.item.detected : false
        gazeX: tracker.item ? tracker.item.horizontal : 0
        gazeY: tracker.item ? tracker.item.vertical : 0
        faceEnabled: root.valid && root.account === "iris_demo"
        busy: root.pending
        scanning: root.face
        statusText: root.valid ? root.message : "Select user and session"
        onTrackingToggle: root.follow = !root.follow
        onScanRequested: {
            if (root.pending || root.face || !faceEnabled) return
            root.face = true
            root.message = "Preparing camera…"
            handoff.start()
        }
        onCancelRequested: root.cancel()
        onSubmit: password => { root.cancel(); root.login(password) }
    }
    property bool keyboardRequested: false
    readonly property real panelHeight: keyboard.visible ? keyboard.height : 0
    function hideKeyboard() {
        keyboardRequested = false
        Qt.inputMethod.hide()
    }
    Connections {
        target: Qt.inputMethod
        function onVisibleChanged() {
            if (!Qt.inputMethod.visible) root.keyboardRequested = false
        }
    }
    function toggleKeyboard() {
        if (panelHeight > 0) hideKeyboard()
        else {
            scene.refocus()
            keyboardRequested = true
            Qt.inputMethod.show()
        }
    }
    Loader {
        id: keyboard
        visible: root.keyboardRequested && item && item.active
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        width: Math.min(root.width, root.height * 1.14)
        source: "Keyboard.qml"
    }
    Button {
        id: keys
        anchors.right: options.left
        anchors.verticalCenter: options.verticalCenter
        width: 54; height: 42
        focusPolicy: Qt.NoFocus
        visible: keyboard.status === Loader.Ready
        enabled: options.enabled
        Accessible.name: "Virtual keyboard"
        background: Rectangle { color: keys.hovered || root.panelHeight > 0 ? "#222" : "transparent"; radius: 9 }
        contentItem: Text { text: "⌨"; font.pixelSize: 26; color: "#bbb"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
        onClicked: root.toggleKeyboard()
    }
    Shortcut { sequence: "F6"; enabled: keys.visible && keys.enabled && !settings.opened; onActivated: root.toggleKeyboard() }
    // Keep session and power controls off the main canvas until requested.
    Button {
        id: options
        anchors.right: parent.right
        anchors.bottom: scene.bottom
        anchors.margins: 32 * scene.unit
        width: 52; height: 42
        enabled: !root.pending && !root.face
        background: Rectangle { color: options.hovered ? "#222" : "transparent"; radius: 9 }
        contentItem: Text { text: "•••"; color: "#aaa"; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
        Accessible.name: "Login options"
        onClicked: settings.open()
    }
    Shortcut { sequence: "F2"; enabled: options.enabled; onActivated: settings.open() }
    Popup {
        id: settings
        x: parent.width - width - 32; y: parent.height - height - 80
        modal: true; focus: true; padding: 18
        onAboutToShow: root.hideKeyboard()
        onClosed: { scene.refocus(); root.hideKeyboard() }
        background: Rectangle { color: "#171717"; radius: 12; border.color: "#444" }
        contentItem: Column {
            spacing: 10
            Label { text: "User"; color: "white" }
            ComboBox {
                id: users; width: 270
                palette.text: "#181818"; palette.base: "#f5f5f5"; palette.buttonText: "#181818"
                model: userModel; textRole: "name"; editable: true
                currentIndex: Math.max(0, userModel.lastIndex)
                onActivated: editText = currentText
            }
            Label { text: "Session"; color: "white" }
            ComboBox {
                id: sessions; width: 270
                model: sessionModel; textRole: "name"
                currentIndex: Math.max(0, sessionModel.lastIndex)
            }
            Label {
                color: "#ccc"
                text: !root.follow ? "Eye tracking off" : !tracker.item ? "Tracker unavailable"
                      : !tracker.item.detected ? "Looking for face…" : scene.showingGaze ? "Eye tracking active" : "Face detected"
            }
            Row {
                spacing: 6
                Button { text: "Restart"; enabled: sddm.canReboot; onClicked: sddm.reboot() }
                Button { text: "Shut down"; enabled: sddm.canPowerOff; onClicked: sddm.powerOff() }
                Button { text: "Done"; onClicked: settings.close() }
            }
        }
    }
    Component.onCompleted: scene.refocus()
}
