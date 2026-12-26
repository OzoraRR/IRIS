import QtQuick
import Quickshell
import Quickshell.Services.Pam

ShellRoot {
    PamContext {
        id: face
        config: "eye-lock-face"
        onPamMessage: if (responseRequired) Qt.exit(3)
        onCompleted: result => Qt.exit(result === PamResult.Success ? 42 : (result === PamResult.Failed ? 43 : 44))
    }
    Timer { running: true; interval: 100; onTriggered: if (!face.start()) Qt.exit(2) }
    Timer { running: true; interval: 8500; onTriggered: Qt.exit(4) }
}
