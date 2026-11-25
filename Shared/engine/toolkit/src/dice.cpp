#include "arcane/toolkit/dice.h"

#include <algorithm>
#include <cctype>
#include <numeric>
#include <random>

namespace arcane {

namespace {

constexpr int kMaxDiceCount = 1000;
constexpr int kMaxSides = 1000;
constexpr std::size_t kMaxParts = 64;

bool isDigit(char c) { return std::isdigit(static_cast<unsigned char>(c)) != 0; }
bool isIdentStart(char c) { return std::isalpha(static_cast<unsigned char>(c)) || c == '_'; }
bool isIdentChar(char c) { return std::isalnum(static_cast<unsigned char>(c)) || c == '_' || c == '.'; }

class DiceParser
{
public:
    explicit DiceParser(std::string_view src) : m_src(src) {}

    std::vector<DiceExpression::Part> parse()
    {
        std::vector<DiceExpression::Part> parts;
        skipSpace();
        if (atEnd())
            throw FormulaError("dice notation is empty", 0);

        bool negative = false;
        if (accept('-'))
            negative = true;
        else
            accept('+');

        for (;;) {
            skipSpace();
            auto part = parsePart();
            part.negative = negative;
            parts.push_back(std::move(part));
            if (parts.size() > kMaxParts)
                throw FormulaError("too many terms", m_pos);
            skipSpace();
            if (atEnd())
                break;
            if (accept('+'))
                negative = false;
            else if (accept('-'))
                negative = true;
            else
                throw FormulaError(std::string("unexpected '") + m_src[m_pos] + "'", m_pos);
        }
        return parts;
    }

private:
    DiceExpression::Part parsePart()
    {
        DiceExpression::Part part;
        const std::size_t start = m_pos;

        if (isDigit(peek()) || lower(peek()) == 'd') {
            std::int64_t count = isDigit(peek()) ? readInt() : -1;
            if (lower(peek()) != 'd' || (m_pos + 1 < m_src.size() && isIdentChar(m_src[m_pos + 1]) && !isDigit(m_src[m_pos + 1]) && m_src[m_pos + 1] != '%')) {
                if (count < 0) // a word starting with 'd', e.g. "dex"
                    return parseVariable(start);
                part.kind = DiceExpression::Part::Kind::Number;
                part.number = count;
                return part;
            }
            ++m_pos; // 'd'
            part.kind = DiceExpression::Part::Kind::Dice;
            part.dice.count = count < 0 ? 1 : static_cast<int>(count);
            if (accept('%')) {
                part.dice.sides = 100;
            } else {
                if (!isDigit(peek()))
                    throw FormulaError("expected the number of sides after 'd'", m_pos);
                part.dice.sides = static_cast<int>(readInt());
            }
            if (part.dice.count < 1 || part.dice.count > kMaxDiceCount)
                throw FormulaError("dice count must be 1 to 1000", start);
            if (part.dice.sides < 2 || part.dice.sides > kMaxSides)
                throw FormulaError("dice must have 2 to 1000 sides", start);

            if (lower(peek()) == 'k') {
                const std::size_t kpos = m_pos++;
                const char which = lower(peek());
                if (which != 'h' && which != 'l')
                    throw FormulaError("expected 'kh' or 'kl'", kpos);
                ++m_pos;
                if (!isDigit(peek()))
                    throw FormulaError("expected how many dice to keep", m_pos);
                const auto keep = static_cast<int>(readInt());
                if (keep < 1 || keep > part.dice.count)
                    throw FormulaError("can't keep more dice than are rolled", kpos);
                (which == 'h' ? part.dice.keepHighest : part.dice.keepLowest) = keep;
            }
            return part;
        }

        if (isIdentStart(peek()))
            return parseVariable(start);

        if (atEnd())
            throw FormulaError("expected dice, a number or a variable", m_pos);
        throw FormulaError(std::string("unexpected '") + peek() + "'", m_pos);
    }

    DiceExpression::Part parseVariable(std::size_t start)
    {
        m_pos = start;
        while (!atEnd() && isIdentChar(peek()))
            ++m_pos;
        DiceExpression::Part part;
        part.kind = DiceExpression::Part::Kind::Variable;
        part.variable = std::string(m_src.substr(start, m_pos - start));
        return part;
    }

    std::int64_t readInt()
    {
        const std::size_t start = m_pos;
        std::int64_t value = 0;
        while (!atEnd() && isDigit(peek())) {
            if (m_pos - start >= 9)
                throw FormulaError("number is too long", start);
            value = value * 10 + (m_src[m_pos++] - '0');
        }
        return value;
    }

    static char lower(char c) { return static_cast<char>(std::tolower(static_cast<unsigned char>(c))); }
    void skipSpace()
    {
        while (!atEnd() && std::isspace(static_cast<unsigned char>(peek())))
            ++m_pos;
    }
    bool atEnd() const { return m_pos >= m_src.size(); }
    char peek() const { return atEnd() ? '\0' : m_src[m_pos]; }
    bool accept(char c)
    {
        if (peek() != c)
            return false;
        ++m_pos;
        return true;
    }

    std::string_view m_src;
    std::size_t m_pos = 0;
};

std::string diceText(const DiceExpression::Dice &d)
{
    std::string s = std::to_string(d.count) + "d" + std::to_string(d.sides);
    if (d.keepHighest)
        s += "kh" + std::to_string(d.keepHighest);
    if (d.keepLowest)
        s += "kl" + std::to_string(d.keepLowest);
    return s;
}

int keptCount(const DiceExpression::Dice &d)
{
    if (d.keepHighest)
        return d.keepHighest;
    if (d.keepLowest)
        return d.keepLowest;
    return d.count;
}

Resolved resolveVar(const std::string &name, const Resolver &resolve)
{
    auto r = resolve ? resolve(name) : std::nullopt;
    if (!r)
        throw FormulaError("unknown variable '" + name + "'", 0);
    if (!r->value.isInteger())
        throw FormulaError("'" + name + "' isn't a whole number", 0);
    return *r;
}

} // namespace

DieRoller defaultDieRoller()
{
    auto engine = std::make_shared<std::mt19937>(std::random_device{}());
    return [engine](int sides) {
        std::uniform_int_distribution<int> dist(1, sides);
        return dist(*engine);
    };
}

DiceExpression DiceExpression::parse(std::string_view notation)
{
    if (notation.size() > 1024)
        throw FormulaError("dice notation is too long", 0);
    DiceExpression expr;
    expr.m_source = std::string(notation);
    expr.m_parts = DiceParser(notation).parse();
    return expr;
}

std::string DiceExpression::toString() const
{
    std::string out;
    for (std::size_t i = 0; i < m_parts.size(); ++i) {
        const Part &p = m_parts[i];
        if (i == 0)
            out += p.negative ? "-" : "";
        else
            out += p.negative ? " - " : " + ";
        switch (p.kind) {
        case Part::Kind::Dice:
            out += diceText(p.dice);
            break;
        case Part::Kind::Number:
            out += std::to_string(p.number);
            break;
        case Part::Kind::Variable:
            out += p.variable;
            break;
        }
    }
    return out;
}

std::int64_t DiceExpression::minimum(const Resolver &resolve) const
{
    std::int64_t total = 0;
    for (const Part &p : m_parts) {
        std::int64_t lo = 0;
        std::int64_t hi = 0;
        switch (p.kind) {
        case Part::Kind::Dice:
            lo = keptCount(p.dice);
            hi = static_cast<std::int64_t>(keptCount(p.dice)) * p.dice.sides;
            break;
        case Part::Kind::Number:
            lo = hi = p.number;
            break;
        case Part::Kind::Variable:
            lo = hi = resolveVar(p.variable, resolve).value.numerator();
            break;
        }
        total += p.negative ? -hi : lo;
    }
    return total;
}

std::int64_t DiceExpression::maximum(const Resolver &resolve) const
{
    std::int64_t total = 0;
    for (const Part &p : m_parts) {
        std::int64_t lo = 0;
        std::int64_t hi = 0;
        switch (p.kind) {
        case Part::Kind::Dice:
            lo = keptCount(p.dice);
            hi = static_cast<std::int64_t>(keptCount(p.dice)) * p.dice.sides;
            break;
        case Part::Kind::Number:
            lo = hi = p.number;
            break;
        case Part::Kind::Variable:
            lo = hi = resolveVar(p.variable, resolve).value.numerator();
            break;
        }
        total += p.negative ? -lo : hi;
    }
    return total;
}

Rational DiceExpression::average(const Resolver &resolve) const
{
    Rational total;
    for (const Part &p : m_parts) {
        Rational value;
        switch (p.kind) {
        case Part::Kind::Dice:
            if (p.dice.keepHighest || p.dice.keepLowest)
                throw FormulaError("average of keep-highest/lowest dice isn't supported", 0);
            value = Rational(static_cast<std::int64_t>(p.dice.count) * (p.dice.sides + 1), 2);
            break;
        case Part::Kind::Number:
            value = p.number;
            break;
        case Part::Kind::Variable:
            value = resolveVar(p.variable, resolve).value;
            break;
        }
        total += p.negative ? -value : value;
    }
    return total;
}

DiceExpression::Result DiceExpression::roll(const DieRoller &roller, const Resolver &resolve) const
{
    Result result;
    for (const Part &p : m_parts) {
        PartResult part;
        std::int64_t value = 0;
        switch (p.kind) {
        case Part::Kind::Dice: {
            part.label = diceText(p.dice);
            part.rolls.reserve(static_cast<std::size_t>(p.dice.count));
            for (int i = 0; i < p.dice.count; ++i) {
                const int r = roller(p.dice.sides);
                if (r < 1 || r > p.dice.sides)
                    throw FormulaError("die roller returned an out-of-range value", 0);
                part.rolls.push_back(r);
            }
            part.kept.assign(part.rolls.size(), true);
            const int keep = keptCount(p.dice);
            if (keep < p.dice.count) {
                // Keep the highest (or lowest) `keep` dice; ties go to the earliest roll.
                std::vector<std::size_t> order(part.rolls.size());
                std::iota(order.begin(), order.end(), 0);
                std::stable_sort(order.begin(), order.end(), [&](std::size_t a, std::size_t b) {
                    return p.dice.keepHighest ? part.rolls[a] > part.rolls[b]
                                              : part.rolls[a] < part.rolls[b];
                });
                part.kept.assign(part.rolls.size(), false);
                for (int i = 0; i < keep; ++i)
                    part.kept[order[static_cast<std::size_t>(i)]] = true;
            }
            for (std::size_t i = 0; i < part.rolls.size(); ++i)
                if (part.kept[i])
                    value += part.rolls[i];
            break;
        }
        case Part::Kind::Number:
            part.label = std::to_string(p.number);
            value = p.number;
            break;
        case Part::Kind::Variable: {
            const Resolved r = resolveVar(p.variable, resolve);
            part.label = r.label.empty() ? p.variable : r.label;
            value = r.value.numerator();
            break;
        }
        }
        part.subtotal = p.negative ? -value : value;
        result.total += part.subtotal;
        result.parts.push_back(std::move(part));
    }
    return result;
}

} // namespace arcane
