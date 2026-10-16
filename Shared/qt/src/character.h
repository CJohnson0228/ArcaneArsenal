#pragma once

#include <QObject>
#include <QString>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

// The character being edited. Mirrors a row of public.characters; serialise
// with toMap() / loadFromMap() when talking to SupabaseClient.
class Character : public QObject
{
    Q_OBJECT
    QML_ELEMENT

    // Named characterId because `id` is reserved in QML object declarations.
    Q_PROPERTY(QString characterId MEMBER m_characterId NOTIFY characterIdChanged)
    Q_PROPERTY(QString name MEMBER m_name NOTIFY nameChanged)
    Q_PROPERTY(int level READ level WRITE setLevel NOTIFY levelChanged)
    Q_PROPERTY(QString classId MEMBER m_classId NOTIFY classIdChanged)
    Q_PROPERTY(QString speciesId MEMBER m_speciesId NOTIFY speciesIdChanged)
    Q_PROPERTY(QString backgroundId MEMBER m_backgroundId NOTIFY backgroundIdChanged)

    Q_PROPERTY(int strength MEMBER m_strength NOTIFY abilityScoresChanged)
    Q_PROPERTY(int dexterity MEMBER m_dexterity NOTIFY abilityScoresChanged)
    Q_PROPERTY(int constitution MEMBER m_constitution NOTIFY abilityScoresChanged)
    Q_PROPERTY(int intelligence MEMBER m_intelligence NOTIFY abilityScoresChanged)
    Q_PROPERTY(int wisdom MEMBER m_wisdom NOTIFY abilityScoresChanged)
    Q_PROPERTY(int charisma MEMBER m_charisma NOTIFY abilityScoresChanged)

    Q_PROPERTY(int proficiencyBonus READ proficiencyBonus NOTIFY levelChanged)

public:
    explicit Character(QObject *parent = nullptr);

    int level() const { return m_level; }
    void setLevel(int level);
    int proficiencyBonus() const;

    Q_INVOKABLE void reset();
    Q_INVOKABLE void loadFromMap(const QVariantMap &row);
    Q_INVOKABLE QVariantMap toMap() const;

signals:
    void characterIdChanged();
    void nameChanged();
    void levelChanged();
    void classIdChanged();
    void speciesIdChanged();
    void backgroundIdChanged();
    void abilityScoresChanged();

private:
    QString m_characterId;
    QString m_name;
    int m_level = 1;
    QString m_classId;
    QString m_speciesId;
    QString m_backgroundId;
    int m_strength = 10;
    int m_dexterity = 10;
    int m_constitution = 10;
    int m_intelligence = 10;
    int m_wisdom = 10;
    int m_charisma = 10;
};
