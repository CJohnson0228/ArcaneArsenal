#include "library.h"

#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJSEngine>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLoggingCategory>
#include <QSqlError>
#include <QSqlQuery>
#include <QSqlRecord>
#include <QStandardPaths>
#include <QUuid>

Q_LOGGING_CATEGORY(lcLibrary, "arcane.library")

namespace {

// JSON columns: decoded to maps/lists for QML, encoded back on write.
const QStringList kJsonColumns{QStringLiteral("build"), QStringLiteral("state"),
                               QStringLiteral("packs"), QStringLiteral("origin"),
                               QStringLiteral("manifest"), QStringLiteral("content")};

QString newId()
{
    return QUuid::createUuid().toString(QUuid::WithoutBraces).toLower();
}

QString toJsonText(const QVariant &value)
{
    const QJsonValue v = QJsonValue::fromVariant(value);
    if (v.isObject())
        return QString::fromUtf8(QJsonDocument(v.toObject()).toJson(QJsonDocument::Compact));
    if (v.isArray())
        return QString::fromUtf8(QJsonDocument(v.toArray()).toJson(QJsonDocument::Compact));
    // Scalars: wrap and unwrap so strings/numbers/bools are encoded as JSON too.
    const QByteArray wrapped = QJsonDocument(QJsonArray{v}).toJson(QJsonDocument::Compact);
    return QString::fromUtf8(wrapped.mid(1, wrapped.size() - 2));
}

QVariant fromJsonText(const QString &text)
{
    const QByteArray wrapped = "[" + text.toUtf8() + "]";
    const QJsonDocument doc = QJsonDocument::fromJson(wrapped);
    if (!doc.isArray() || doc.array().isEmpty())
        return {};
    return doc.array().first().toVariant();
}

QVariantMap rowToMap(const QSqlQuery &q)
{
    QVariantMap row;
    const QSqlRecord rec = q.record();
    for (int i = 0; i < rec.count(); ++i) {
        const QString name = rec.fieldName(i);
        const QVariant value = q.value(i);
        if (kJsonColumns.contains(name))
            row.insert(name, fromJsonText(value.toString()));
        else if (name == u"builtin")
            row.insert(name, value.toInt() != 0);
        else
            row.insert(name, value);
    }
    return row;
}

// Splits a migration file into statements: semicolons inside quotes or comments don't count.
QStringList splitSql(const QString &sql)
{
    QStringList out;
    QString current;
    enum { Code, Single, Double, LineComment, BlockComment } state = Code;
    for (qsizetype i = 0; i < sql.size(); ++i) {
        const QChar c = sql[i];
        const QChar next = i + 1 < sql.size() ? sql[i + 1] : QChar();
        switch (state) {
        case Code:
            if (c == u'-' && next == u'-') {
                state = LineComment;
                ++i;
                continue;
            }
            if (c == u'/' && next == u'*') {
                state = BlockComment;
                ++i;
                continue;
            }
            if (c == u'\'')
                state = Single;
            else if (c == u'"')
                state = Double;
            if (c == u';') {
                if (!current.trimmed().isEmpty())
                    out << current.trimmed();
                current.clear();
                continue;
            }
            current += c;
            break;
        case Single:
            current += c;
            if (c == u'\'')
                state = Code;
            break;
        case Double:
            current += c;
            if (c == u'"')
                state = Code;
            break;
        case LineComment:
            if (c == u'\n') {
                state = Code;
                current += c;
            }
            break;
        case BlockComment:
            if (c == u'*' && next == u'/') {
                state = Code;
                ++i;
            }
            break;
        }
    }
    if (!current.trimmed().isEmpty())
        out << current.trimmed();
    return out;
}

const QString kBuiltinAuthor = QStringLiteral("arcane-arsenal:builtin");

const QString kSrdAttribution = QStringLiteral(
    "This work includes material from the System Reference Document 5.2.1 (\"SRD 5.2.1\") by "
    "Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is "
    "licensed under the Creative Commons Attribution 4.0 International License, available at "
    "https://creativecommons.org/licenses/by/4.0/legalcode.");

} // namespace

Library::Library(const QString &path, QObject *parent)
    : QObject(parent)
    , m_path(path)
    , m_connection(QStringLiteral("arcane-library-%1").arg(newId()))
{
    QDir().mkpath(QFileInfo(path).absolutePath());
    QSqlDatabase db = QSqlDatabase::addDatabase(QStringLiteral("QSQLITE"), m_connection);
    db.setDatabaseName(path);
    if (!db.open()) {
        fail(QStringLiteral("Couldn't open the library at %1: %2").arg(path, db.lastError().text()));
        return;
    }
    {
        // PRAGMAs return rows; finish() releases them so later transactions can commit.
        QSqlQuery pragma(db);
        pragma.exec(QStringLiteral("PRAGMA foreign_keys = ON"));
        pragma.finish();
        pragma.exec(QStringLiteral("PRAGMA journal_mode = WAL"));
        pragma.finish();
    }

    if (!migrate())
        return;
    ensureAuthor();
    registerBuiltinPacks();
    m_ready = true;
}

Library::~Library()
{
    {
        QSqlDatabase db = QSqlDatabase::database(m_connection, false);
        if (db.isOpen())
            db.close();
    }
    QSqlDatabase::removeDatabase(m_connection);
}

Library *Library::instance()
{
    static Library *library = new Library(defaultDatabasePath());
    return library;
}

Library *Library::create(QQmlEngine *, QJSEngine *)
{
    Library *lib = instance();
    QJSEngine::setObjectOwnership(lib, QJSEngine::CppOwnership);
    return lib;
}

QString Library::defaultDatabasePath()
{
    QString dir = qEnvironmentVariable("ARCANE_DATA_DIR");
    if (dir.isEmpty())
        dir = QStandardPaths::writableLocation(QStandardPaths::AppDataLocation);
    return QDir(dir).filePath(QStringLiteral("library.sqlite"));
}

QString Library::nowUtc()
{
    return QDateTime::currentDateTimeUtc().toString(Qt::ISODateWithMs);
}

bool Library::fail(const QString &message) const
{
    qCWarning(lcLibrary).noquote() << message;
    m_lastError = message;
    emit const_cast<Library *>(this)->errorOccurred(message);
    return false;
}

bool Library::migrate()
{
    QSqlDatabase db = QSqlDatabase::database(m_connection);
    int current = 0;
    {
        QSqlQuery q(db);
        q.exec(QStringLiteral("PRAGMA user_version"));
        current = q.next() ? q.value(0).toInt() : 0;
        q.finish();
    }

    const QDir dir(QStringLiteral(":/arcane/storage/migrations"));
    const QStringList files = dir.entryList({QStringLiteral("*.sql")}, QDir::Files, QDir::Name);
    if (files.isEmpty())
        return fail(QStringLiteral("No storage migrations were built into the app"));

    for (const QString &file : files) {
        const int number = file.section(u'_', 0, 0).toInt();
        if (number <= current)
            continue;
        QFile f(dir.filePath(file));
        if (!f.open(QIODevice::ReadOnly))
            return fail(QStringLiteral("Couldn't read migration %1").arg(file));
        const QStringList statements = splitSql(QString::fromUtf8(f.readAll()));

        if (!db.transaction())
            return fail(db.lastError().text());
        for (const QString &stmt : statements) {
            QSqlQuery s(db);
            if (!s.exec(stmt)) {
                const QString error = s.lastError().text();
                s.finish();
                db.rollback();
                return fail(QStringLiteral("Migration %1 failed: %2").arg(file, error));
            }
            s.finish();
        }
        {
            QSqlQuery v(db);
            v.exec(QStringLiteral("PRAGMA user_version = %1").arg(number));
            v.finish();
        }
        if (!db.commit())
            return fail(db.lastError().text());
        qCInfo(lcLibrary) << "Applied migration" << file;
    }
    return true;
}

void Library::ensureAuthor()
{
    const QVariantMap author = setting(QStringLiteral("author")).toMap();
    m_authorId = author.value(QStringLiteral("id")).toString();
    m_authorName = author.value(QStringLiteral("name")).toString();
    if (m_authorId.isEmpty()) {
        m_authorId = newId();
        setSetting(QStringLiteral("author"),
                   QVariantMap{{QStringLiteral("id"), m_authorId}, {QStringLiteral("name"), m_authorName}});
    }
}

void Library::setAuthorName(const QString &name)
{
    const QString trimmed = name.trimmed().left(100);
    if (trimmed == m_authorName)
        return;
    m_authorName = trimmed;
    setSetting(QStringLiteral("author"),
               QVariantMap{{QStringLiteral("id"), m_authorId}, {QStringLiteral("name"), m_authorName}});
    emit authorNameChanged();
}

void Library::registerBuiltinPacks()
{
    // Built-in packs ship inside the app; their content stays in resources, so the row holds
    // only the manifest (for licences, dependencies and imports).
    struct Builtin
    {
        QString id, system, name, version, license, attribution;
        int revision;
    };
    const QList<Builtin> builtins{
        {QStringLiteral("srd-5.2"), QStringLiteral("dnd-5.2"),
         QStringLiteral("System Reference Document 5.2.1"), QStringLiteral("5.2.1"),
         QStringLiteral("CC-BY-4.0"), kSrdAttribution, 1},
    };
    QSqlDatabase db = QSqlDatabase::database(m_connection);
    for (const Builtin &b : builtins) {
        const QVariantMap existing = pack(b.id, true);
        if (!existing.isEmpty() && existing.value(QStringLiteral("revision")).toInt() >= b.revision)
            continue;
        const QString now = nowUtc();
        const QVariantMap manifest{
            {QStringLiteral("format"), 1},
            {QStringLiteral("kind"), QStringLiteral("pack")},
            {QStringLiteral("system"), b.system},
            {QStringLiteral("id"), b.id},
            {QStringLiteral("name"), b.name},
            {QStringLiteral("version"), b.version},
            {QStringLiteral("revision"), b.revision},
            {QStringLiteral("author"), QVariantMap{{QStringLiteral("id"), kBuiltinAuthor},
                                                   {QStringLiteral("name"), QStringLiteral("Arcane Arsenal")}}},
            {QStringLiteral("license"), b.license},
            {QStringLiteral("attribution"), b.attribution},
        };
        putPack({
            {QStringLiteral("id"), b.id},
            {QStringLiteral("system"), b.system},
            {QStringLiteral("kind"), QStringLiteral("pack")},
            {QStringLiteral("name"), b.name},
            {QStringLiteral("version"), b.version},
            {QStringLiteral("owner_id"), kBuiltinAuthor},
            {QStringLiteral("owner_name"), QStringLiteral("Arcane Arsenal")},
            {QStringLiteral("revision"), b.revision},
            {QStringLiteral("license"), b.license},
            {QStringLiteral("attribution"), b.attribution},
            {QStringLiteral("manifest"), manifest},
            {QStringLiteral("content"), QVariantMap{}},
            {QStringLiteral("builtin"), true},
            {QStringLiteral("origin"), QVariantMap{{QStringLiteral("kind"), QStringLiteral("builtin")}}},
            {QStringLiteral("created_at"), existing.value(QStringLiteral("created_at"), now)},
            {QStringLiteral("updated_at"), now},
        });
    }
}

QVariant Library::setting(const QString &key, const QVariant &fallback) const
{
    QSqlQuery q(QSqlDatabase::database(m_connection));
    q.prepare(QStringLiteral("SELECT value FROM settings WHERE key = ?"));
    q.addBindValue(key);
    if (!q.exec() || !q.next())
        return fallback;
    return fromJsonText(q.value(0).toString());
}

bool Library::setSetting(const QString &key, const QVariant &value)
{
    QSqlQuery q(QSqlDatabase::database(m_connection));
    q.prepare(QStringLiteral("INSERT INTO settings (key, value) VALUES (?, ?) "
                             "ON CONFLICT (key) DO UPDATE SET value = excluded.value"));
    q.addBindValue(key);
    q.addBindValue(toJsonText(value));
    if (!q.exec())
        return fail(q.lastError().text());
    return true;
}

QVariantList Library::characters(const QString &system) const
{
    QSqlQuery q(QSqlDatabase::database(m_connection));
    q.prepare(QStringLiteral("SELECT * FROM characters WHERE system = ? AND deleted_at IS NULL "
                             "ORDER BY updated_at DESC"));
    q.addBindValue(system);
    QVariantList out;
    if (!q.exec()) {
        fail(q.lastError().text());
        return out;
    }
    while (q.next())
        out << rowToMap(q);
    return out;
}

QVariantMap Library::character(const QString &id, bool includeDeleted) const
{
    QSqlQuery q(QSqlDatabase::database(m_connection));
    q.prepare(includeDeleted ? QStringLiteral("SELECT * FROM characters WHERE id = ?")
                             : QStringLiteral("SELECT * FROM characters WHERE id = ? AND deleted_at IS NULL"));
    q.addBindValue(id);
    if (!q.exec() || !q.next())
        return {};
    return rowToMap(q);
}

bool Library::isMine(const QVariantMap &record) const
{
    return record.value(QStringLiteral("owner_id")).toString() == m_authorId;
}

QVariantMap Library::saveCharacter(const QVariantMap &input)
{
    const QString name = input.value(QStringLiteral("name")).toString().trimmed();
    if (name.isEmpty()) {
        fail(tr("A character needs a name."));
        return {};
    }
    const QString system = input.value(QStringLiteral("system")).toString();
    if (system.isEmpty()) {
        fail(tr("A character needs a game."));
        return {};
    }

    QVariantMap record = input;
    record.insert(QStringLiteral("name"), name);
    const QString now = nowUtc();
    const QString id = input.value(QStringLiteral("id")).toString();

    if (id.isEmpty()) {
        record.insert(QStringLiteral("id"), newId());
        record.insert(QStringLiteral("owner_id"), m_authorId);
        record.insert(QStringLiteral("owner_name"), m_authorName);
        record.insert(QStringLiteral("revision"), 1);
        record.insert(QStringLiteral("origin"), QVariantMap{{QStringLiteral("kind"), QStringLiteral("local")}});
        record.insert(QStringLiteral("created_at"), now);
    } else {
        const QVariantMap existing = character(id);
        if (existing.isEmpty()) {
            fail(tr("That character no longer exists."));
            return {};
        }
        if (!isMine(existing)) {
            fail(tr("This character belongs to %1. Make a copy to edit it.")
                     .arg(existing.value(QStringLiteral("owner_name")).toString().isEmpty()
                              ? tr("someone else")
                              : existing.value(QStringLiteral("owner_name")).toString()));
            return {};
        }
        // Ownership, identity and history come from the stored row, never from the caller.
        for (const char *key : {"owner_id", "owner_name", "origin", "created_at", "system"})
            record.insert(QLatin1String(key), existing.value(QLatin1String(key)));
        record.insert(QStringLiteral("owner_name"), m_authorName);
        record.insert(QStringLiteral("revision"), existing.value(QStringLiteral("revision")).toLongLong() + 1);
    }
    record.insert(QStringLiteral("updated_at"), now);
    record.remove(QStringLiteral("deleted_at"));

    if (!putCharacter(record))
        return {};
    emit charactersChanged();
    return character(record.value(QStringLiteral("id")).toString());
}

QVariantMap Library::duplicateCharacter(const QString &id)
{
    QVariantMap source = character(id);
    if (source.isEmpty()) {
        fail(tr("That character no longer exists."));
        return {};
    }
    const QString now = nowUtc();
    QVariantMap copy = source;
    copy.insert(QStringLiteral("id"), newId());
    copy.insert(QStringLiteral("name"), tr("%1 (copy)").arg(source.value(QStringLiteral("name")).toString()).left(200));
    copy.insert(QStringLiteral("owner_id"), m_authorId);
    copy.insert(QStringLiteral("owner_name"), m_authorName);
    copy.insert(QStringLiteral("revision"), 1);
    copy.insert(QStringLiteral("origin"),
                QVariantMap{{QStringLiteral("kind"), QStringLiteral("copy")},
                            {QStringLiteral("of"), id},
                            {QStringLiteral("author"), source.value(QStringLiteral("owner_name"))}});
    copy.insert(QStringLiteral("created_at"), now);
    copy.insert(QStringLiteral("updated_at"), now);
    if (!putCharacter(copy))
        return {};
    emit charactersChanged();
    return character(copy.value(QStringLiteral("id")).toString());
}

bool Library::deleteCharacter(const QString &id)
{
    const QVariantMap existing = character(id);
    if (existing.isEmpty())
        return fail(tr("That character no longer exists."));
    QSqlQuery q(QSqlDatabase::database(m_connection));
    q.prepare(QStringLiteral("UPDATE characters SET deleted_at = ?, updated_at = ?, "
                             "revision = revision + 1 WHERE id = ?"));
    const QString now = nowUtc();
    q.addBindValue(now);
    q.addBindValue(now);
    q.addBindValue(id);
    if (!q.exec())
        return fail(q.lastError().text());
    emit charactersChanged();
    return true;
}

bool Library::putCharacter(const QVariantMap &r)
{
    QSqlQuery q(QSqlDatabase::database(m_connection));
    q.prepare(QStringLiteral(
        "INSERT INTO characters (id, system, name, owner_id, owner_name, revision, build, state, "
        "packs, origin, created_at, updated_at, deleted_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT (id) DO UPDATE SET system = excluded.system, name = excluded.name, "
        "owner_id = excluded.owner_id, owner_name = excluded.owner_name, "
        "revision = excluded.revision, build = excluded.build, state = excluded.state, "
        "packs = excluded.packs, origin = excluded.origin, created_at = excluded.created_at, "
        "updated_at = excluded.updated_at, deleted_at = excluded.deleted_at"));
    q.addBindValue(r.value(QStringLiteral("id")).toString());
    q.addBindValue(r.value(QStringLiteral("system")).toString());
    q.addBindValue(r.value(QStringLiteral("name")).toString());
    q.addBindValue(r.value(QStringLiteral("owner_id")).toString());
    q.addBindValue(r.value(QStringLiteral("owner_name")).toString());
    q.addBindValue(r.value(QStringLiteral("revision"), 1).toLongLong());
    q.addBindValue(toJsonText(r.value(QStringLiteral("build"), QVariantMap{})));
    q.addBindValue(toJsonText(r.value(QStringLiteral("state"), QVariantMap{})));
    q.addBindValue(toJsonText(r.value(QStringLiteral("packs"), QVariantList{})));
    q.addBindValue(toJsonText(r.value(QStringLiteral("origin"),
                                      QVariantMap{{QStringLiteral("kind"), QStringLiteral("local")}})));
    q.addBindValue(r.value(QStringLiteral("created_at")).toString());
    q.addBindValue(r.value(QStringLiteral("updated_at")).toString());
    const QVariant deleted = r.value(QStringLiteral("deleted_at"));
    q.addBindValue(deleted.isNull() || deleted.toString().isEmpty() ? QVariant(QMetaType::fromType<QString>())
                                                                    : QVariant(deleted.toString()));
    if (!q.exec())
        return fail(tr("Couldn't save: %1").arg(q.lastError().text()));
    return true;
}

QVariantList Library::packs(const QString &system) const
{
    QSqlQuery q(QSqlDatabase::database(m_connection));
    if (system.isEmpty()) {
        q.prepare(QStringLiteral("SELECT * FROM packs WHERE deleted_at IS NULL ORDER BY builtin DESC, name"));
    } else {
        q.prepare(QStringLiteral("SELECT * FROM packs WHERE system = ? AND deleted_at IS NULL "
                                 "ORDER BY builtin DESC, name"));
        q.addBindValue(system);
    }
    QVariantList out;
    if (!q.exec()) {
        fail(q.lastError().text());
        return out;
    }
    while (q.next())
        out << rowToMap(q);
    return out;
}

QVariantMap Library::pack(const QString &id, bool includeDeleted) const
{
    QSqlQuery q(QSqlDatabase::database(m_connection));
    q.prepare(includeDeleted ? QStringLiteral("SELECT * FROM packs WHERE id = ?")
                             : QStringLiteral("SELECT * FROM packs WHERE id = ? AND deleted_at IS NULL"));
    q.addBindValue(id);
    if (!q.exec() || !q.next())
        return {};
    return rowToMap(q);
}

bool Library::putPack(const QVariantMap &r)
{
    QSqlQuery q(QSqlDatabase::database(m_connection));
    q.prepare(QStringLiteral(
        "INSERT INTO packs (id, system, kind, name, version, owner_id, owner_name, revision, "
        "license, attribution, manifest, content, builtin, origin, created_at, updated_at, deleted_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT (id) DO UPDATE SET system = excluded.system, kind = excluded.kind, "
        "name = excluded.name, version = excluded.version, owner_id = excluded.owner_id, "
        "owner_name = excluded.owner_name, revision = excluded.revision, license = excluded.license, "
        "attribution = excluded.attribution, manifest = excluded.manifest, content = excluded.content, "
        "builtin = excluded.builtin, origin = excluded.origin, created_at = excluded.created_at, "
        "updated_at = excluded.updated_at, deleted_at = excluded.deleted_at"));
    q.addBindValue(r.value(QStringLiteral("id")).toString());
    q.addBindValue(r.value(QStringLiteral("system")).toString());
    q.addBindValue(r.value(QStringLiteral("kind"), QStringLiteral("pack")).toString());
    q.addBindValue(r.value(QStringLiteral("name")).toString());
    q.addBindValue(r.value(QStringLiteral("version")).toString());
    q.addBindValue(r.value(QStringLiteral("owner_id")).toString());
    q.addBindValue(r.value(QStringLiteral("owner_name")).toString());
    q.addBindValue(r.value(QStringLiteral("revision"), 1).toLongLong());
    q.addBindValue(r.value(QStringLiteral("license")).toString());
    q.addBindValue(r.value(QStringLiteral("attribution")).toString());
    q.addBindValue(toJsonText(r.value(QStringLiteral("manifest"), QVariantMap{})));
    q.addBindValue(toJsonText(r.value(QStringLiteral("content"), QVariantMap{})));
    q.addBindValue(r.value(QStringLiteral("builtin")).toBool() ? 1 : 0);
    q.addBindValue(toJsonText(r.value(QStringLiteral("origin"),
                                      QVariantMap{{QStringLiteral("kind"), QStringLiteral("local")}})));
    q.addBindValue(r.value(QStringLiteral("created_at")).toString());
    q.addBindValue(r.value(QStringLiteral("updated_at")).toString());
    const QVariant deleted = r.value(QStringLiteral("deleted_at"));
    q.addBindValue(deleted.isNull() || deleted.toString().isEmpty() ? QVariant(QMetaType::fromType<QString>())
                                                                    : QVariant(deleted.toString()));
    if (!q.exec())
        return fail(tr("Couldn't save the pack: %1").arg(q.lastError().text()));
    emit packsChanged();
    return true;
}
