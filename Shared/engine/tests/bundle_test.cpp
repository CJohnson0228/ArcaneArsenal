#include <doctest/doctest.h>

#include "arcane/platform/bundle.h"

#include <miniz.h>

using namespace arcane;

namespace {

Manifest sampleManifest()
{
    Manifest m;
    m.kind = BundleKind::Character;
    m.system = "dnd-5.2";
    m.id = "6f1c2a9e-8f2b-4b55-9a3e-0c1d2e3f4a5b";
    m.name = "Thorin";
    m.revision = 3;
    m.author = {"a1b2c3d4-0000-4000-8000-000000000001", "Chris"};
    m.license = "proprietary";
    m.dependsOn = {{"srd-5.2", 1}};
    m.extra["futureField"] = 42;
    return m;
}

// A zip built by hand, to test files our writer would never produce.
std::string rawZip(const std::map<std::string, std::string> &entries)
{
    mz_zip_archive zip{};
    REQUIRE(mz_zip_writer_init_heap(&zip, 0, 0));
    for (const auto &[path, bytes] : entries)
        REQUIRE(mz_zip_writer_add_mem(&zip, path.c_str(), bytes.data(), bytes.size(), 0));
    void *buf = nullptr;
    size_t size = 0;
    REQUIRE(mz_zip_writer_finalize_heap_archive(&zip, &buf, &size));
    std::string out(static_cast<char *>(buf), size);
    mz_free(buf);
    mz_zip_writer_end(&zip);
    return out;
}

} // namespace

TEST_CASE("sha256 matches a known vector")
{
    CHECK(sha256Hex("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
}

TEST_CASE("a bundle round-trips, including unknown manifest fields")
{
    const std::string content = R"({"build":{"level":3}})";
    const std::string png(300, '\x89');
    const auto zip = writeBundle(sampleManifest(), {{"content.json", content}, {"images/portrait.png", png}});

    const Bundle b = readBundle(zip);
    CHECK(b.manifest.name == "Thorin");
    CHECK(b.manifest.revision == 3);
    CHECK(b.manifest.kind == BundleKind::Character);
    CHECK(b.manifest.author.name == "Chris");
    REQUIRE(b.manifest.dependsOn.size() == 1);
    CHECK(b.manifest.dependsOn[0].id == "srd-5.2");
    CHECK(b.manifest.extra.at("futureField") == 42);
    CHECK(b.files.at("content.json") == content);
    CHECK(b.files.at("images/portrait.png") == png);
    CHECK(b.manifest.files.at("content.json") == sha256Hex(content));
}

TEST_CASE("writing refuses bad input")
{
    CHECK_THROWS_AS(writeBundle(sampleManifest(), {{"images/a.png", "x"}}), BundleError);
    CHECK_THROWS_AS(writeBundle(sampleManifest(), {{"content.json", "{}"}, {"../evil", "x"}}), BundleError);
    Manifest noName = sampleManifest();
    noName.name.clear();
    CHECK_THROWS_WITH_AS(writeBundle(noName, {{"content.json", "{}"}}), doctest::Contains("name"), BundleError);
}

TEST_CASE("reading rejects damaged, altered and unsafe bundles")
{
    const auto good = writeBundle(sampleManifest(), {{"content.json", "{}"}});
    const std::string manifestText = readBundle(good).manifest.toJson().dump();

    CHECK_THROWS_WITH_AS(readBundle("not a zip"), doctest::Contains("not a zip"), BundleError);
    CHECK_THROWS_WITH_AS(readBundle(rawZip({{"content.json", "{}"}})), doctest::Contains("no manifest"), BundleError);
    CHECK_THROWS_WITH_AS(readBundle(rawZip({{"manifest.json", manifestText}, {"content.json", "{\"x\":1}"}})),
                         doctest::Contains("checksum"), BundleError);
    CHECK_THROWS_WITH_AS(readBundle(rawZip({{"manifest.json", manifestText}})), doctest::Contains("missing"), BundleError);
    CHECK_THROWS_WITH_AS(readBundle(rawZip({{"manifest.json", manifestText}, {"content.json", "{}"}, {"extra.txt", "x"}})),
                         doctest::Contains("isn't listed"), BundleError);
    CHECK_THROWS_WITH_AS(readBundle(rawZip({{"manifest.json", manifestText}, {"content.json", "{}"}, {"../x", "x"}})),
                         doctest::Contains("unsafe"), BundleError);
    CHECK_THROWS_WITH_AS(readBundle(rawZip({{"manifest.json", "{nope"}, {"content.json", "{}"}})),
                         doctest::Contains("valid JSON"), BundleError);
}

TEST_CASE("size limits stop zip bombs")
{
    const auto zip = writeBundle(sampleManifest(), {{"content.json", std::string(100000, ' ')}});
    BundleLimits tight;
    tight.maxFileBytes = 1000;
    CHECK_THROWS_WITH_AS(readBundle(zip, tight), doctest::Contains("too large"), BundleError);
}

TEST_CASE("bundles from a newer app version say so")
{
    nlohmann::json j = sampleManifest().toJson();
    j["format"] = 99;
    j["files"] = {{"content.json", sha256Hex("{}")}};
    CHECK_THROWS_WITH_AS(readBundle(rawZip({{"manifest.json", j.dump()}, {"content.json", "{}"}})),
                         doctest::Contains("newer version"), BundleError);
}
