#pragma once

#include <compare>
#include <cstdint>
#include <stdexcept>
#include <string>

namespace arcane {

// How a fractional result becomes a whole number. Each game sets its default: D&D rounds down
// unless a rule says otherwise; BRP mostly rounds up but states it rule by rule.
enum class Rounding { Down, Up, Nearest };

class ArithmeticError : public std::runtime_error
{
public:
    using std::runtime_error::runtime_error;
};

// An exact fraction. Game formulas divide often ("half your level", "1/20 of the skill"), and
// doing that in floating point turns 10/3*3 into 9.999…, so values stay exact until a rule
// rounds them. Always normalised: den > 0 and gcd(num, den) == 1.
class Rational
{
public:
    constexpr Rational() = default;
    constexpr Rational(std::int64_t whole) : m_num(whole) {} // NOLINT: implicit by design
    Rational(std::int64_t num, std::int64_t den);

    std::int64_t numerator() const { return m_num; }
    std::int64_t denominator() const { return m_den; }
    bool isInteger() const { return m_den == 1; }

    std::int64_t floor() const;
    std::int64_t ceil() const;
    std::int64_t roundNearest() const; // halves round up: 2.5 → 3, -2.5 → -2
    std::int64_t round(Rounding mode) const;

    // "7", "-3/2"
    std::string toString() const;
    double toDouble() const { return static_cast<double>(m_num) / static_cast<double>(m_den); }

    friend Rational operator+(const Rational &a, const Rational &b);
    friend Rational operator-(const Rational &a, const Rational &b);
    friend Rational operator*(const Rational &a, const Rational &b);
    friend Rational operator/(const Rational &a, const Rational &b); // throws on divide by zero
    Rational operator-() const;

    Rational &operator+=(const Rational &o) { return *this = *this + o; }
    Rational &operator-=(const Rational &o) { return *this = *this - o; }

    friend bool operator==(const Rational &a, const Rational &b) = default;
    friend std::strong_ordering operator<=>(const Rational &a, const Rational &b);

private:
    std::int64_t m_num = 0;
    std::int64_t m_den = 1;
};

} // namespace arcane
