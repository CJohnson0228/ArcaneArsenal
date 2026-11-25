#pragma once

#include <nlohmann/json.hpp>

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>

namespace arcane {

// What a bundle holds. See docs/DESIGN.md §7.5.
enum class BundleKind { Character, Pack, Game, Campaign, Adventure };

std::string toString(BundleKind kind);
std::optional<BundleKind> bundleKindFromString(const std::string &text);

struct Author
{
    std::string id;   // the local author ID created on first run (UUID)
    std::string name; // display name; not unique
};

struct Dependency
{
    std::string id;
    std::int64_t minRevision = 1;
};

// manifest.json at the root of every .aa bundle. Unknown fields are kept in `extra`, so a
// newer app's bundle survives a round trip through an older one.
struct Manifest
{
    static constexpr int kCurrentFormat = 1;

    int format = kCurrentFormat;
    BundleKind kind = BundleKind::Pack;
    std::string system;   // game app: "dnd-5.2", "brp-uge"
    std::string id;       // stable across versions: UUID, or a slug for built-in packs
    std::string name;
    std::string version;  // human label, e.g. "5.2.1" or "0.3"; optional
    std::int64_t revision = 1; // increases on every save; what imports compare
    Author author;
    std::string license;     // SPDX-style where possible: "CC-BY-4.0", "ORC", "proprietary"
    std::string attribution; // required notice text for licensed content; may be empty
    std::vector<Dependency> dependsOn;
    std::map<std::string, std::string> files; // path inside the bundle -> lowercase hex sha256
    std::string createdAt; // ISO 8601 UTC
    std::string updatedAt;
    nlohmann::json extra = nlohmann::json::object();

    // Problems that make the manifest unusable, as readable sentences. Empty means valid.
    std::vector<std::string> validate() const;

    nlohmann::json toJson() const;
    // Throws std::invalid_argument when required fields are missing or have the wrong type.
    static Manifest fromJson(const nlohmann::json &json);
};

} // namespace arcane
