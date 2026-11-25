// JavaScript API of the core, used by Web/src/core. Every call returns a JSON string:
// {"ok": true, ...} or {"ok": false, "error": "...", "position": n}. Bundle bytes cross the
// boundary as Uint8Array. Keep this file thin: logic belongs in the core, where native tests
// cover it.
#include "arcane/platform/bundle.h"
#include "arcane/platform/import.h"
#include "arcane/toolkit/dice.h"
#include "arcane/toolkit/formula.h"

#include <emscripten/bind.h>
#include <emscripten/val.h>
#include <nlohmann/json.hpp>

using emscripten::val;
using nlohmann::json;
using namespace arcane;

namespace {

std::string fail(const std::string &message, long position = -1)
{
    json out = {{"ok", false}, {"error", message}};
    if (position >= 0)
        out["position"] = position;
    return out.dump();
}

json rationalJson(const Rational &r)
{
    return {{"text", r.toString()}, {"num", r.numerator()}, {"den", r.denominator()}};
}

// vars: {"dex": 3} or {"dex": {"value": 3, "label": "DEX", "source": "..."}}
Resolver resolverFrom(const json &vars)
{
    return [vars](std::string_view name) -> std::optional<Resolved> {
        const std::string key(name);
        if (!vars.is_object() || !vars.contains(key))
            return std::nullopt;
        const json &v = vars.at(key);
        if (v.is_number_integer())
            return Resolved{v.get<std::int64_t>(), key, {}};
        if (v.is_object() && v.contains("value") && v.at("value").is_number_integer())
            return Resolved{v.at("value").get<std::int64_t>(), v.value("label", key), v.value("source", "")};
        return std::nullopt;
    };
}

Rounding roundingFrom(const std::string &s)
{
    if (s == "up")
        return Rounding::Up;
    if (s == "nearest")
        return Rounding::Nearest;
    return Rounding::Down;
}

std::string bytesFrom(const val &array)
{
    const auto length = array["length"].as<std::size_t>();
    std::string out(length, '\0');
    val view = val(emscripten::typed_memory_view(length, reinterpret_cast<std::uint8_t *>(out.data())));
    view.call<void>("set", array);
    return out;
}

val bytesTo(const std::string &bytes)
{
    // Copy out of wasm memory: a view would be invalidated when memory grows.
    val view = val(emscripten::typed_memory_view(bytes.size(), reinterpret_cast<const std::uint8_t *>(bytes.data())));
    return view.call<val>("slice");
}

std::string formulaEvaluate(const std::string &source, const std::string &varsJson, const std::string &rounding)
{
    try {
        const auto f = Formula::parse(source);
        const auto resolve = resolverFrom(json::parse(varsJson));
        const Breakdown b = f.explain(resolve);
        json terms = json::array();
        for (const auto &t : b.terms)
            terms.push_back({{"label", t.label}, {"value", rationalJson(t.value)}, {"source", t.source}});
        return json{{"ok", true},
                    {"value", rationalJson(b.total)},
                    {"rounded", b.total.round(roundingFrom(rounding))},
                    {"terms", terms}}
            .dump();
    } catch (const FormulaError &e) {
        return fail(e.what(), static_cast<long>(e.position()));
    } catch (const std::exception &e) {
        return fail(e.what());
    }
}

std::string formulaVariables(const std::string &source)
{
    try {
        return json{{"ok", true}, {"variables", Formula::parse(source).variables()}}.dump();
    } catch (const FormulaError &e) {
        return fail(e.what(), static_cast<long>(e.position()));
    }
}

std::string diceInfo(const std::string &notation, const std::string &varsJson)
{
    try {
        const auto e = DiceExpression::parse(notation);
        const auto resolve = resolverFrom(json::parse(varsJson));
        json out = {{"ok", true}, {"text", e.toString()}, {"min", e.minimum(resolve)}, {"max", e.maximum(resolve)}};
        try {
            out["average"] = rationalJson(e.average(resolve));
        } catch (const FormulaError &) {
            out["average"] = nullptr; // keep-highest/lowest
        }
        return out.dump();
    } catch (const FormulaError &e) {
        return fail(e.what(), static_cast<long>(e.position()));
    } catch (const std::exception &e) {
        return fail(e.what());
    }
}

// scriptedJson: [] for real random rolls, or a list of die results (tests, replays).
std::string diceRoll(const std::string &notation, const std::string &varsJson, const std::string &scriptedJson)
{
    try {
        const auto e = DiceExpression::parse(notation);
        const auto resolve = resolverFrom(json::parse(varsJson));
        const json scripted = json::parse(scriptedJson);
        DieRoller roller = defaultDieRoller();
        if (scripted.is_array() && !scripted.empty()) {
            auto values = std::make_shared<std::vector<int>>(scripted.get<std::vector<int>>());
            auto next = std::make_shared<std::size_t>(0);
            roller = [values, next](int) {
                if (*next >= values->size())
                    throw FormulaError("not enough scripted rolls", 0);
                return (*values)[(*next)++];
            };
        }
        const auto r = e.roll(roller, resolve);
        json parts = json::array();
        for (const auto &p : r.parts)
            parts.push_back({{"label", p.label}, {"rolls", p.rolls}, {"kept", p.kept}, {"subtotal", p.subtotal}});
        return json{{"ok", true}, {"total", r.total}, {"parts", parts}}.dump();
    } catch (const FormulaError &e) {
        return fail(e.what(), static_cast<long>(e.position()));
    } catch (const std::exception &e) {
        return fail(e.what());
    }
}

// files: { "content.json": Uint8Array, ... } → { ok, bytes: Uint8Array } (as a JS object)
val bundleWrite(const std::string &manifestJson, const val &files)
{
    val result = val::object();
    try {
        const Manifest manifest = Manifest::fromJson(json::parse(manifestJson));
        std::map<std::string, std::string> contents;
        const val keys = val::global("Object").call<val>("keys", files);
        const auto n = keys["length"].as<std::size_t>();
        for (std::size_t i = 0; i < n; ++i) {
            const std::string path = keys[i].as<std::string>();
            contents[path] = bytesFrom(files[path]);
        }
        result.set("ok", true);
        result.set("bytes", bytesTo(writeBundle(manifest, contents)));
    } catch (const std::exception &e) {
        result.set("ok", false);
        result.set("error", std::string(e.what()));
    }
    return result;
}

// → { ok, manifest: <JSON string>, files: { path: Uint8Array } }
val bundleRead(const val &bytes)
{
    val result = val::object();
    try {
        const Bundle b = readBundle(bytesFrom(bytes));
        val files = val::object();
        for (const auto &[path, data] : b.files)
            files.set(path, bytesTo(data));
        result.set("ok", true);
        result.set("manifest", b.manifest.toJson().dump());
        result.set("files", files);
    } catch (const std::exception &e) {
        result.set("ok", false);
        result.set("error", std::string(e.what()));
    }
    return result;
}

// installedJson: { "<id>": { "revision": 2, "authorId": "...", "deleted": false } }
std::string importAnalyze(const std::string &manifestJson, const std::string &installedJson, const std::string &localAuthorId)
{
    try {
        const Manifest manifest = Manifest::fromJson(json::parse(manifestJson));
        const json installed = json::parse(installedJson);
        const InstalledLookup lookup = [&installed](const std::string &id) -> std::optional<Installed> {
            if (!installed.is_object() || !installed.contains(id))
                return std::nullopt;
            const json &i = installed.at(id);
            return Installed{i.value("revision", std::int64_t{0}), i.value("authorId", ""), i.value("deleted", false)};
        };
        const ImportPlan plan = analyzeImport(manifest, lookup, localAuthorId);
        json missing = json::array();
        for (const auto &d : plan.missing)
            missing.push_back({{"id", d.id}, {"minRevision", d.minRevision}});
        return json{{"ok", true},
                    {"status", toString(plan.status)},
                    {"ownedByMe", plan.ownedByMe},
                    {"canImport", plan.canImport},
                    {"missing", missing},
                    {"notes", plan.notes}}
            .dump();
    } catch (const std::exception &e) {
        return fail(e.what());
    }
}

std::string sha256(const val &bytes)
{
    return sha256Hex(bytesFrom(bytes));
}

} // namespace

EMSCRIPTEN_BINDINGS(arcane_core)
{
    emscripten::function("formulaEvaluate", &formulaEvaluate);
    emscripten::function("formulaVariables", &formulaVariables);
    emscripten::function("diceInfo", &diceInfo);
    emscripten::function("diceRoll", &diceRoll);
    emscripten::function("bundleWrite", &bundleWrite);
    emscripten::function("bundleRead", &bundleRead);
    emscripten::function("importAnalyze", &importAnalyze);
    emscripten::function("sha256", &sha256);
}
