#pragma once

#include <QNetworkAccessManager>
#include <QObject>
#include <QQmlNetworkAccessManagerFactory>
#include <QStringList>
#include <QtQml/qqmlregistration.h>

class QQmlEngine;
class QJSEngine;

// The only door to the network (docs/DESIGN.md §7.5 rule 5). Every connection the app makes,
// from C++ or from QML (XMLHttpRequest, remote images), goes through GatedNetworkAccessManager,
// which refuses anything but local files and resources unless the user allowed that feature.
// tools/check-network-gate.sh fails the build if other code creates sockets or managers.
//
// The default is offline. Features: "catalog" (pack downloads), "hub", "lan". Each is "ask",
// "allow" or "deny"; nothing connects while offline is on, whatever the feature setting.
class NetworkGate : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON

    Q_PROPERTY(bool offline READ offline WRITE setOffline NOTIFY changed)
    Q_PROPERTY(QStringList features READ features CONSTANT)

public:
    static NetworkGate *instance();
    static NetworkGate *create(QQmlEngine *, QJSEngine *);

    bool offline() const { return m_offline; }
    void setOffline(bool offline);
    QStringList features() const;

    Q_INVOKABLE QString permission(const QString &feature) const;
    Q_INVOKABLE void setPermission(const QString &feature, const QString &value);
    // True only when not offline and the feature is set to "allow".
    Q_INVOKABLE bool mayConnect(const QString &feature) const;

    // For C++ features. Returns nullptr (and emits blocked) when the feature may not connect,
    // so callers can ask the user. The reply is parented to the manager.
    QNetworkReply *get(const QString &feature, const QNetworkRequest &request);

    // Installs the gated manager on a QML engine. Call once per engine, before loading QML.
    static void installOn(QQmlEngine &engine);

signals:
    void changed();
    void blocked(const QString &feature, const QUrl &url);

private:
    explicit NetworkGate(QObject *parent = nullptr);
    void load();
    void save();

    bool m_offline = true;
    QVariantMap m_permissions;
    QNetworkAccessManager *m_manager = nullptr;
};

// Refuses non-local requests unless the gate allows the feature named in the request's
// "arcane.feature" attribute. QML requests carry no feature, so they're always local-only.
class GatedNetworkAccessManager : public QNetworkAccessManager
{
    Q_OBJECT

public:
    using QNetworkAccessManager::QNetworkAccessManager;
    static constexpr QNetworkRequest::Attribute FeatureAttribute = QNetworkRequest::User;

protected:
    QNetworkReply *createRequest(Operation op, const QNetworkRequest &request, QIODevice *data) override;
};
