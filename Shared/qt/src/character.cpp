#include "character.h"
#include "library.h"
#include "rules.h"

#include <algorithm>
#include <array>

namespace {

const std::array<const char *, 6> kAbilityKeys{"str", "dex", "con", "int", "wis", "cha"};

} // namespace

Character::Character(QObject *parent)
    : QObject(parent)
{
    reset();
}

bool Character::readOnly() const
{
    // Unsaved characters are always the user's own.
    return !characterId().isEmpty() && !Library::instance()->isMine(m_record);
}

void Character::markDirty()
{
    if (!m_dirty) {
        m_dirty = true;
        emit dirtyChanged();
    }
}

void Character::setName(const QString &name)
{
    if (name == m_name)
        return;
    m_name = name;
    emit nameChanged();
    markDirty();
}

void Character::setLevel(int level)
{
    level = std::clamp(level, 1, 20);
    if (level == m_level)
        return;
    m_level = level;
    emit levelChanged();
    markDirty();
}

void Character::setClassId(const QString &id)
{
    if (id == m_classId)
        return;
    m_classId = id;
    emit classIdChanged();
    markDirty();
}

void Character::setSpeciesId(const QString &id)
{
    if (id == m_speciesId)
        return;
    m_speciesId = id;
    emit speciesIdChanged();
    markDirty();
}

void Character::setBackgroundId(const QString &id)
{
    if (id == m_backgroundId)
        return;
    m_backgroundId = id;
    emit backgroundIdChanged();
    markDirty();
}

void Character::setScore(int index, int value)
{
    value = std::clamp(value, 1, 30);
    if (m_scores[index] == value)
        return;
    m_scores[index] = value;
    emit abilityScoresChanged();
    markDirty();
}

int Character::proficiencyBonus() const
{
    return arcane::rules::proficiencyBonus(m_level);
}

void Character::reset(const QString &system)
{
    loadFromRecord({{QStringLiteral("system"), system},
                    {QStringLiteral("packs"), QVariantList{QStringLiteral("srd-5.2")}}});
}

void Character::loadFromRecord(const QVariantMap &record)
{
    m_record = record;
    const QVariantMap build = record.value(QStringLiteral("build")).toMap();
    const QVariantMap scores = build.value(QStringLiteral("abilityScores")).toMap();

    m_name = record.value(QStringLiteral("name")).toString();
    m_level = std::clamp(build.value(QStringLiteral("level"), 1).toInt(), 1, 20);
    m_classId = build.value(QStringLiteral("classId")).toString();
    m_speciesId = build.value(QStringLiteral("speciesId")).toString();
    m_backgroundId = build.value(QStringLiteral("backgroundId")).toString();
    for (std::size_t i = 0; i < kAbilityKeys.size(); ++i)
        m_scores[i] = std::clamp(scores.value(QLatin1String(kAbilityKeys[i]), 10).toInt(), 1, 30);

    m_dirty = false;
    emit recordChanged();
    emit dirtyChanged();
    emit nameChanged();
    emit levelChanged();
    emit classIdChanged();
    emit speciesIdChanged();
    emit backgroundIdChanged();
    emit abilityScoresChanged();
}

QVariantMap Character::toRecord() const
{
    QVariantMap record = m_record;
    QVariantMap build = m_record.value(QStringLiteral("build")).toMap();
    QVariantMap scores;
    for (std::size_t i = 0; i < kAbilityKeys.size(); ++i)
        scores.insert(QLatin1String(kAbilityKeys[i]), m_scores[i]);
    build.insert(QStringLiteral("level"), m_level);
    build.insert(QStringLiteral("classId"), m_classId);
    build.insert(QStringLiteral("speciesId"), m_speciesId);
    build.insert(QStringLiteral("backgroundId"), m_backgroundId);
    build.insert(QStringLiteral("abilityScores"), scores);
    record.insert(QStringLiteral("name"), m_name);
    record.insert(QStringLiteral("build"), build);
    if (!record.contains(QStringLiteral("state")))
        record.insert(QStringLiteral("state"), QVariantMap{});
    return record;
}
