#include "arcane/toolkit/rational.h"

#include <numeric>

namespace arcane {

namespace {

// Overflow-checked arithmetic. Game numbers are small, so overflow means a broken formula
// (or a hostile homebrew file), and it should fail loudly rather than wrap.
std::int64_t checkedMul(std::int64_t a, std::int64_t b)
{
    std::int64_t out = 0;
    if (__builtin_mul_overflow(a, b, &out))
        throw ArithmeticError("number too large");
    return out;
}

std::int64_t checkedAdd(std::int64_t a, std::int64_t b)
{
    std::int64_t out = 0;
    if (__builtin_add_overflow(a, b, &out))
        throw ArithmeticError("number too large");
    return out;
}

} // namespace

Rational::Rational(std::int64_t num, std::int64_t den)
{
    if (den == 0)
        throw ArithmeticError("division by zero");
    if (den < 0) {
        num = checkedMul(num, -1);
        den = checkedMul(den, -1);
    }
    const std::int64_t g = std::gcd(num, den);
    m_num = num / g;
    m_den = den / g;
}

std::int64_t Rational::floor() const
{
    std::int64_t q = m_num / m_den;
    if ((m_num % m_den != 0) && (m_num < 0))
        --q;
    return q;
}

std::int64_t Rational::ceil() const
{
    std::int64_t q = m_num / m_den;
    if ((m_num % m_den != 0) && (m_num > 0))
        ++q;
    return q;
}

std::int64_t Rational::roundNearest() const
{
    return (*this + Rational(1, 2)).floor();
}

std::int64_t Rational::round(Rounding mode) const
{
    switch (mode) {
    case Rounding::Down:
        return floor();
    case Rounding::Up:
        return ceil();
    case Rounding::Nearest:
        return roundNearest();
    }
    return floor();
}

std::string Rational::toString() const
{
    if (m_den == 1)
        return std::to_string(m_num);
    return std::to_string(m_num) + "/" + std::to_string(m_den);
}

Rational operator+(const Rational &a, const Rational &b)
{
    const std::int64_t g = std::gcd(a.m_den, b.m_den);
    const std::int64_t den = checkedMul(a.m_den / g, b.m_den);
    return {checkedAdd(checkedMul(a.m_num, b.m_den / g), checkedMul(b.m_num, a.m_den / g)), den};
}

Rational operator-(const Rational &a, const Rational &b)
{
    return a + (-b);
}

Rational operator*(const Rational &a, const Rational &b)
{
    // Cross-reduce first to keep intermediates small.
    const std::int64_t g1 = std::gcd(a.m_num, b.m_den);
    const std::int64_t g2 = std::gcd(b.m_num, a.m_den);
    const std::int64_t n1 = g1 ? a.m_num / g1 : a.m_num;
    const std::int64_t d2 = g1 ? b.m_den / g1 : b.m_den;
    const std::int64_t n2 = g2 ? b.m_num / g2 : b.m_num;
    const std::int64_t d1 = g2 ? a.m_den / g2 : a.m_den;
    return {checkedMul(n1, n2), checkedMul(d1, d2)};
}

Rational operator/(const Rational &a, const Rational &b)
{
    if (b.m_num == 0)
        throw ArithmeticError("division by zero");
    return a * Rational(b.m_den, b.m_num);
}

Rational Rational::operator-() const
{
    Rational r;
    r.m_num = checkedMul(m_num, -1);
    r.m_den = m_den;
    return r;
}

std::strong_ordering operator<=>(const Rational &a, const Rational &b)
{
    const Rational diff = a - b;
    return diff.m_num <=> 0;
}

} // namespace arcane
