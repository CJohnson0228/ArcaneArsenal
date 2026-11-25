#include "arcane/toolkit/formula.h"

#include <algorithm>
#include <cctype>

namespace arcane {

struct Formula::Node
{
    enum class Kind { Number, Variable, Negate, Add, Subtract, Multiply, Divide, Call };

    Kind kind = Kind::Number;
    Rational number;
    std::string name; // variable or function name
    std::vector<std::unique_ptr<Node>> children;
    std::size_t begin = 0; // source span, for errors and breakdown labels
    std::size_t end = 0;
};

namespace {

using Node = Formula::Node;
using Kind = Node::Kind;

constexpr std::size_t kMaxDepth = 64;      // nesting limit: guards hostile homebrew files
constexpr std::size_t kMaxLength = 4096;   // formulas are one-liners

bool isIdentStart(char c) { return std::isalpha(static_cast<unsigned char>(c)) || c == '_'; }
bool isIdentChar(char c) { return std::isalnum(static_cast<unsigned char>(c)) || c == '_'; }
bool isDigit(char c) { return std::isdigit(static_cast<unsigned char>(c)) != 0; }

class Parser
{
public:
    explicit Parser(std::string_view src) : m_src(src) {}

    std::unique_ptr<Node> parseAll()
    {
        if (m_src.size() > kMaxLength)
            throw FormulaError("formula is too long", 0);
        skipSpace();
        if (atEnd())
            throw FormulaError("formula is empty", 0);
        auto root = parseSum(0);
        skipSpace();
        if (!atEnd())
            throw FormulaError(std::string("unexpected '") + m_src[m_pos] + "'", m_pos);
        return root;
    }

private:
    std::unique_ptr<Node> parseSum(std::size_t depth)
    {
        auto left = parseProduct(depth);
        for (;;) {
            skipSpace();
            if (accept('+'))
                left = binary(Kind::Add, std::move(left), parseProduct(depth));
            else if (accept('-'))
                left = binary(Kind::Subtract, std::move(left), parseProduct(depth));
            else
                return left;
        }
    }

    std::unique_ptr<Node> parseProduct(std::size_t depth)
    {
        auto left = parseUnary(depth);
        for (;;) {
            skipSpace();
            if (accept('*'))
                left = binary(Kind::Multiply, std::move(left), parseUnary(depth));
            else if (accept('/'))
                left = binary(Kind::Divide, std::move(left), parseUnary(depth));
            else
                return left;
        }
    }

    std::unique_ptr<Node> parseUnary(std::size_t depth)
    {
        if (depth > kMaxDepth)
            throw FormulaError("formula is nested too deeply", m_pos);
        skipSpace();
        const std::size_t start = m_pos;
        if (accept('-')) {
            auto node = std::make_unique<Node>();
            node->kind = Kind::Negate;
            node->children.push_back(parseUnary(depth + 1));
            node->begin = start;
            node->end = node->children.back()->end;
            return node;
        }
        if (accept('+'))
            return parseUnary(depth + 1);
        return parsePrimary(depth);
    }

    std::unique_ptr<Node> parsePrimary(std::size_t depth)
    {
        skipSpace();
        const std::size_t start = m_pos;
        if (atEnd())
            throw FormulaError("expected a number, variable or '('", m_pos);

        if (accept('(')) {
            auto inner = parseSum(depth + 1);
            skipSpace();
            if (!accept(')'))
                throw FormulaError("missing ')'", m_pos);
            inner->begin = start;
            inner->end = m_pos;
            return inner;
        }

        if (isDigit(peek()) || (peek() == '.' && isDigit(peekAt(1))))
            return parseNumber();

        if (isIdentStart(peek())) {
            std::string name = parseIdentifier();
            skipSpace();
            if (accept('(')) {
                auto call = std::make_unique<Node>();
                call->kind = Kind::Call;
                call->name = name;
                call->begin = start;
                skipSpace();
                if (!accept(')')) {
                    for (;;) {
                        call->children.push_back(parseSum(depth + 1));
                        skipSpace();
                        if (accept(')'))
                            break;
                        if (!accept(','))
                            throw FormulaError("expected ',' or ')'", m_pos);
                    }
                }
                call->end = m_pos;
                checkCall(*call);
                return call;
            }
            auto var = std::make_unique<Node>();
            var->kind = Kind::Variable;
            var->name = std::move(name);
            var->begin = start;
            var->end = start + var->name.size();
            return var;
        }

        throw FormulaError(std::string("unexpected '") + peek() + "'", m_pos);
    }

    std::unique_ptr<Node> parseNumber()
    {
        const std::size_t start = m_pos;
        std::int64_t whole = 0;
        std::int64_t den = 1;
        bool fraction = false;
        int digits = 0;
        while (!atEnd() && (isDigit(peek()) || (peek() == '.' && !fraction))) {
            const char c = m_src[m_pos++];
            if (c == '.') {
                fraction = true;
                continue;
            }
            if (++digits > 15)
                throw FormulaError("number is too long", start);
            whole = whole * 10 + (c - '0');
            if (fraction)
                den *= 10;
        }
        auto node = std::make_unique<Node>();
        node->kind = Kind::Number;
        node->number = Rational(whole, den);
        node->begin = start;
        node->end = m_pos;
        return node;
    }

    std::string parseIdentifier()
    {
        const std::size_t start = m_pos;
        while (!atEnd() && isIdentChar(peek()))
            ++m_pos;
        // Dotted parts: level.wizard, col.rage_damage
        while (!atEnd() && peek() == '.' && isIdentChar(peekAt(1))) {
            ++m_pos;
            while (!atEnd() && isIdentChar(peek()))
                ++m_pos;
        }
        return std::string(m_src.substr(start, m_pos - start));
    }

    static void checkCall(const Node &call)
    {
        const auto n = call.children.size();
        if (call.name == "min" || call.name == "max") {
            if (n < 1)
                throw FormulaError(call.name + "() needs at least one value", call.begin);
        } else if (call.name == "floor" || call.name == "ceil" || call.name == "round"
                   || call.name == "abs") {
            if (n != 1)
                throw FormulaError(call.name + "() takes exactly one value", call.begin);
        } else {
            throw FormulaError("unknown function '" + call.name + "'", call.begin);
        }
    }

    std::unique_ptr<Node> binary(Kind kind, std::unique_ptr<Node> l, std::unique_ptr<Node> r)
    {
        auto node = std::make_unique<Node>();
        node->kind = kind;
        node->begin = l->begin;
        node->end = r->end;
        node->children.push_back(std::move(l));
        node->children.push_back(std::move(r));
        return node;
    }

    void skipSpace()
    {
        while (!atEnd() && std::isspace(static_cast<unsigned char>(peek())))
            ++m_pos;
    }
    bool atEnd() const { return m_pos >= m_src.size(); }
    char peek() const { return atEnd() ? '\0' : m_src[m_pos]; }
    char peekAt(std::size_t offset) const
    {
        return m_pos + offset < m_src.size() ? m_src[m_pos + offset] : '\0';
    }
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

Rational evalNode(const Node &node, const Resolver &resolve)
{
    try {
        switch (node.kind) {
        case Kind::Number:
            return node.number;
        case Kind::Variable: {
            auto r = resolve ? resolve(node.name) : std::nullopt;
            if (!r)
                throw FormulaError("unknown variable '" + node.name + "'", node.begin);
            return r->value;
        }
        case Kind::Negate:
            return -evalNode(*node.children[0], resolve);
        case Kind::Add:
            return evalNode(*node.children[0], resolve) + evalNode(*node.children[1], resolve);
        case Kind::Subtract:
            return evalNode(*node.children[0], resolve) - evalNode(*node.children[1], resolve);
        case Kind::Multiply:
            return evalNode(*node.children[0], resolve) * evalNode(*node.children[1], resolve);
        case Kind::Divide: {
            const Rational divisor = evalNode(*node.children[1], resolve);
            if (divisor == Rational(0))
                throw FormulaError("division by zero", node.children[1]->begin);
            return evalNode(*node.children[0], resolve) / divisor;
        }
        case Kind::Call: {
            std::vector<Rational> args;
            args.reserve(node.children.size());
            for (const auto &child : node.children)
                args.push_back(evalNode(*child, resolve));
            if (node.name == "min")
                return *std::min_element(args.begin(), args.end());
            if (node.name == "max")
                return *std::max_element(args.begin(), args.end());
            if (node.name == "floor")
                return args[0].floor();
            if (node.name == "ceil")
                return args[0].ceil();
            if (node.name == "round")
                return args[0].roundNearest();
            if (node.name == "abs")
                return args[0] < Rational(0) ? -args[0] : args[0];
            break;
        }
        }
    } catch (const ArithmeticError &e) {
        throw FormulaError(e.what(), node.begin);
    }
    throw FormulaError("unknown function '" + node.name + "'", node.begin);
}

void collectVariables(const Node &node, std::vector<std::string> &out)
{
    if (node.kind == Kind::Variable && std::find(out.begin(), out.end(), node.name) == out.end())
        out.push_back(node.name);
    for (const auto &child : node.children)
        collectVariables(*child, out);
}

// Flattens the top-level chain of + and - into signed terms.
void collectTerms(const Node &node, bool negative, std::vector<std::pair<bool, const Node *>> &out)
{
    if (node.kind == Kind::Add) {
        collectTerms(*node.children[0], negative, out);
        collectTerms(*node.children[1], negative, out);
    } else if (node.kind == Kind::Subtract) {
        collectTerms(*node.children[0], negative, out);
        collectTerms(*node.children[1], !negative, out);
    } else {
        out.emplace_back(negative, &node);
    }
}

std::string trimmed(std::string_view s)
{
    const auto first = s.find_first_not_of(" \t\r\n");
    if (first == std::string_view::npos)
        return {};
    const auto last = s.find_last_not_of(" \t\r\n");
    return std::string(s.substr(first, last - first + 1));
}

} // namespace

Formula::Formula(std::string source, std::unique_ptr<Node> root)
    : m_source(std::move(source)), m_root(std::move(root))
{
}

Formula Formula::parse(std::string_view source)
{
    Parser parser(source);
    auto root = parser.parseAll();
    return Formula(std::string(source), std::move(root));
}

// Copies re-parse the source: simpler than cloning the tree and just as cheap for one-liners.
Formula::Formula(const Formula &other) : Formula(parse(other.m_source)) {}
Formula::Formula(Formula &&) noexcept = default;
Formula &Formula::operator=(const Formula &other)
{
    if (this != &other)
        *this = parse(other.m_source);
    return *this;
}
Formula &Formula::operator=(Formula &&) noexcept = default;
Formula::~Formula() = default;

std::vector<std::string> Formula::variables() const
{
    std::vector<std::string> out;
    collectVariables(*m_root, out);
    return out;
}

Rational Formula::evaluate(const Resolver &resolve) const
{
    return evalNode(*m_root, resolve);
}

Breakdown Formula::explain(const Resolver &resolve) const
{
    std::vector<std::pair<bool, const Node *>> parts;
    collectTerms(*m_root, false, parts);

    Breakdown out;
    for (const auto &[negative, node] : parts) {
        Term term;
        const Rational value = evalNode(*node, resolve);
        term.value = negative ? -value : value;
        if (node->kind == Kind::Variable) {
            const auto r = resolve(node->name);
            term.label = (r && !r->label.empty()) ? r->label : node->name;
            term.source = r ? r->source : std::string();
        } else {
            term.label = trimmed(std::string_view(m_source).substr(node->begin, node->end - node->begin));
        }
        out.total += term.value;
        out.terms.push_back(std::move(term));
    }
    return out;
}

std::int64_t Formula::evaluateInt(const Resolver &resolve, Rounding rounding) const
{
    return evaluate(resolve).round(rounding);
}

} // namespace arcane
