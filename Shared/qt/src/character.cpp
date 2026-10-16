#include "character.h"
#include "rules.h"

#include <algorithm>

Character::Character(QObject *parent)
    : QObject(parent)
{
}

void Character::setLevel(int level)
{
    level = std::clamp(level, 1, 20);
    if (level == m_level)
        return;
    m_level = level;
    emit levelChanged();
}

int Character::proficiencyBonus() const
{
    return arcane::rules::proficiencyBonus(m_level);
}

void Character::reset()
{
    loadFromMap({});
}

void Character::loadFromMap(const QVariantMap &row)
{
    const QVariantMap scores = row.value(QStringLiteral("ability_scores")).toMap();
    auto score = [&scores](const char *key) { return scores.value(QLatin1String(key), 10).toInt(); };

    m_characterId = row.value(QStringLiteral("id")).toString();
    m_name = row.value(QStringLiteral("name")).toString();
    m_level = std::clamp(row.value(QStringLiteral("level"), 1).toInt(), 1, 20);
    m_classId = row.value(QStringLiteral("class_id")).toString();
    m_speciesId = row.value(QStringLiteral("species_id")).toString();
    m_backgroundId = row.value(QStringLiteral("background_id")).toString();
    m_strength = score("str");
    m_dexterity = score("dex");
    m_constitution = score("con");
    m_intelligence = score("int");
    m_wisdom = score("wis");
    m_charisma = score("cha");

    emit characterIdChanged();
    emit nameChanged();
    emit levelChanged();
    emit classIdChanged();
    emit speciesIdChanged();
    emit backgroundIdChanged();
    emit abilityScoresChanged();
}

QVariantMap Character::toMap() const
{
    auto nullable = [](const QString &s) { return s.isEmpty() ? QVariant::fromValue(nullptr) : QVariant(s); };

    QVariantMap row{
        {QStringLiteral("name"), m_name},
        {QStringLiteral("edition"), QStringLiteral("srd-5.2")},
        {QStringLiteral("level"), m_level},
        {QStringLiteral("class_id"), nullable(m_classId)},
        {QStringLiteral("species_id"), nullable(m_speciesId)},
        {QStringLiteral("background_id"), nullable(m_backgroundId)},
        {QStringLiteral("ability_scores"),
         QVariantMap{
             {QStringLiteral("str"), m_strength},
             {QStringLiteral("dex"), m_dexterity},
             {QStringLiteral("con"), m_constitution},
             {QStringLiteral("int"), m_intelligence},
             {QStringLiteral("wis"), m_wisdom},
             {QStringLiteral("cha"), m_charisma},
         }},
    };
    if (!m_characterId.isEmpty())
        row.insert(QStringLiteral("id"), m_characterId);
    return row;
}
