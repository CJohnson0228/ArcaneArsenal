#include "networkgate.h"
#include "library.h"

#include <QJSEngine>
#include <QLoggingCategory>
#include <QQmlEngine>

Q_LOGGING_CATEGORY(lcNet, "arcane.network")

namespace {

const QStringList kFeatures{QStringLiteral("catalog"), QStringLiteral("hub"), QStringLiteral("lan")};
const QStringList kValues{QStringLiteral("ask"), QStringLiteral("allow"), QStringLiteral("deny")};

bool isLocal(const QUrl &url)
{
    const QString scheme = url.scheme();
    return scheme == u"file" || scheme == u"qrc" || scheme.isEmpty() || scheme == u"data"
           || scheme == u"content" /* Android document URIs */;
}

class QmlFactory : public QQmlNetworkAccessManagerFactory
{
public:
    QNetworkAccessManager *create(QObject *parent) override { return new GatedNetworkAccessManager(parent); }
};

} // namespace

NetworkGate::NetworkGate(QObject *parent)
    : QObject(parent)
{
    load();
}

NetworkGate *NetworkGate::instance()
{
    static NetworkGate *gate = new NetworkGate();
    return gate;
}

NetworkGate *NetworkGate::create(QQmlEngine *, QJSEngine *)
{
    NetworkGate *gate = instance();
    QJSEngine::setObjectOwnership(gate, QJSEngine::CppOwnership);
    return gate;
}

QStringList NetworkGate::features() const
{
    return kFeatures;
}

void NetworkGate::load()
{
    const QVariantMap stored = Library::instance()->setting(QStringLiteral("network")).toMap();
    m_offline = stored.value(QStringLiteral("offline"), true).toBool();
    for (const QString &f : kFeatures) {
        const QString v = stored.value(f, QStringLiteral("ask")).toString();
        m_permissions.insert(f, kValues.contains(v) ? v : QStringLiteral("ask"));
    }
}

void NetworkGate::save()
{
    QVariantMap stored = m_permissions;
    stored.insert(QStringLiteral("offline"), m_offline);
    Library::instance()->setSetting(QStringLiteral("network"), stored);
    emit changed();
}

void NetworkGate::setOffline(bool offline)
{
    if (offline == m_offline)
        return;
    m_offline = offline;
    save();
}

QString NetworkGate::permission(const QString &feature) const
{
    return m_permissions.value(feature, QStringLiteral("deny")).toString();
}

void NetworkGate::setPermission(const QString &feature, const QString &value)
{
    if (!kFeatures.contains(feature) || !kValues.contains(value) || permission(feature) == value)
        return;
    m_permissions.insert(feature, value);
    save();
}

bool NetworkGate::mayConnect(const QString &feature) const
{
    return !m_offline && permission(feature) == u"allow";
}

QNetworkReply *NetworkGate::get(const QString &feature, const QNetworkRequest &request)
{
    if (!isLocal(request.url()) && !mayConnect(feature)) {
        emit blocked(feature, request.url());
        return nullptr;
    }
    if (!m_manager)
        m_manager = new GatedNetworkAccessManager(this);
    QNetworkRequest tagged(request);
    tagged.setAttribute(GatedNetworkAccessManager::FeatureAttribute, feature);
    return m_manager->get(tagged);
}

void NetworkGate::installOn(QQmlEngine &engine)
{
    static QmlFactory factory;
    engine.setNetworkAccessManagerFactory(&factory);
}

QNetworkReply *GatedNetworkAccessManager::createRequest(Operation op, const QNetworkRequest &request,
                                                        QIODevice *data)
{
    if (!isLocal(request.url())) {
        const QString feature = request.attribute(FeatureAttribute).toString();
        if (feature.isEmpty() || !NetworkGate::instance()->mayConnect(feature)) {
            qCInfo(lcNet).noquote() << "Blocked" << request.url().toDisplayString()
                                    << (feature.isEmpty() ? QStringLiteral("(no feature)") : feature);
            // An unsupported scheme makes Qt return an immediate error reply.
            QNetworkRequest refused(request);
            refused.setUrl(QUrl(QStringLiteral("arcane-blocked:") + request.url().toString()));
            return QNetworkAccessManager::createRequest(op, refused, data);
        }
    }
    return QNetworkAccessManager::createRequest(op, request, data);
}
