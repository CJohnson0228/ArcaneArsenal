#include <doctest/doctest.h>

#include "arcane/toolkit/rational.h"

#include <cstdint>
#include <limits>

using arcane::Rational;
using arcane::Rounding;

TEST_CASE("rationals stay normalised")
{
    const Rational r(6, -4);
    CHECK(r.numerator() == -3);
    CHECK(r.denominator() == 2);
    CHECK(r.toString() == "-3/2");
    CHECK(Rational(4, 2).isInteger());
}

TEST_CASE("arithmetic is exact")
{
    CHECK(Rational(10) / 3 * 3 == Rational(10));
    CHECK(Rational(1, 3) + Rational(1, 6) == Rational(1, 2));
    CHECK(Rational(1, 2) - Rational(3, 4) == Rational(-1, 4));
    CHECK(Rational(1, 2) < Rational(2, 3));
}

TEST_CASE("rounding modes")
{
    CHECK(Rational(5, 2).round(Rounding::Down) == 2);
    CHECK(Rational(5, 2).round(Rounding::Up) == 3);
    CHECK(Rational(5, 2).round(Rounding::Nearest) == 3);
    CHECK(Rational(-5, 2).round(Rounding::Down) == -3);
    CHECK(Rational(-5, 2).round(Rounding::Up) == -2);
    CHECK(Rational(-5, 2).round(Rounding::Nearest) == -2);
    CHECK(Rational(7).round(Rounding::Up) == 7);
}

TEST_CASE("division by zero and overflow throw")
{
    CHECK_THROWS_AS(Rational(1, 0), arcane::ArithmeticError);
    CHECK_THROWS_AS(Rational(1) / Rational(0), arcane::ArithmeticError);
    const Rational big(std::numeric_limits<std::int64_t>::max() / 2 + 1);
    CHECK_THROWS_AS(big + big, arcane::ArithmeticError);
    CHECK_THROWS_AS(big * Rational(4), arcane::ArithmeticError);
}
