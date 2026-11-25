#include "arcane/platform/manifest.h"

#include <algorithm>
#include <array>
#include <stdexcept>

namespace arcane {

namespace {

constexpr std::array<std::pair<BundleKind, const char *>, 5> kKinds{{
    {BundleKind::Character, "character"},
    {BundleKind::Pack, "pack"},
    {BundleKind::Game, "game"},
    {BundleKind::Campaign, "campaign"},
    {BundleKind::Adventure, "adventure"},
}};

// Keys this struct owns; everything else round-trips through `extra`.
constexpr std::array<const char *, 15> kKnownKeys{
    "format", "kind", "system", "id", "name", "version", "revision", "author", "license",
    "attribution", "dependsOn", "files", "createdAt", "updatedAt", "$schema"};

std::string requireString(const nlohmann::json &j, const char *key)
{
    if (!j.contains(key) || !j.at(key).is_string())
        throw std::invalid_argument(std::string("manifest: '") + key + "' must be a string");
    return j.at(key).get<std::string>();
}

std::string optionalString(const nlohmann::json &j, const char *key)
{
    if (!j.contains(key) || j.at(key).is_null())
        return {};
    if (!j.at(key).is_string())
        throw std::invalid_argument(std::string("manifest: '") + key + "' must be a string");
    return j.at(key).get<std::string>();
}

bool isHexSha256(const std::string &s)
{
    return s.size() == 64 && std::all_of(s.begin(), s.end(), [](char c) {
               return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');
           });
}

// IDs: UUIDs or slugs. Lowercase letters, digits, '-', '_', '.', and ':' for namespacing.
bool isValidId(const std::string &s)
{
    return !s.empty() && s.size() <= 128 && std::all_of(s.begin(), s.end(), [](char c) {
        return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-' || c == '_'
               || c == '.' || c == ':';
    });
}

} // namespace

std::string toString(BundleKind kind)
{
    for (const auto &[k, name] : kKinds)
        if (k == kind)
            return name;
    return "pack";
}

std::optional<BundleKind> bundleKindFromString(const std::string &text)
{
    for (const auto &[k, name] : kKinds)
        if (text == name)
            return k;
    return std::nullopt;
}

std::vector<std::string> Manifest::validate() const
{
    std::vector<std::string> errors;
    if (format < 1)
        errors.emplace_back("format must be 1 or higher");
    else if (format > kCurrentFormat)
        errors.emplace_back("made by a newer version of Arcane Arsenal (bundle format "
                            + std::to_string(format) + "); update the app to open it");
    if (!isValidId(system))
        errors.emplace_back("system is missing or not a valid ID");
    if (!isValidId(id))
        errors.emplace_back("id is missing or not a valid ID");
    if (name.empty())
        errors.emplace_back("name is missing");
    if (name.size() > 200)
        errors.emplace_back("name is longer than 200 characters");
    if (revision < 1)
        errors.emplace_back("revision must be 1 or higher");
    if (author.id.empty())
        errors.emplace_back("author.id is missing");
    if (license.empty())
        errors.emplace_back("license is missing");
    for (const auto &dep : dependsOn) {
        if (!isValidId(dep.id))
            errors.emplace_back("a dependency has an invalid id");
        if (dep.id == id)
            errors.emplace_back("the bundle depends on itself");
        if (dep.minRevision < 1)
            errors.emplace_back("dependency '" + dep.id + "' has minRevision below 1");
    }
    if (!files.contains("content.json"))
        errors.emplace_back("content.json is missing from the file list");
    for (const auto &[path, hash] : files)
        if (!isHexSha256(hash))
            errors.emplace_back("file '" + path + "' has an invalid sha256");
    return errors;
}

nlohmann::json Manifest::toJson() const
{
    nlohmann::json j = extra.is_object() ? extra : nlohmann::json::object();
    j["format"] = format;
    j["kind"] = toString(kind);
    j["system"] = system;
    j["id"] = id;
    j["name"] = name;
    if (!version.empty())
        j["version"] = version;
    j["revision"] = revision;
    j["author"] = {{"id", author.id}, {"name", author.name}};
    j["license"] = license;
    if (!attribution.empty())
        j["attribution"] = attribution;
    nlohmann::json deps = nlohmann::json::array();
    for (const auto &d : dependsOn)
        deps.push_back({{"id", d.id}, {"minRevision", d.minRevision}});
    j["dependsOn"] = std::move(deps);
    j["files"] = files;
    if (!createdAt.empty())
        j["createdAt"] = createdAt;
    if (!updatedAt.empty())
        j["updatedAt"] = updatedAt;
    return j;
}

Manifest Manifest::fromJson(const nlohmann::json &j)
{
    if (!j.is_object())
        throw std::invalid_argument("manifest must be a JSON object");

    Manifest m;
    if (!j.contains("format") || !j.at("format").is_number_integer())
        throw std::invalid_argument("manifest: 'format' must be an integer");
    m.format = j.at("format").get<int>();

    const std::string kind = requireString(j, "kind");
    const auto parsedKind = bundleKindFromString(kind);
    if (!parsedKind)
        throw std::invalid_argument("manifest: unknown kind '" + kind + "'");
    m.kind = *parsedKind;

    m.system = requireString(j, "system");
    m.id = requireString(j, "id");
    m.name = requireString(j, "name");
    m.version = optionalString(j, "version");
    if (!j.contains("revision") || !j.at("revision").is_number_integer())
        throw std::invalid_argument("manifest: 'revision' must be an integer");
    m.revision = j.at("revision").get<std::int64_t>();

    if (!j.contains("author") || !j.at("author").is_object())
        throw std::invalid_argument("manifest: 'author' must be an object");
    m.author.id = requireString(j.at("author"), "id");
    m.author.name = optionalString(j.at("author"), "name");

    m.license = requireString(j, "license");
    m.attribution = optionalString(j, "attribution");

    if (j.contains("dependsOn")) {
        if (!j.at("dependsOn").is_array())
            throw std::invalid_argument("manifest: 'dependsOn' must be an array");
        for (const auto &d : j.at("dependsOn")) {
            if (!d.is_object())
                throw std::invalid_argument("manifest: each dependency must be an object");
            Dependency dep;
            dep.id = requireString(d, "id");
            if (d.contains("minRevision")) {
                if (!d.at("minRevision").is_number_integer())
                    throw std::invalid_argument("manifest: 'minRevision' must be an integer");
                dep.minRevision = d.at("minRevision").get<std::int64_t>();
            }
            m.dependsOn.push_back(std::move(dep));
        }
    }

    if (!j.contains("files") || !j.at("files").is_object())
        throw std::invalid_argument("manifest: 'files' must be an object");
    for (const auto &[path, hash] : j.at("files").items()) {
        if (!hash.is_string())
            throw std::invalid_argument("manifest: file hashes must be strings");
        m.files[path] = hash.get<std::string>();
    }

    m.createdAt = optionalString(j, "createdAt");
    m.updatedAt = optionalString(j, "updatedAt");

    for (const auto &[key, value] : j.items())
        if (std::find(kKnownKeys.begin(), kKnownKeys.end(), key) == kKnownKeys.end())
            m.extra[key] = value;
    return m;
}

} // namespace arcane
