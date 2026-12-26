#include <QtQml/qqml.h>
#include <QQmlExtensionPlugin>
#include <QProcess>
#include <syslog.h>
#include <pwd.h>
#include <unistd.h>
#include <cmath>
class CameraWorker: public QObject {
    Q_OBJECT
    QProcess worker;
    bool reported=false;
public:
    Q_INVOKABLE void confirmTracking() {
        if (!reported && worker.state()==QProcess::Running) {
            syslog(LOG_INFO, "Eye Lock: live tracking rendered");
            reported=true;
        }
    }
    CameraWorker() {
        // Preview processes never access the camera.
        const auto *account = getpwnam("sddm");
        if (!account || geteuid()!=account->pw_uid) return;
        connect(&worker,&QProcess::readyReadStandardOutput,this,[this] {
            while (worker.canReadLine()) {
                const auto pair = worker.readLine().trimmed().split(' ');
                if (pair.size()!=2) continue;
                bool a=false,b=false;
                double x=pair.at(0).toDouble(&a), y=pair.at(1).toDouble(&b);
                if (a && b && std::abs(x)<=1 && std::abs(y)<=1) emit point(x,y);
            }
        });
        worker.setStandardErrorFile(QProcess::nullDevice());
        worker.start("/usr/bin/python", {"-I","/usr/share/sddm/themes/eye-lock/worker.py"});
    }
    ~CameraWorker() override {
        if (worker.state()!=QProcess::NotRunning) {
            worker.kill();
            worker.waitForFinished(250);
        }
    }
signals:
    void point(double x,double y);
};
class TrackerPlugin final: public QQmlExtensionPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QQmlExtensionInterface_iid)
public:
    void registerTypes(const char *uri) override {
        qmlRegisterType<CameraWorker>(uri,1,0,"CameraWorker");
    }
};
#include "tracker.moc"
