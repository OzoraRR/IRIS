import Quickshell
import QtQuick

FloatingWindow {
    title: "Lock screen preview • Esc to exit"
    implicitWidth: 1152
    implicitHeight: 720
    color: "black"
    GazeTracker {
        id: previewTracker
        requested: Quickshell.env("EYE_TRACK_PREVIEW") === "1"
    }
    EyeScene {
        tracking: previewTracker.detected
        gazeX: previewTracker.horizontal
        gazeY: previewTracker.vertical
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height * 1.6)
        height: width / 1.6
        focus: true
        Keys.onEscapePressed: Qt.quit()
        Timer {
            interval: 620
            running: Quickshell.env("EYE_PREVIEW_CAPTURE") === "1"
            onTriggered: parent.grabToImage(result => {
                console.log(result.saveToFile(Quickshell.env("PWD") + "/preview.png"))
                Qt.quit()
            }, Qt.size(1920, 1200))
        }
    }
}
