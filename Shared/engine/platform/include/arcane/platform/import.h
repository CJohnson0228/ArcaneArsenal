#pragma once

#include "arcane/platform/manifest.h"

#include <cstdint>
#include <functional>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace arcane {

// What the local library already has under an ID.
struct Installed
{
    std::int64_t revision = 0;
    std::string authorId;
    bool deleted = false; // a tombstone: it was here and the user deleted it
};

using InstalledLookup = std::function<std::optional<Installed>(const std::string &id)>;

enum class ImportStatus {
    New,             // not in the library
    Newer,           // same item, higher revision: an update
    Same,            // already have exactly this revision
    Older,           // the library has a newer revision
    DifferentAuthor, // same ID, different author: can only be imported as a copy
    Restore,         // the user deleted this item before; importing brings it back
};

std::string toString(ImportStatus status);

struct ImportPlan
{
    ImportStatus status = ImportStatus::New;
    bool ownedByMe = false;           // false: it arrives as a read-only snapshot (§7.5 rule 4)
    std::vector<Dependency> missing;  // needed and not installed, or installed too old
    std::vector<std::string> notes;   // plain-language lines for the Receive preview
    bool canImport = true;            // false only when importing would lose data
};

// Decides what importing this manifest would do. Pure: the caller does the actual import.
ImportPlan analyzeImport(const Manifest &manifest, const InstalledLookup &lookup,
                         std::string_view localAuthorId);

} // namespace arcane
