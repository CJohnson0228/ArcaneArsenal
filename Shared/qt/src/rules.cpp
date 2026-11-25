#include "rules.h"

#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QLoggingCategory>

#include <algorithm>
#include <cmath>

Q_LOGGING_CATEGORY(lcRules, "arcane.rules")

namespace arcane::rules {

int abilityModifier(int score)
{
    return static_cast<int>(std::floor((score - 10) / 2.0));
}

int proficiencyBonus(int level)
{
    return 2 + (std::clamp(level, 1, 20) - 1) / 4;
}

int maxHitPoints(int hitDie, int level, int constitutionScore)
{
    const int con = abilityModifier(constitutionScore);
    const int levels = std::clamp(level, 1, 20);
    const int firstLevel = std::max(1, hitDie + con);
    const int perLevel = std::max(1, hitDie / 2 + 1 + con);
    return firstLevel + (levels - 1) * perLevel;
}

} // namespace arcane::rules

namespace {

QVariantList loadList(const QString &name)
{
    QFile file(QStringLiteral(":/arcane/packs/srd-5.2/%1.json").arg(name));
    if (!file.open(QIODevice::ReadOnly)) {
        qCWarning(lcRules) << "Missing rules data" << file.fileName();
        return {};
    }
    QJsonParseError error;
    const QJsonDocument doc = QJsonDocument::fromJson(file.readAll(), &error);
    if (error.error != QJsonParseError::NoError || !doc.isArray()) {
        qCWarning(lcRules) << "Invalid rules data" << file.fileName() << error.errorString();
        return {};
    }
    return doc.array().toVariantList();
}

} // namespace

Rules::Rules(QObject *parent)
    : QObject(parent)
    , m_classes(loadList(QStringLiteral("classes")))
    , m_species(loadList(QStringLiteral("species")))
    , m_backgrounds(loadList(QStringLiteral("backgrounds")))
{
}

QVariantMap Rules::lookup(const QString &category, const QString &id) const
{
    const QVariantList *list = nullptr;
    if (category == u"classes")
        list = &m_classes;
    else if (category == u"species")
        list = &m_species;
    else if (category == u"backgrounds")
        list = &m_backgrounds;
    if (!list || id.isEmpty())
        return {};

    for (const QVariant &entry : *list) {
        const QVariantMap map = entry.toMap();
        if (map.value(QStringLiteral("id")).toString() == id)
            return map;
    }
    return {};
}

int Rules::abilityModifier(int score) const
{
    return arcane::rules::abilityModifier(score);
}

QString Rules::formatModifier(int score) const
{
    const int mod = arcane::rules::abilityModifier(score);
    return mod >= 0 ? QStringLiteral("+%1").arg(mod) : QString::number(mod);
}

int Rules::proficiencyBonus(int level) const
{
    return arcane::rules::proficiencyBonus(level);
}

int Rules::maxHitPoints(const QString &classId, int level, int constitutionScore) const
{
    const int hitDie = lookup(QStringLiteral("classes"), classId).value(QStringLiteral("hitDie")).toInt();
    if (hitDie <= 0)
        return 0;
    return arcane::rules::maxHitPoints(hitDie, level, constitutionScore);
}
