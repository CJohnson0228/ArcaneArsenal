#include "bundles.h"
#include "library.h"

#include "arcane/platform/bundle.h"
#include "arcane/platform/import.h"

#include <QFile>
#include <QFileInfo>
#include <QJSEngine>
#include <QJsonDocument>
#include <QRegularExpression>
#include <QSaveFile>
#include <QUuid>

#include <nlohmann/json.hpp>

namespace {

constexpr qint64 kMaxBundleBytes = 300LL * 1024 * 1024;

QVariantMap failure(const QString &message)
{
    return {{QStringLiteral("ok"), false}, {QStringLiteral("error"), message}};
}

// QVariant <-> nlohmann::json through JSON text: simple, and exact for our data.
nlohmann::json toJson(const QVariant &value)
{
    const QJsonDocument doc = QJsonDocument::fromVariant(value);
    return nlohmann::json::parse(doc.toJson(QJsonDocument::Compact).toStdString());
}

QVariant fromJson(const nlohmann::json &value)
{
    return QJsonDocument::fromJson(QByteArray::fromStdString(value.dump())).toVariant();
}

QString kindLabel(arcane::BundleKind kind)
{
    switch (kind) {
    case arcane::BundleKind::Character:
        return Bundles::tr("Character");
    case arcane::BundleKind::Pack:
        return Bundles::tr("Content pack");
    case arcane::BundleKind::Game:
        return Bundles::tr("Game");
    case arcane::BundleKind::Campaign:
        return Bundles::tr("Campaign");
    case arcane::BundleKind::Adventure:
        return Bundles::tr("Adventure");
    }
    return {};
}

std::optional<arcane::Installed> installed(const QString &kindTable, const std::string &id)
{
    Library *lib = Library::instance();
    const QVariantMap row = kindTable == u"characters" ? lib->character(QString::fromStdString(id), true)
                                                       : lib->pack(QString::fromStdString(id), true);
    if (row.isEmpty())
        return std::nullopt;
    return arcane::Installed{row.value(QStringLiteral("revision")).toLongLong(),
                             row.value(QStringLiteral("owner_id")).toString().toStdString(),
                             !row.value(QStringLiteral("deleted_at")).toString().isEmpty()};
}

QByteArray readFileLimited(const QUrl &url, QString &error)
{
    QFile f(url.isLocalFile() ? url.toLocalFile() : url.toString());
    if (!f.open(QIODevice::ReadOnly)) {
        error = Bundles::tr("Couldn't open the file: %1").arg(f.errorString());
        return {};
    }
    if (f.size() > kMaxBundleBytes) {
        error = Bundles::tr("The file is too large to be an Arcane Arsenal bundle.");
        return {};
    }
    return f.readAll();
}

} // namespace

Bundles::Bundles(QObject *parent)
    : QObject(parent)
{
}

Bundles *Bundles::instance()
{
    static Bundles *bundles = new Bundles();
    return bundles;
}

Bundles *Bundles::create(QQmlEngine *, QJSEngine *)
{
    Bundles *b = instance();
    QJSEngine::setObjectOwnership(b, QJSEngine::CppOwnership);
    return b;
}

QString Bundles::suggestedFileName(const QString &characterId) const
{
    QString name = Library::instance()->character(characterId).value(QStringLiteral("name")).toString();
    static const QRegularExpression unsafe(QStringLiteral(R"([\\/:*?"<>|\x00-\x1f])"));
    name.replace(unsafe, QStringLiteral("_"));
    name = name.trimmed().left(80);
    return (name.isEmpty() ? QStringLiteral("character") : name) + QStringLiteral(".aa");
}

QVariantMap Bundles::exportCharacterBytes(const QString &characterId, QByteArray &out)
{
    const QVariantMap c = Library::instance()->character(characterId);
    if (c.isEmpty())
        return failure(tr("That character no longer exists."));

    arcane::Manifest m;
    m.kind = arcane::BundleKind::Character;
    m.system = c.value(QStringLiteral("system")).toString().toStdString();
    m.id = c.value(QStringLiteral("id")).toString().toStdString();
    m.name = c.value(QStringLiteral("name")).toString().toStdString();
    m.revision = c.value(QStringLiteral("revision")).toLongLong();
    m.author = {c.value(QStringLiteral("owner_id")).toString().toStdString(),
                c.value(QStringLiteral("owner_name")).toString().toStdString()};
    m.license = "proprietary"; // a player's character: no licence granted beyond sharing it
    m.createdAt = c.value(QStringLiteral("created_at")).toString().toStdString();
    m.updatedAt = c.value(QStringLiteral("updated_at")).toString().toStdString();
    for (const QVariant &p : c.value(QStringLiteral("packs")).toList()) {
        const QVariantMap pack = Library::instance()->pack(p.toString());
        m.dependsOn.push_back({p.toString().toStdString(),
                               pack.isEmpty() ? 1 : pack.value(QStringLiteral("revision")).toLongLong()});
    }

    const nlohmann::json content = {{"build", toJson(c.value(QStringLiteral("build"), QVariantMap{}))},
                                    {"state", toJson(c.value(QStringLiteral("state"), QVariantMap{}))},
                                    {"packs", toJson(c.value(QStringLiteral("packs"), QVariantList{}))}};
    try {
        const std::string zip = arcane::writeBundle(m, {{"content.json", content.dump(2)}});
        out = QByteArray::fromStdString(zip);
    } catch (const std::exception &e) {
        return failure(QString::fromUtf8(e.what()));
    }
    return {{QStringLiteral("ok"), true}};
}

QVariantMap Bundles::exportCharacter(const QString &characterId, const QUrl &destination)
{
    QByteArray bytes;
    QVariantMap result = exportCharacterBytes(characterId, bytes);
    if (!result.value(QStringLiteral("ok")).toBool())
        return result;
    QSaveFile f(destination.isLocalFile() ? destination.toLocalFile() : destination.toString());
    if (!f.open(QIODevice::WriteOnly) || f.write(bytes) != bytes.size() || !f.commit())
        return failure(tr("Couldn't write the file: %1").arg(f.errorString()));
    result.insert(QStringLiteral("path"), f.fileName());
    return result;
}

QVariantMap Bundles::inspect(const QUrl &file)
{
    QString error;
    const QByteArray bytes = readFileLimited(file, error);
    if (!error.isEmpty())
        return failure(error);
    return inspectBytes(bytes);
}

QVariantMap Bundles::inspectBytes(const QByteArray &bytes)
{
    arcane::Bundle bundle;
    try {
        bundle = arcane::readBundle(std::string_view(bytes.constData(), static_cast<size_t>(bytes.size())));
    } catch (const std::exception &e) {
        return failure(QString::fromUtf8(e.what()));
    }
    const arcane::Manifest &m = bundle.manifest;
    const bool supported = m.kind == arcane::BundleKind::Character || m.kind == arcane::BundleKind::Pack;
    const QString table = m.kind == arcane::BundleKind::Character ? QStringLiteral("characters")
                                                                  : QStringLiteral("packs");

    // Dependencies are always packs; the item itself lives in its own table.
    const arcane::InstalledLookup lookup = [&](const std::string &id) {
        return id == m.id ? installed(table, id) : installed(QStringLiteral("packs"), id);
    };
    const arcane::ImportPlan plan =
        arcane::analyzeImport(m, lookup, Library::instance()->authorId().toStdString());

    QVariantList missing;
    for (const auto &d : plan.missing)
        missing << QVariantMap{{QStringLiteral("id"), QString::fromStdString(d.id)},
                               {QStringLiteral("minRevision"), QVariant::fromValue(d.minRevision)}};
    QStringList notes;
    for (const auto &n : plan.notes)
        notes << QString::fromStdString(n);
    if (!supported)
        notes.prepend(tr("This version of Arcane Arsenal can't import %1 bundles yet.").arg(kindLabel(m.kind).toLower()));

    return {
        {QStringLiteral("ok"), true},
        {QStringLiteral("kind"), QString::fromStdString(arcane::toString(m.kind))},
        {QStringLiteral("kindLabel"), kindLabel(m.kind)},
        {QStringLiteral("id"), QString::fromStdString(m.id)},
        {QStringLiteral("name"), QString::fromStdString(m.name)},
        {QStringLiteral("system"), QString::fromStdString(m.system)},
        {QStringLiteral("author"), QString::fromStdString(m.author.name)},
        {QStringLiteral("revision"), QVariant::fromValue(m.revision)},
        {QStringLiteral("license"), QString::fromStdString(m.license)},
        {QStringLiteral("attribution"), QString::fromStdString(m.attribution)},
        {QStringLiteral("status"), QString::fromStdString(arcane::toString(plan.status))},
        {QStringLiteral("ownedByMe"), plan.ownedByMe},
        {QStringLiteral("canImport"), plan.canImport && supported && plan.status != arcane::ImportStatus::Same},
        {QStringLiteral("supported"), supported},
        {QStringLiteral("missing"), missing},
        {QStringLiteral("notes"), notes},
    };
}

QVariantMap Bundles::importFile(const QUrl &file)
{
    QString error;
    const QByteArray bytes = readFileLimited(file, error);
    if (!error.isEmpty())
        return failure(error);
    return importBytes(bytes, QFileInfo(file.toLocalFile()).fileName());
}

QVariantMap Bundles::importBytes(const QByteArray &bytes, const QString &fileName)
{
    const QVariantMap preview = inspectBytes(bytes);
    if (!preview.value(QStringLiteral("ok")).toBool())
        return preview;
    if (!preview.value(QStringLiteral("canImport")).toBool())
        return failure(preview.value(QStringLiteral("notes")).toStringList().value(0, tr("This bundle can't be imported.")));

    // Parsed again: inspectBytes deliberately returns only display data.
    const arcane::Bundle bundle =
        arcane::readBundle(std::string_view(bytes.constData(), static_cast<size_t>(bytes.size())));
    const arcane::Manifest &m = bundle.manifest;

    nlohmann::json content;
    try {
        content = nlohmann::json::parse(bundle.files.at("content.json"));
    } catch (const std::exception &) {
        return failure(tr("content.json isn't valid JSON."));
    }

    Library *lib = Library::instance();
    const QString status = preview.value(QStringLiteral("status")).toString();
    // Same ID by a different author: keep both by giving the import a fresh ID.
    const QString id = status == u"different-author"
                           ? QUuid::createUuid().toString(QUuid::WithoutBraces).toLower()
                           : QString::fromStdString(m.id);
    const QString now = Library::nowUtc();
    const QVariantMap origin{{QStringLiteral("kind"), QStringLiteral("file")},
                             {QStringLiteral("file"), fileName},
                             {QStringLiteral("importedAt"), now}};

    bool ok = false;
    if (m.kind == arcane::BundleKind::Character) {
        if (!content.is_object() || !content.value("build", nlohmann::json::object()).is_object())
            return failure(tr("The character data in this bundle is damaged."));
        ok = lib->putCharacter({
            {QStringLiteral("id"), id},
            {QStringLiteral("system"), QString::fromStdString(m.system)},
            {QStringLiteral("name"), QString::fromStdString(m.name)},
            {QStringLiteral("owner_id"), QString::fromStdString(m.author.id)},
            {QStringLiteral("owner_name"), QString::fromStdString(m.author.name)},
            {QStringLiteral("revision"), QVariant::fromValue(m.revision)},
            {QStringLiteral("build"), fromJson(content.value("build", nlohmann::json::object()))},
            {QStringLiteral("state"), fromJson(content.value("state", nlohmann::json::object()))},
            {QStringLiteral("packs"), fromJson(content.value("packs", nlohmann::json::array()))},
            {QStringLiteral("origin"), origin},
            {QStringLiteral("created_at"), m.createdAt.empty() ? now : QString::fromStdString(m.createdAt)},
            {QStringLiteral("updated_at"), m.updatedAt.empty() ? now : QString::fromStdString(m.updatedAt)},
        });
        if (ok)
            emit lib->charactersChanged();
    } else {
        ok = lib->putPack({
            {QStringLiteral("id"), id},
            {QStringLiteral("system"), QString::fromStdString(m.system)},
            {QStringLiteral("kind"), QString::fromStdString(arcane::toString(m.kind))},
            {QStringLiteral("name"), QString::fromStdString(m.name)},
            {QStringLiteral("version"), QString::fromStdString(m.version)},
            {QStringLiteral("owner_id"), QString::fromStdString(m.author.id)},
            {QStringLiteral("owner_name"), QString::fromStdString(m.author.name)},
            {QStringLiteral("revision"), QVariant::fromValue(m.revision)},
            {QStringLiteral("license"), QString::fromStdString(m.license)},
            {QStringLiteral("attribution"), QString::fromStdString(m.attribution)},
            {QStringLiteral("manifest"), fromJson(m.toJson())},
            {QStringLiteral("content"), fromJson(content)},
            {QStringLiteral("builtin"), false},
            {QStringLiteral("origin"), origin},
            {QStringLiteral("created_at"), m.createdAt.empty() ? now : QString::fromStdString(m.createdAt)},
            {QStringLiteral("updated_at"), m.updatedAt.empty() ? now : QString::fromStdString(m.updatedAt)},
        });
    }
    if (!ok)
        return failure(lib->lastError());
    return {{QStringLiteral("ok"), true},
            {QStringLiteral("id"), id},
            {QStringLiteral("kind"), preview.value(QStringLiteral("kind"))}};
}
