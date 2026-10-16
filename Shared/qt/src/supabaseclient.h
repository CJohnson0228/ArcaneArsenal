#pragma once

#include <QJsonDocument>
#include <QNetworkAccessManager>
#include <QNetworkRequest>
#include <QObject>
#include <QVariantList>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

#include <functional>

// Minimal Supabase client over the REST APIs (GoTrue auth + PostgREST).
// There is no official Qt SDK, so this talks HTTP directly.
//
// TODO: refresh the access token before it expires (POST /auth/v1/token?grant_type=refresh_token)
// TODO: persist the refresh token securely (e.g. QtKeychain) so sessions survive restarts
class SupabaseClient : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON

    Q_PROPERTY(bool configured READ configured CONSTANT)
    Q_PROPERTY(bool signedIn READ signedIn NOTIFY sessionChanged)
    Q_PROPERTY(QString userEmail READ userEmail NOTIFY sessionChanged)
    Q_PROPERTY(bool busy READ busy NOTIFY busyChanged)

public:
    explicit SupabaseClient(QObject *parent = nullptr);

    bool configured() const { return !m_baseUrl.isEmpty() && !m_anonKey.isEmpty(); }
    bool signedIn() const { return !m_accessToken.isEmpty(); }
    QString userEmail() const { return m_userEmail; }
    bool busy() const { return m_pending > 0; }

    Q_INVOKABLE void signUp(const QString &email, const QString &password);
    Q_INVOKABLE void signIn(const QString &email, const QString &password);
    Q_INVOKABLE void signOut();

    Q_INVOKABLE void fetchCharacters();
    // Insert when the map has no "id", otherwise upsert on id.
    Q_INVOKABLE void saveCharacter(const QVariantMap &character);
    Q_INVOKABLE void deleteCharacter(const QString &id);

signals:
    void sessionChanged();
    void busyChanged();
    void charactersFetched(const QVariantList &characters);
    void characterSaved(const QVariantMap &character);
    void characterDeleted(const QString &id);
    void infoMessage(const QString &message);
    void errorOccurred(const QString &message);

private:
    using JsonHandler = std::function<void(const QJsonDocument &)>;

    QNetworkRequest makeRequest(const QString &pathAndQuery) const;
    void send(const QByteArray &verb, const QNetworkRequest &request, const QByteArray &body,
              JsonHandler onSuccess);
    void applySession(const QJsonObject &session);
    void clearSession();

    QNetworkAccessManager m_network;
    QString m_baseUrl;
    QString m_anonKey;
    QString m_accessToken;
    QString m_refreshToken;
    QString m_userEmail;
    int m_pending = 0;
};
