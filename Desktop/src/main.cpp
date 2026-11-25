#include "networkgate.h"

#include <QDir>
#include <QGuiApplication>
#include <QQuickWindow>
#include <QTimer>
#include <QQmlApplicationEngine>
#include <QQuickStyle>
#include <QtQml/qqmlextensionplugin.h>

Q_IMPORT_QML_PLUGIN(ArcaneArsenal_CorePlugin)

int main(int argc, char *argv[])
{
    QGuiApplication app(argc, argv);
    QGuiApplication::setApplicationName(QStringLiteral("Arcane Arsenal"));
    QGuiApplication::setOrganizationName(QStringLiteral("ArcaneArsenal"));

    QQuickStyle::setStyle(QStringLiteral("Material"));

    QQmlApplicationEngine engine;
    NetworkGate::installOn(engine); // QML network access goes through the gate too
    QObject::connect(
        &engine, &QQmlApplicationEngine::objectCreationFailed, &app,
        [] { QCoreApplication::exit(-1); }, Qt::QueuedConnection);
    engine.loadFromModule("ArcaneArsenal.Desktop", "Main");

    // Developer aid: ARCANE_DEV_SHOTS=<dir> saves a picture of each main screen and quits.
    // Use with QT_QPA_PLATFORM=offscreen and ARCANE_DATA_DIR=<scratch dir>.
    if (const QString shots = qEnvironmentVariable("ARCANE_DEV_SHOTS"); !shots.isEmpty()) {
        auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().value(0));
        if (!window)
            return 1;
        QDir().mkpath(shots);
        const QStringList pages{QStringLiteral("launcher"), QStringLiteral("workspace"),
                                QStringLiteral("settings"), QStringLiteral("licences")};
        for (int i = 0; i < pages.size(); ++i) {
            QTimer::singleShot(400 + i * 600, window, [window, page = pages[i]] {
                QMetaObject::invokeMethod(window, "devShow", Q_ARG(QVariant, page));
            });
            QTimer::singleShot(700 + i * 600, window, [window, shots, page = pages[i]] {
                window->grabWindow().save(QDir(shots).filePath(page + QStringLiteral(".png")));
            });
        }
        QTimer::singleShot(400 + int(pages.size()) * 600, &app, &QCoreApplication::quit);
    }

    return app.exec();
}
