#pragma once

#include <QObject>
#include <QUrl>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

class QQmlEngine;
class QJSEngine;

// Export, preview and import of .aa bundles (docs/DESIGN.md §7.5), using the shared C++ core
// for the file format and import rules. Every call returns a map with "ok" and, on failure, a
// readable "error" for the UI.
class Bundles : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON

public:
    static Bundles *instance();
    static Bundles *create(QQmlEngine *, QJSEngine *);

    // A safe default file name: "Thorin.aa".
    Q_INVOKABLE QString suggestedFileName(const QString &characterId) const;

    // Writes a character to `destination` (a file URL).
    Q_INVOKABLE QVariantMap exportCharacter(const QString &characterId, const QUrl &destination);

    // Reads a bundle and describes what importing it would do, without changing anything:
    // { ok, kind, kindLabel, name, system, author, revision, license, attribution,
    //   status, ownedByMe, canImport, missing: [...], notes: [...], supported }
    Q_INVOKABLE QVariantMap inspect(const QUrl &file);

    // Imports a bundle after inspect(). Returns { ok, id, kind } or { ok: false, error }.
    Q_INVOKABLE QVariantMap importFile(const QUrl &file);

    // Same as the above for bytes already in memory (tests, and later LAN/catalog transports).
    QVariantMap inspectBytes(const QByteArray &bytes);
    QVariantMap importBytes(const QByteArray &bytes, const QString &fileName);
    QVariantMap exportCharacterBytes(const QString &characterId, QByteArray &out);

private:
    explicit Bundles(QObject *parent = nullptr);
};
