#pragma once

#include <QObject>
#include <QString>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

// The character open in the editor, as a QML-friendly object over a Library record.
//
// Until M2 replaces it with the D&D engine's builder, the D&D fields below are a provisional
// `build` shape: { level, classId, speciesId, backgroundId, abilityScores: { str … cha } }.
// Unknown build/state keys are preserved, so newer data survives an edit here.
class Character : public QObject
{
    Q_OBJECT
    QML_ELEMENT

    // Named characterId because `id` is reserved in QML object declarations.
    Q_PROPERTY(QString characterId READ characterId NOTIFY recordChanged)
    Q_PROPERTY(QString system READ system NOTIFY recordChanged)
    Q_PROPERTY(QString ownerName READ ownerName NOTIFY recordChanged)
    Q_PROPERTY(bool readOnly READ readOnly NOTIFY recordChanged)
    Q_PROPERTY(int revision READ revision NOTIFY recordChanged)
    Q_PROPERTY(bool dirty READ dirty NOTIFY dirtyChanged)

    Q_PROPERTY(QString name READ name WRITE setName NOTIFY nameChanged)
    Q_PROPERTY(int level READ level WRITE setLevel NOTIFY levelChanged)
    Q_PROPERTY(QString classId READ classId WRITE setClassId NOTIFY classIdChanged)
    Q_PROPERTY(QString speciesId READ speciesId WRITE setSpeciesId NOTIFY speciesIdChanged)
    Q_PROPERTY(QString backgroundId READ backgroundId WRITE setBackgroundId NOTIFY backgroundIdChanged)

    Q_PROPERTY(int strength READ strength WRITE setStrength NOTIFY abilityScoresChanged)
    Q_PROPERTY(int dexterity READ dexterity WRITE setDexterity NOTIFY abilityScoresChanged)
    Q_PROPERTY(int constitution READ constitution WRITE setConstitution NOTIFY abilityScoresChanged)
    Q_PROPERTY(int intelligence READ intelligence WRITE setIntelligence NOTIFY abilityScoresChanged)
    Q_PROPERTY(int wisdom READ wisdom WRITE setWisdom NOTIFY abilityScoresChanged)
    Q_PROPERTY(int charisma READ charisma WRITE setCharisma NOTIFY abilityScoresChanged)

    Q_PROPERTY(int proficiencyBonus READ proficiencyBonus NOTIFY levelChanged)

public:
    explicit Character(QObject *parent = nullptr);

    QString characterId() const { return m_record.value(QStringLiteral("id")).toString(); }
    QString system() const { return m_record.value(QStringLiteral("system")).toString(); }
    QString ownerName() const { return m_record.value(QStringLiteral("owner_name")).toString(); }
    bool readOnly() const;
    int revision() const { return m_record.value(QStringLiteral("revision")).toInt(); }
    bool dirty() const { return m_dirty; }

    QString name() const { return m_name; }
    void setName(const QString &name);
    int level() const { return m_level; }
    void setLevel(int level);
    QString classId() const { return m_classId; }
    void setClassId(const QString &id);
    QString speciesId() const { return m_speciesId; }
    void setSpeciesId(const QString &id);
    QString backgroundId() const { return m_backgroundId; }
    void setBackgroundId(const QString &id);

    int strength() const { return m_scores[0]; }
    int dexterity() const { return m_scores[1]; }
    int constitution() const { return m_scores[2]; }
    int intelligence() const { return m_scores[3]; }
    int wisdom() const { return m_scores[4]; }
    int charisma() const { return m_scores[5]; }
    void setStrength(int v) { setScore(0, v); }
    void setDexterity(int v) { setScore(1, v); }
    void setConstitution(int v) { setScore(2, v); }
    void setIntelligence(int v) { setScore(3, v); }
    void setWisdom(int v) { setScore(4, v); }
    void setCharisma(int v) { setScore(5, v); }

    int proficiencyBonus() const;

    // Starts a new, unsaved character for a game.
    Q_INVOKABLE void reset(const QString &system = QStringLiteral("dnd-5.2"));
    // Loads a Library record (see Library::character()).
    Q_INVOKABLE void loadFromRecord(const QVariantMap &record);
    // The record to pass to Library::saveCharacter().
    Q_INVOKABLE QVariantMap toRecord() const;

signals:
    void recordChanged();
    void dirtyChanged();
    void nameChanged();
    void levelChanged();
    void classIdChanged();
    void speciesIdChanged();
    void backgroundIdChanged();
    void abilityScoresChanged();

private:
    void setScore(int index, int value);
    void markDirty();

    QVariantMap m_record;
    bool m_dirty = false;
    QString m_name;
    int m_level = 1;
    QString m_classId;
    QString m_speciesId;
    QString m_backgroundId;
    int m_scores[6] = {10, 10, 10, 10, 10, 10};
};
