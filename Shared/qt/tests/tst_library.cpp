#include "bundles.h"
#include "character.h"
#include "library.h"
#include "networkgate.h"
#include "rules.h"

#include <QNetworkReply>
#include <QSignalSpy>
#include <QTemporaryDir>
#include <QTest>

// Library::instance() and friends are app-wide singletons, so the whole suite shares one
// database in a temporary folder (set through ARCANE_DATA_DIR before first use).
class TestLibrary : public QObject
{
    Q_OBJECT

private:
    QTemporaryDir m_dir;
    Library *lib = nullptr;

    QVariantMap newCharacter(const QString &name)
    {
        Character c;
        c.reset();
        c.setName(name);
        c.setLevel(3);
        c.setClassId(QStringLiteral("fighter"));
        c.setStrength(16);
        return lib->saveCharacter(c.toRecord());
    }

private slots:
    void initTestCase()
    {
        QVERIFY(m_dir.isValid());
        qputenv("ARCANE_DATA_DIR", m_dir.path().toUtf8());
        lib = Library::instance();
        QVERIFY2(lib->ready(), qPrintable(lib->lastError()));
    }

    void createsAuthorAndBuiltins()
    {
        QCOMPARE(lib->authorId().size(), 36);
        const QVariantMap srd = lib->pack(QStringLiteral("srd-5.2"));
        QVERIFY(!srd.isEmpty());
        QCOMPARE(srd.value(QStringLiteral("license")).toString(), QStringLiteral("CC-BY-4.0"));
        QVERIFY(srd.value(QStringLiteral("attribution")).toString().contains(QStringLiteral("SRD 5.2.1")));
        QVERIFY(srd.value(QStringLiteral("builtin")).toBool());
    }

    void reopeningKeepsTheSameAuthorAndSchema()
    {
        Library second(lib->databasePath());
        QVERIFY(second.ready());
        QCOMPARE(second.authorId(), lib->authorId());
    }

    void settingsRoundTripJson()
    {
        QVERIFY(lib->setSetting(QStringLiteral("dice"), QVariantMap{{QStringLiteral("mode"), QStringLiteral("manual")}}));
        QCOMPARE(lib->setting(QStringLiteral("dice")).toMap().value(QStringLiteral("mode")).toString(),
                 QStringLiteral("manual"));
        QVERIFY(lib->setSetting(QStringLiteral("plain"), QStringLiteral("text")));
        QCOMPARE(lib->setting(QStringLiteral("plain")).toString(), QStringLiteral("text"));
        QCOMPARE(lib->setting(QStringLiteral("missing"), 7).toInt(), 7);
    }

    void saveCreatesThenIncrementsRevision()
    {
        lib->setAuthorName(QStringLiteral("Chris"));
        const QVariantMap saved = newCharacter(QStringLiteral("Thorin"));
        QVERIFY2(!saved.isEmpty(), qPrintable(lib->lastError()));
        QCOMPARE(saved.value(QStringLiteral("revision")).toInt(), 1);
        QCOMPARE(saved.value(QStringLiteral("owner_id")).toString(), lib->authorId());
        QCOMPARE(saved.value(QStringLiteral("build")).toMap().value(QStringLiteral("level")).toInt(), 3);

        Character c;
        c.loadFromRecord(saved);
        QVERIFY(!c.readOnly());
        QVERIFY(!c.dirty());
        c.setLevel(4);
        QVERIFY(c.dirty());
        const QVariantMap updated = lib->saveCharacter(c.toRecord());
        QCOMPARE(updated.value(QStringLiteral("revision")).toInt(), 2);
        QCOMPARE(updated.value(QStringLiteral("build")).toMap().value(QStringLiteral("level")).toInt(), 4);
        QCOMPARE(updated.value(QStringLiteral("created_at")), saved.value(QStringLiteral("created_at")));
    }

    void unknownBuildKeysSurviveAnEdit()
    {
        QVariantMap record = newCharacter(QStringLiteral("Keeper"));
        QVariantMap build = record.value(QStringLiteral("build")).toMap();
        build.insert(QStringLiteral("fromTheFuture"), QStringLiteral("keep me"));
        record.insert(QStringLiteral("build"), build);
        record = lib->saveCharacter(record);

        Character c;
        c.loadFromRecord(record);
        c.setLevel(5);
        const QVariantMap after = lib->saveCharacter(c.toRecord());
        QCOMPARE(after.value(QStringLiteral("build")).toMap().value(QStringLiteral("fromTheFuture")).toString(),
                 QStringLiteral("keep me"));
    }

    void emptyNamesAreRefused()
    {
        QVariantMap r = newCharacter(QStringLiteral("x"));
        r.insert(QStringLiteral("name"), QStringLiteral("   "));
        QVERIFY(lib->saveCharacter(r).isEmpty());
        QVERIFY(lib->lastError().contains(QStringLiteral("name")));
    }

    void deleteLeavesATombstone()
    {
        const QString id = newCharacter(QStringLiteral("Doomed")).value(QStringLiteral("id")).toString();
        QVERIFY(lib->deleteCharacter(id));
        QVERIFY(lib->character(id).isEmpty());
        const QVariantMap tomb = lib->character(id, true);
        QVERIFY(!tomb.value(QStringLiteral("deleted_at")).toString().isEmpty());
        QCOMPARE(tomb.value(QStringLiteral("revision")).toInt(), 2);
        for (const QVariant &row : lib->characters(QStringLiteral("dnd-5.2")))
            QVERIFY(row.toMap().value(QStringLiteral("id")).toString() != id);
    }

    void exportImportRoundTripAndSnapshots()
    {
        const QVariantMap mine = newCharacter(QStringLiteral("Shared Hero"));
        const QString id = mine.value(QStringLiteral("id")).toString();

        QByteArray bytes;
        const QVariantMap exported = Bundles::instance()->exportCharacterBytes(id, bytes);
        QVERIFY2(exported.value(QStringLiteral("ok")).toBool(), qPrintable(exported.value(QStringLiteral("error")).toString()));

        // Re-importing my own current version: nothing to do.
        QVariantMap preview = Bundles::instance()->inspectBytes(bytes);
        QVERIFY(preview.value(QStringLiteral("ok")).toBool());
        QCOMPARE(preview.value(QStringLiteral("status")).toString(), QStringLiteral("same"));
        QVERIFY(!preview.value(QStringLiteral("canImport")).toBool());
        QCOMPARE(preview.value(QStringLiteral("kindLabel")).toString(), QStringLiteral("Character"));

        // Simulate the same file arriving on a friend's device: different author ID.
        lib->deleteCharacter(id); // tombstone, revision 2
        QVariantMap stranger = lib->character(id, true);
        stranger.insert(QStringLiteral("owner_id"), QStringLiteral("friend-author"));
        stranger.insert(QStringLiteral("owner_name"), QStringLiteral("Sam"));
        stranger.insert(QStringLiteral("deleted_at"), QVariant());
        QVERIFY(lib->putCharacter(stranger));

        preview = Bundles::instance()->inspectBytes(bytes);
        QCOMPARE(preview.value(QStringLiteral("status")).toString(), QStringLiteral("different-author"));
        const QVariantMap imported = Bundles::instance()->importBytes(bytes, QStringLiteral("hero.aa"));
        QVERIFY2(imported.value(QStringLiteral("ok")).toBool(), qPrintable(imported.value(QStringLiteral("error")).toString()));
        const QString newId = imported.value(QStringLiteral("id")).toString();
        QVERIFY(newId != id); // kept both

        const QVariantMap copy = lib->character(newId);
        QCOMPARE(copy.value(QStringLiteral("name")).toString(), QStringLiteral("Shared Hero"));
        QCOMPARE(copy.value(QStringLiteral("origin")).toMap().value(QStringLiteral("kind")).toString(), QStringLiteral("file"));
        QCOMPARE(copy.value(QStringLiteral("build")).toMap().value(QStringLiteral("classId")).toString(), QStringLiteral("fighter"));

        // The stranger's row is a snapshot: read-only, but it can be duplicated.
        Character snapshot;
        snapshot.loadFromRecord(lib->character(id));
        QVERIFY(snapshot.readOnly());
        QVERIFY(lib->saveCharacter(snapshot.toRecord()).isEmpty());
        QVERIFY(lib->lastError().contains(QStringLiteral("Sam")));
        const QVariantMap dup = lib->duplicateCharacter(id);
        QCOMPARE(dup.value(QStringLiteral("owner_id")).toString(), lib->authorId());
        QCOMPARE(dup.value(QStringLiteral("origin")).toMap().value(QStringLiteral("of")).toString(), id);
    }

    void damagedFilesAreRejectedReadably()
    {
        const QVariantMap r = Bundles::instance()->inspectBytes("definitely not a zip");
        QVERIFY(!r.value(QStringLiteral("ok")).toBool());
        QVERIFY(r.value(QStringLiteral("error")).toString().contains(QStringLiteral("not a zip")));
    }

    void suggestedFileNamesAreSafe()
    {
        const QString id = newCharacter(QStringLiteral("Bad/Name: ?")).value(QStringLiteral("id")).toString();
        QCOMPARE(Bundles::instance()->suggestedFileName(id), QStringLiteral("Bad_Name_ _.aa"));
    }

    void networkGateDefaultsOfflineAndBlocks()
    {
        NetworkGate *gate = NetworkGate::instance();
        QVERIFY(gate->offline());
        QCOMPARE(gate->permission(QStringLiteral("catalog")), QStringLiteral("ask"));
        QVERIFY(!gate->mayConnect(QStringLiteral("catalog")));

        QSignalSpy blocked(gate, &NetworkGate::blocked);
        QVERIFY(gate->get(QStringLiteral("catalog"), QNetworkRequest(QUrl(QStringLiteral("https://example.com/index.json")))) == nullptr);
        QCOMPARE(blocked.count(), 1);

        // Allowing a feature is not enough while offline mode is on.
        gate->setPermission(QStringLiteral("catalog"), QStringLiteral("allow"));
        QVERIFY(!gate->mayConnect(QStringLiteral("catalog")));
        gate->setOffline(false);
        QVERIFY(gate->mayConnect(QStringLiteral("catalog")));
        QVERIFY(!gate->mayConnect(QStringLiteral("hub")));

        // Settings persist.
        QCOMPARE(lib->setting(QStringLiteral("network")).toMap().value(QStringLiteral("catalog")).toString(),
                 QStringLiteral("allow"));
        gate->setOffline(true);
        gate->setPermission(QStringLiteral("catalog"), QStringLiteral("ask"));
    }

    void rulesLoadTheBuiltInSrdPack()
    {
        Rules rules;
        const QVariantMap barbarian = rules.lookup(QStringLiteral("classes"), QStringLiteral("srd:class/barbarian"));
        QCOMPARE(barbarian.value(QStringLiteral("hitDie")).toInt(), 12);
        QCOMPARE(rules.lookup(QStringLiteral("species"), QStringLiteral("srd:species/goliath")).value(QStringLiteral("speed")).toInt(), 35);
        QVERIFY(!rules.lookup(QStringLiteral("backgrounds"), QStringLiteral("srd:background/sage")).isEmpty());
        // Fighter 5 with CON 14: 10 + 2, then 4 × (6 + 2).
        QCOMPARE(rules.maxHitPoints(QStringLiteral("srd:class/fighter"), 5, 14), 44);
    }

    void managerWithoutAFeatureNeverReachesTheNetwork()
    {
        // What QML's XMLHttpRequest/Image would use: no feature attribute, so always refused.
        NetworkGate::instance()->setOffline(false);
        GatedNetworkAccessManager nam;
        QNetworkReply *reply = nam.get(QNetworkRequest(QUrl(QStringLiteral("https://example.com/"))));
        QSignalSpy finished(reply, &QNetworkReply::finished);
        QVERIFY(finished.wait(2000) || reply->isFinished());
        QCOMPARE(reply->error(), QNetworkReply::ProtocolUnknownError);
        reply->deleteLater();
        NetworkGate::instance()->setOffline(true);
    }
};

QTEST_MAIN(TestLibrary)
#include "tst_library.moc"
