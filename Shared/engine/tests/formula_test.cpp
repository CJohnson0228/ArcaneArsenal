#include <doctest/doctest.h>

#include "arcane/toolkit/formula.h"

#include <map>
#include <string>

using namespace arcane;

namespace {

Resolver vars(std::map<std::string, std::pair<Rational, std::string>> values)
{
    return [values = std::move(values)](std::string_view name) -> std::optional<Resolved> {
        const auto it = values.find(std::string(name));
        if (it == values.end())
            return std::nullopt;
        return Resolved{it->second.first, it->second.second, "src:" + it->first};
    };
}

} // namespace

TEST_CASE("breakdown lists the top-level terms with resolver labels")
{
    const auto f = Formula::parse("10 + dex + con");
    const auto b = f.explain(vars({{"dex", {3, "DEX"}}, {"con", {3, "CON"}}}));
    CHECK(b.total == Rational(16));
    REQUIRE(b.terms.size() == 3);
    CHECK(b.terms[0].label == "10");
    CHECK(b.terms[1].label == "DEX");
    CHECK(b.terms[1].source == "src:dex");
    CHECK(b.terms[2].value == Rational(3));
}

TEST_CASE("subtracted terms are negative and compound terms use their source text")
{
    const auto f = Formula::parse("pb * 2 - (str)");
    const auto b = f.explain(vars({{"pb", {3, "Proficiency"}}, {"str", {1, "STR"}}}));
    CHECK(b.total == Rational(5));
    REQUIRE(b.terms.size() == 2);
    CHECK(b.terms[0].label == "pb * 2");
    CHECK(b.terms[1].value == Rational(-1));
}

TEST_CASE("variables are listed once, in order")
{
    const auto f = Formula::parse("max(dex, str) + dex + level.wizard");
    CHECK(f.variables() == std::vector<std::string>{"dex", "str", "level.wizard"});
}

TEST_CASE("errors carry a position")
{
    try {
        Formula::parse("1 + * 2");
        FAIL("expected a parse error");
    } catch (const FormulaError &e) {
        CHECK(e.position() == 4);
    }
}

TEST_CASE("hostile input is rejected rather than crashing")
{
    CHECK_THROWS_AS(Formula::parse(std::string(5000, '1')), FormulaError);
    CHECK_THROWS_AS(Formula::parse(std::string(200, '(') + "1" + std::string(200, ')')), FormulaError);
    CHECK_THROWS_AS(Formula::parse("9999999999999999"), FormulaError);
}

TEST_CASE("formulas copy")
{
    const auto a = Formula::parse("1 + 2");
    const Formula b = a; // NOLINT(performance-unnecessary-copy-initialization)
    CHECK(b.evaluate({}) == Rational(3));
    CHECK(b.source() == "1 + 2");
}
