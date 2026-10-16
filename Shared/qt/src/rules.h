#pragma once

#include <QObject>
#include <QVariantList>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

namespace arcane::rules {

// SRD 5.2 formulas. Keep in sync with Web/src/rules/srd.ts.
int abilityModifier(int score);
int proficiencyBonus(int level);
// Max HP at level 1, then the fixed average (hitDie / 2 + 1) per level after.
int maxHitPoints(int hitDie, int level, int constitutionScore);

} // namespace arcane::rules

// Read-only rules data loaded from the embedded SRD JSON, exposed to QML as
// the `Rules` singleton.
class Rules : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON

    Q_PROPERTY(QString edition READ edition CONSTANT)
    Q_PROPERTY(QVariantList classes READ classes CONSTANT)
    Q_PROPERTY(QVariantList species READ species CONSTANT)
    Q_PROPERTY(QVariantList backgrounds READ backgrounds CONSTANT)

public:
    explicit Rules(QObject *parent = nullptr);

    QString edition() const { return QStringLiteral("srd-5.2"); }
    QVariantList classes() const { return m_classes; }
    QVariantList species() const { return m_species; }
    QVariantList backgrounds() const { return m_backgrounds; }

    // category: "classes" | "species" | "backgrounds". Empty map if not found.
    Q_INVOKABLE QVariantMap lookup(const QString &category, const QString &id) const;

    Q_INVOKABLE int abilityModifier(int score) const;
    Q_INVOKABLE QString formatModifier(int score) const;
    Q_INVOKABLE int proficiencyBonus(int level) const;
    Q_INVOKABLE int maxHitPoints(const QString &classId, int level, int constitutionScore) const;

private:
    QVariantList m_classes;
    QVariantList m_species;
    QVariantList m_backgrounds;
};
