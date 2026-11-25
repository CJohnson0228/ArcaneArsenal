#include "arcane/platform/import.h"

namespace arcane {

std::string toString(ImportStatus status)
{
    switch (status) {
    case ImportStatus::New:
        return "new";
    case ImportStatus::Newer:
        return "newer";
    case ImportStatus::Same:
        return "same";
    case ImportStatus::Older:
        return "older";
    case ImportStatus::DifferentAuthor:
        return "different-author";
    case ImportStatus::Restore:
        return "restore";
    }
    return "new";
}

ImportPlan analyzeImport(const Manifest &manifest, const InstalledLookup &lookup,
                         std::string_view localAuthorId)
{
    ImportPlan plan;
    plan.ownedByMe = !localAuthorId.empty() && manifest.author.id == localAuthorId;

    const auto existing = lookup ? lookup(manifest.id) : std::nullopt;
    if (!existing) {
        plan.status = ImportStatus::New;
    } else if (existing->authorId != manifest.author.id) {
        plan.status = ImportStatus::DifferentAuthor;
        plan.notes.emplace_back("You already have a different item with this ID by another "
                                "author. It will be imported as a separate copy.");
    } else if (existing->deleted) {
        plan.status = ImportStatus::Restore;
        plan.notes.emplace_back("You deleted this before. Importing brings it back.");
    } else if (manifest.revision > existing->revision) {
        plan.status = ImportStatus::Newer;
        plan.notes.emplace_back("Updates your copy from revision "
                                + std::to_string(existing->revision) + " to "
                                + std::to_string(manifest.revision) + ".");
    } else if (manifest.revision == existing->revision) {
        plan.status = ImportStatus::Same;
        plan.notes.emplace_back("You already have this exact version.");
    } else {
        plan.status = ImportStatus::Older;
        // Replacing your own newer work with an older copy would lose edits.
        plan.canImport = !plan.ownedByMe;
        plan.notes.emplace_back(plan.ownedByMe
                                    ? "Your copy is newer (revision "
                                          + std::to_string(existing->revision)
                                          + "). Importing this older version isn't allowed, "
                                            "so your edits can't be lost."
                                    : "Your copy is newer (revision "
                                          + std::to_string(existing->revision)
                                          + "). Importing replaces it with this older one.");
    }

    if (!plan.ownedByMe)
        plan.notes.emplace_back("Made by " + (manifest.author.name.empty() ? std::string("someone else")
                                                                            : manifest.author.name)
                                + ". It arrives read-only; you can make your own copy to edit.");

    for (const auto &dep : manifest.dependsOn) {
        const auto have = lookup ? lookup(dep.id) : std::nullopt;
        if (!have || have->deleted || have->revision < dep.minRevision)
            plan.missing.push_back(dep);
    }
    if (!plan.missing.empty())
        plan.notes.emplace_back("Needs " + std::to_string(plan.missing.size())
                                + " item(s) you don't have yet. It can be imported, but won't "
                                  "work fully until they are.");
    return plan;
}

} // namespace arcane
