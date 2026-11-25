#pragma once

#include "arcane/toolkit/rational.h"

#include <functional>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace arcane {

// A formula failed to parse or evaluate. `position` is a 0-based offset into the source text,
// so editors can underline the problem.
class FormulaError : public std::runtime_error
{
public:
    FormulaError(const std::string &message, std::size_t position)
        : std::runtime_error(message), m_position(position) {}
    std::size_t position() const { return m_position; }

private:
    std::size_t m_position;
};

// What a variable resolves to. The label is what the breakdown shows ("DEX", "Barbarian level").
struct Resolved
{
    Rational value;
    std::string label;
    std::string source; // optional: ID of the feature/item that supplied it
};

// Looks up a variable by name ("dex", "level.wizard", "col.rages"). Return nullopt if unknown.
using Resolver = std::function<std::optional<Resolved>(std::string_view name)>;

// One additive part of a result, for display: "AC 16 = 10 + DEX 3 + CON 3".
struct Term
{
    std::string label;
    Rational value;
    std::string source;
};

struct Breakdown
{
    Rational total;
    std::vector<Term> terms;
};

// The shared formula language.
//
//   numbers      12, 0.5, 1/2 (division is exact; see Rational)
//   operators    + - * / and parentheses; unary minus
//   variables    [A-Za-z_][A-Za-z0-9_]* with optional dotted parts: dex, level.wizard, col.rages
//   functions    min(a, b, …), max(a, b, …), floor(x), ceil(x), round(x), abs(x)
//
// Rounding happens only where a formula says so, or once at the end through evaluateInt().
class Formula
{
public:
    // Throws FormulaError on a syntax error.
    static Formula parse(std::string_view source);

    Formula(const Formula &);
    Formula(Formula &&) noexcept;
    Formula &operator=(const Formula &);
    Formula &operator=(Formula &&) noexcept;
    ~Formula();

    const std::string &source() const { return m_source; }

    // Every variable name the formula uses, in first-use order, without duplicates. Lets
    // editors check a homebrew formula against the variables a game provides.
    std::vector<std::string> variables() const;

    // Exact value. Throws FormulaError for unknown variables or division by zero.
    Rational evaluate(const Resolver &resolve) const;

    // Exact value plus the top-level terms: "10 + dex + con" gives three terms. A term that
    // is a bare variable is labelled by the resolver; other terms use their source text.
    Breakdown explain(const Resolver &resolve) const;

    std::int64_t evaluateInt(const Resolver &resolve, Rounding rounding) const;

    struct Node;

private:
    Formula(std::string source, std::unique_ptr<Node> root);

    std::string m_source;
    std::unique_ptr<Node> m_root;
};

} // namespace arcane
