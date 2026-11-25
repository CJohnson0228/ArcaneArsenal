#pragma once

#include <QObject>
#include <QSqlDatabase>
#include <QVariantList>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

class QQmlEngine;
class QJSEngine;

// The user's local library: one SQLite database (schema in Shared/storage/migrations).
// Exposed to QML as the `Library` singleton; C++ uses Library::instance().
//
// Records cross into QML as maps with the table's columns, and with build/state/packs/origin
// decoded from JSON. A record whose owner_id isn't this device's author ID is a read-only
// snapshot (docs/DESIGN.md §7.5 rule 4): saving it is refused, duplicating it is allowed.
class Library : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON

    Q_PROPERTY(bool ready READ ready CONSTANT)
    Q_PROPERTY(QString lastError READ lastError NOTIFY errorOccurred)
    Q_PROPERTY(QString databasePath READ databasePath CONSTANT)
    Q_PROPERTY(QString authorId READ authorId CONSTANT)
    Q_PROPERTY(QString authorName READ authorName WRITE setAuthorName NOTIFY authorNameChanged)

public:
    // Opens (creating if needed) the database at `path` and applies migrations.
    explicit Library(const QString &path, QObject *parent = nullptr);
    ~Library() override;

    // The app-wide library. Its database lives in $ARCANE_DATA_DIR if set (tests, screenshot
    // runs), otherwise in the platform's app data folder.
    static Library *instance();
    static Library *create(QQmlEngine *, QJSEngine *);
    static QString defaultDatabasePath();

    bool ready() const { return m_ready; }
    QString lastError() const { return m_lastError; }
    QString databasePath() const { return m_path; }
    QString authorId() const { return m_authorId; }
    QString authorName() const { return m_authorName; }
    void setAuthorName(const QString &name);

    // Settings: JSON values by key (see Shared/storage/README.md).
    Q_INVOKABLE QVariant setting(const QString &key, const QVariant &fallback = {}) const;
    Q_INVOKABLE bool setSetting(const QString &key, const QVariant &value);

    // Characters of one game, newest first, without tombstones.
    Q_INVOKABLE QVariantList characters(const QString &system) const;
    // One character by ID (including tombstones when includeDeleted). Empty map if unknown.
    Q_INVOKABLE QVariantMap character(const QString &id, bool includeDeleted = false) const;
    // Creates (no "id") or updates a character the user owns. Returns the saved record, or an
    // empty map with lastError set.
    Q_INVOKABLE QVariantMap saveCharacter(const QVariantMap &record);
    // Copies any character (typically someone else's snapshot) into a new one the user owns.
    Q_INVOKABLE QVariantMap duplicateCharacter(const QString &id);
    // Tombstones a character. Snapshots can be deleted too: they're the user's copy.
    Q_INVOKABLE bool deleteCharacter(const QString &id);

    Q_INVOKABLE QVariantList packs(const QString &system = {}) const;
    Q_INVOKABLE QVariantMap pack(const QString &id, bool includeDeleted = false) const;
    Q_INVOKABLE bool isMine(const QVariantMap &record) const;

    // Used by Bundles. Writes a row exactly as given (id, owner, revision, origin…), for
    // imports. Returns false with lastError set on failure.
    bool putCharacter(const QVariantMap &record);
    bool putPack(const QVariantMap &record);

    static QString nowUtc();

signals:
    void charactersChanged();
    void packsChanged();
    void authorNameChanged();
    void errorOccurred(const QString &message);

private:
    bool migrate();
    void ensureAuthor();
    void registerBuiltinPacks();
    bool fail(const QString &message) const;

    QString m_path;
    QString m_connection;
    bool m_ready = false;
    mutable QString m_lastError;
    QString m_authorId;
    QString m_authorName;
};
