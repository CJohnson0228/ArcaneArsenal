#include <doctest/doctest.h>

#include "arcane/platform/import.h"

#include <map>

using namespace arcane;

namespace {

const std::string me = "author-me";
const std::string friendId = "author-friend";

Manifest item(const std::string &author, std::int64_t revision)
{
    Manifest m;
    m.kind = BundleKind::Pack;
    m.system = "dnd-5.2";
    m.id = "homebrew-pack";
    m.name = "My Homebrew";
    m.revision = revision;
    m.author = {author, author == me ? "Me" : "Sam"};
    m.license = "CC-BY-4.0";
    return m;
}

InstalledLookup library(std::map<std::string, Installed> items)
{
    return [items = std::move(items)](const std::string &id) -> std::optional<Installed> {
        const auto it = items.find(id);
        if (it == items.end())
            return std::nullopt;
        return it->second;
    };
}

} // namespace

TEST_CASE("new items from someone else arrive as snapshots")
{
    const auto plan = analyzeImport(item(friendId, 1), library({}), me);
    CHECK(plan.status == ImportStatus::New);
    CHECK_FALSE(plan.ownedByMe);
    CHECK(plan.canImport);
}

TEST_CASE("a higher revision is an update")
{
    const auto plan = analyzeImport(item(friendId, 4), library({{"homebrew-pack", {2, friendId, false}}}), me);
    CHECK(plan.status == ImportStatus::Newer);
}

TEST_CASE("an older copy of my own work can't overwrite my edits")
{
    const auto plan = analyzeImport(item(me, 2), library({{"homebrew-pack", {5, me, false}}}), me);
    CHECK(plan.status == ImportStatus::Older);
    CHECK(plan.ownedByMe);
    CHECK_FALSE(plan.canImport);
}

TEST_CASE("same ID by a different author is a copy, not an update")
{
    const auto plan = analyzeImport(item(friendId, 9), library({{"homebrew-pack", {1, me, false}}}), me);
    CHECK(plan.status == ImportStatus::DifferentAuthor);
}

TEST_CASE("deleted items can be restored")
{
    const auto plan = analyzeImport(item(friendId, 1), library({{"homebrew-pack", {1, friendId, true}}}), me);
    CHECK(plan.status == ImportStatus::Restore);
}

TEST_CASE("missing and too-old dependencies are listed")
{
    Manifest m = item(friendId, 1);
    m.dependsOn = {{"srd-5.2", 1}, {"other-pack", 3}, {"absent", 1}};
    const auto plan = analyzeImport(m, library({{"srd-5.2", {1, "wotc", false}}, {"other-pack", {2, friendId, false}}}), me);
    REQUIRE(plan.missing.size() == 2);
    CHECK(plan.missing[0].id == "other-pack");
    CHECK(plan.missing[1].id == "absent");
    CHECK(plan.canImport);
}
