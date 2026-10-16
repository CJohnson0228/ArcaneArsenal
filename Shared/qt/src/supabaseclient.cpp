#include "supabaseclient.h"

#include <QJsonArray>
#include <QJsonObject>
#include <QNetworkReply>
#include <QUrlQuery>

namespace {

QString configValue(const char *envName, const char *compiledDefault)
{
    const QString fromEnv = qEnvironmentVariable(envName);
    return fromEnv.isEmpty() ? QString::fromUtf8(compiledDefault) : fromEnv;
}

QByteArray toJson(const QVariantMap &map)
{
    return QJsonDocument(QJsonObject::fromVariantMap(map)).toJson(QJsonDocument::Compact);
}

// GoTrue and PostgREST use different keys for their error text.
QString errorText(const QJsonDocument &doc, const QString &fallback)
{
    const QJsonObject obj = doc.object();
    for (const char *key : {"msg", "error_description", "message", "error"}) {
        const QString text = obj.value(QLatin1String(key)).toString();
        if (!text.isEmpty())
            return text;
    }
    return fallback;
}

} // namespace

SupabaseClient::SupabaseClient(QObject *parent)
    : QObject(parent)
    , m_baseUrl(configValue("ARCANE_SUPABASE_URL", ARCANE_SUPABASE_URL))
    , m_anonKey(configValue("ARCANE_SUPABASE_ANON_KEY", ARCANE_SUPABASE_ANON_KEY))
{
    while (m_baseUrl.endsWith(u'/'))
        m_baseUrl.chop(1);
}

QNetworkRequest SupabaseClient::makeRequest(const QString &pathAndQuery) const
{
    QNetworkRequest request(QUrl(m_baseUrl + pathAndQuery));
    request.setHeader(QNetworkRequest::ContentTypeHeader, QByteArrayLiteral("application/json"));
    request.setRawHeader("apikey", m_anonKey.toUtf8());
    if (!m_accessToken.isEmpty())
        request.setRawHeader("Authorization", "Bearer " + m_accessToken.toUtf8());
    return request;
}

void SupabaseClient::send(const QByteArray &verb, const QNetworkRequest &request,
                          const QByteArray &body, JsonHandler onSuccess)
{
    if (!configured()) {
        emit errorOccurred(tr("Supabase is not configured (set ARCANE_SUPABASE_ANON_KEY)."));
        return;
    }

    QNetworkReply *reply = m_network.sendCustomRequest(request, verb, body);
    if (m_pending++ == 0)
        emit busyChanged();

    connect(reply, &QNetworkReply::finished, this, [this, reply, onSuccess = std::move(onSuccess)] {
        reply->deleteLater();
        if (--m_pending == 0)
            emit busyChanged();

        const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
        if (status == 0) {
            emit errorOccurred(reply->errorString());
            return;
        }

        const QJsonDocument doc = QJsonDocument::fromJson(reply->readAll());
        if (status >= 400) {
            emit errorOccurred(errorText(doc, reply->errorString()));
            return;
        }
        if (onSuccess)
            onSuccess(doc);
    });
}

void SupabaseClient::applySession(const QJsonObject &session)
{
    m_accessToken = session.value(u"access_token").toString();
    m_refreshToken = session.value(u"refresh_token").toString();
    m_userEmail = session.value(u"user").toObject().value(u"email").toString();
    emit sessionChanged();
}

void SupabaseClient::clearSession()
{
    m_accessToken.clear();
    m_refreshToken.clear();
    m_userEmail.clear();
    emit sessionChanged();
}

void SupabaseClient::signUp(const QString &email, const QString &password)
{
    const QVariantMap body{{QStringLiteral("email"), email}, {QStringLiteral("password"), password}};
    send("POST", makeRequest(QStringLiteral("/auth/v1/signup")), toJson(body),
         [this](const QJsonDocument &doc) {
             // With email confirmation enabled, no session is returned until the user confirms.
             if (doc.object().contains(u"access_token"))
                 applySession(doc.object());
             else
                 emit infoMessage(tr("Check your email to confirm your account."));
         });
}

void SupabaseClient::signIn(const QString &email, const QString &password)
{
    const QVariantMap body{{QStringLiteral("email"), email}, {QStringLiteral("password"), password}};
    send("POST", makeRequest(QStringLiteral("/auth/v1/token?grant_type=password")), toJson(body),
         [this](const QJsonDocument &doc) { applySession(doc.object()); });
}

void SupabaseClient::signOut()
{
    if (signedIn())
        send("POST", makeRequest(QStringLiteral("/auth/v1/logout")), {}, nullptr);
    clearSession();
}

void SupabaseClient::fetchCharacters()
{
    send("GET", makeRequest(QStringLiteral("/rest/v1/characters?select=*&order=updated_at.desc")), {},
         [this](const QJsonDocument &doc) { emit charactersFetched(doc.array().toVariantList()); });
}

void SupabaseClient::saveCharacter(const QVariantMap &character)
{
    QVariantMap body = character;
    body.remove(QStringLiteral("user_id")); // set by the database from the JWT

    QNetworkRequest request = makeRequest(QStringLiteral("/rest/v1/characters?on_conflict=id"));
    request.setRawHeader("Prefer", "resolution=merge-duplicates,return=representation");

    send("POST", request, toJson(body), [this](const QJsonDocument &doc) {
        const QJsonArray rows = doc.array();
        if (!rows.isEmpty())
            emit characterSaved(rows.first().toObject().toVariantMap());
    });
}

void SupabaseClient::deleteCharacter(const QString &id)
{
    QUrlQuery query;
    query.addQueryItem(QStringLiteral("id"), QStringLiteral("eq.") + id);
    send("DELETE", makeRequest(QStringLiteral("/rest/v1/characters?") + query.toString(QUrl::FullyEncoded)), {},
         [this, id](const QJsonDocument &) { emit characterDeleted(id); });
}
