#include <doctest/doctest.h>

#include "arcane/toolkit/dice.h"

#include <deque>

using namespace arcane;

namespace {

// Returns the given values in order.
DieRoller scripted(std::deque<int> values)
{
    return [values = std::move(values)](int) mutable {
        const int v = values.front();
        values.pop_front();
        return v;
    };
}

} // namespace

TEST_CASE("keep highest drops the lowest dice")
{
    const auto e = DiceExpression::parse("4d6kh3");
    const auto r = e.roll(scripted({2, 6, 1, 5}));
    CHECK(r.total == 13);
    REQUIRE(r.parts.size() == 1);
    CHECK(r.parts[0].rolls == std::vector<int>{2, 6, 1, 5});
    CHECK(r.parts[0].kept == std::vector<bool>{true, true, false, true});
}

TEST_CASE("keep lowest: disadvantage")
{
    const auto r = DiceExpression::parse("2d20kl1").roll(scripted({17, 4}));
    CHECK(r.total == 4);
}

TEST_CASE("modifiers, variables and negative terms")
{
    const Resolver res = [](std::string_view n) -> std::optional<Resolved> {
        if (n == "str")
            return Resolved{3, "STR", {}};
        return std::nullopt;
    };
    const auto r = DiceExpression::parse("1d8 + str - 1d4").roll(scripted({5, 2}), res);
    CHECK(r.total == 6);
    REQUIRE(r.parts.size() == 3);
    CHECK(r.parts[1].label == "STR");
    CHECK(r.parts[2].subtotal == -2);
}

TEST_CASE("the default roller stays in range")
{
    const auto roller = defaultDieRoller();
    const auto e = DiceExpression::parse("100d6");
    for (int i = 0; i < 20; ++i) {
        const auto r = e.roll(roller);
        CHECK(r.total >= 100);
        CHECK(r.total <= 600);
    }
}

TEST_CASE("a misbehaving roller is caught")
{
    CHECK_THROWS_AS(DiceExpression::parse("1d6").roll([](int) { return 7; }), FormulaError);
}

TEST_CASE("unknown variables throw")
{
    CHECK_THROWS_AS(DiceExpression::parse("1d6 + dex").maximum(), FormulaError);
}
