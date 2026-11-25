#pragma once

#include "arcane/toolkit/formula.h"
#include "arcane/toolkit/rational.h"

#include <cstdint>
#include <functional>
#include <string>
#include <string_view>
#include <vector>

namespace arcane {

// Rolls one die with `sides` faces and returns 1..sides. Clients supply their own so the
// animated roller can show the same values, and tests can be deterministic.
using DieRoller = std::function<int(int sides)>;

// A good default: std::mt19937 seeded from std::random_device (crypto.getRandomValues in WASM).
DieRoller defaultDieRoller();

// Dice notation shared by every game:
//
//   2d6, d20, 1d100, d% (= d100), 4d6kh3 (keep highest 3), 2d20kl1 (keep lowest 1)
//   terms joined by + or -: 1d8 + 3, 2d6 + 1d4 - 1, -1d4 (BRP's negative damage modifier)
//   variables and whole numbers as terms: 1d8 + str (resolved like formula variables)
class DiceExpression
{
public:
    struct Dice
    {
        int count = 1;
        int sides = 6;
        int keepHighest = 0; // 0 = keep all
        int keepLowest = 0;
    };

    struct Part
    {
        enum class Kind { Dice, Number, Variable };
        Kind kind = Kind::Number;
        bool negative = false;
        Dice dice;
        std::int64_t number = 0;
        std::string variable;
    };

    // Throws FormulaError on bad notation.
    static DiceExpression parse(std::string_view notation);

    const std::string &source() const { return m_source; }
    const std::vector<Part> &parts() const { return m_parts; }

    // Normalised text: "2d6 + 1d4 - 1"
    std::string toString() const;

    // Range and average, with variables resolved. Average is exact (1d6 → 7/2).
    std::int64_t minimum(const Resolver &resolve = {}) const;
    std::int64_t maximum(const Resolver &resolve = {}) const;
    Rational average(const Resolver &resolve = {}) const;

    struct PartResult
    {
        std::string label;          // "2d6", "STR", "3"
        std::vector<int> rolls;     // every die rolled, in order (empty for non-dice parts)
        std::vector<bool> kept;     // parallel to rolls
        std::int64_t subtotal = 0;  // signed contribution to the total
    };

    struct Result
    {
        std::int64_t total = 0;
        std::vector<PartResult> parts;
    };

    Result roll(const DieRoller &roller, const Resolver &resolve = {}) const;

private:
    std::string m_source;
    std::vector<Part> m_parts;
};

} // namespace arcane
