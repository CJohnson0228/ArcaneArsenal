// Runs the shared conformance fixtures in Shared/fixtures. The web app runs the same files
// against the WebAssembly build, so both must agree.
#include <doctest/doctest.h>

#include "arcane/toolkit/dice.h"
#include "arcane/toolkit/formula.h"

#include <nlohmann/json.hpp>

#include <fstream>
#include <sstream>

using namespace arcane;

namespace {

nlohmann::json loadFixture(const std::string &name)
{
    std::ifstream in(std::string(ARCANE_FIXTURES_DIR) + "/" + name);
    REQUIRE_MESSAGE(in.good(), "missing fixture " << name);
    return nlohmann::json::parse(in);
}

Resolver resolverFor(const nlohmann::json &vars)
{
    return [vars](std::string_view name) -> std::optional<Resolved> {
        const std::string key(name);
        if (!vars.contains(key))
            return std::nullopt;
        return Resolved{vars.at(key).get<std::int64_t>(), key, {}};
    };
}

} // namespace

TEST_CASE("formula fixtures")
{
    const auto fixture = loadFixture("toolkit/formulas.json");
    for (const auto &c : fixture.at("cases")) {
        const std::string text = c.at("formula");
        CAPTURE(text);
        const auto vars = resolverFor(c.value("vars", nlohmann::json::object()));
        if (c.contains("error")) {
            CHECK_THROWS_WITH_AS(Formula::parse(text).evaluate(vars),
                                 doctest::Contains(c.at("error").get<std::string>().c_str()),
                                 FormulaError);
            continue;
        }
        const auto f = Formula::parse(text);
        CHECK(f.evaluate(vars).toString() == c.at("expect").get<std::string>());
        if (c.contains("down"))
            CHECK(f.evaluateInt(vars, Rounding::Down) == c.at("down").get<std::int64_t>());
        if (c.contains("up"))
            CHECK(f.evaluateInt(vars, Rounding::Up) == c.at("up").get<std::int64_t>());
        if (c.contains("nearest"))
            CHECK(f.evaluateInt(vars, Rounding::Nearest) == c.at("nearest").get<std::int64_t>());
    }
}

TEST_CASE("dice fixtures")
{
    const auto fixture = loadFixture("toolkit/dice.json");
    for (const auto &c : fixture.at("cases")) {
        const std::string notation = c.at("notation");
        CAPTURE(notation);
        const auto vars = resolverFor(c.value("vars", nlohmann::json::object()));
        if (c.contains("error")) {
            CHECK_THROWS_WITH_AS(DiceExpression::parse(notation),
                                 doctest::Contains(c.at("error").get<std::string>().c_str()),
                                 FormulaError);
            continue;
        }
        const auto e = DiceExpression::parse(notation);
        CHECK(e.toString() == c.at("text").get<std::string>());
        CHECK(e.minimum(vars) == c.at("min").get<std::int64_t>());
        CHECK(e.maximum(vars) == c.at("max").get<std::int64_t>());
        if (c.contains("average"))
            CHECK(e.average(vars).toString() == c.at("average").get<std::string>());
    }
}
