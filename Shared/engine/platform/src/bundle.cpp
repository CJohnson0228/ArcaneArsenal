#include "arcane/platform/bundle.h"

#include <miniz.h>
#include <picosha2.h>

#include <cstring>
#include <memory>

namespace arcane {

namespace {

constexpr const char *kManifestPath = "manifest.json";
constexpr const char *kContentPath = "content.json";

// Relative paths with '/' separators and no tricks: no "..", no absolute or drive paths,
// no backslashes, no control characters.
bool isSafePath(const std::string &path)
{
    if (path.empty() || path.size() > 255 || path.front() == '/' || path.back() == '/')
        return false;
    for (char c : path)
        if (c == '\\' || c == ':' || static_cast<unsigned char>(c) < 0x20)
            return false;
    std::size_t start = 0;
    while (start <= path.size()) {
        const std::size_t end = std::min(path.find('/', start), path.size());
        const std::string_view part(path.data() + start, end - start);
        if (part.empty() || part == "." || part == "..")
            return false;
        start = end + 1;
    }
    return true;
}

struct ZipReader
{
    mz_zip_archive zip{};
    bool open = false;
    ~ZipReader()
    {
        if (open)
            mz_zip_reader_end(&zip);
    }
};

struct ZipWriter
{
    mz_zip_archive zip{};
    bool open = false;
    ~ZipWriter()
    {
        if (open)
            mz_zip_writer_end(&zip);
    }
};

} // namespace

std::string sha256Hex(std::string_view bytes)
{
    return picosha2::hash256_hex_string(bytes.begin(), bytes.end());
}

std::string writeBundle(Manifest manifest, const std::map<std::string, std::string> &files)
{
    if (!files.contains(kContentPath))
        throw BundleError("a bundle needs content.json");

    manifest.files.clear();
    for (const auto &[path, bytes] : files) {
        if (path == kManifestPath)
            throw BundleError("manifest.json is written automatically");
        if (!isSafePath(path))
            throw BundleError("unsafe file path '" + path + "'");
        manifest.files[path] = sha256Hex(bytes);
    }
    if (const auto errors = manifest.validate(); !errors.empty())
        throw BundleError("invalid manifest: " + errors.front());

    const std::string manifestText = manifest.toJson().dump(2) + "\n";

    ZipWriter w;
    if (!mz_zip_writer_init_heap(&w.zip, 0, 64 * 1024))
        throw BundleError("couldn't start the zip");
    w.open = true;

    auto add = [&w](const std::string &path, const std::string &bytes) {
        if (!mz_zip_writer_add_mem(&w.zip, path.c_str(), bytes.data(), bytes.size(),
                                   MZ_DEFAULT_COMPRESSION))
            throw BundleError("couldn't add '" + path + "' to the zip");
    };
    add(kManifestPath, manifestText); // first, so tools can read it without unpacking everything
    for (const auto &[path, bytes] : files)
        add(path, bytes);

    void *buffer = nullptr;
    std::size_t size = 0;
    if (!mz_zip_writer_finalize_heap_archive(&w.zip, &buffer, &size))
        throw BundleError("couldn't finish the zip");
    std::string out(static_cast<const char *>(buffer), size);
    mz_free(buffer);
    return out;
}

Bundle readBundle(std::string_view zipBytes, const BundleLimits &limits)
{
    ZipReader r;
    if (!mz_zip_reader_init_mem(&r.zip, zipBytes.data(), zipBytes.size(), 0))
        throw BundleError("this isn't an Arcane Arsenal bundle (not a zip file)");
    r.open = true;

    const mz_uint count = mz_zip_reader_get_num_files(&r.zip);
    if (count > limits.maxFiles + 1)
        throw BundleError("the bundle has too many files");

    std::map<std::string, std::string> entries;
    std::size_t total = 0;
    for (mz_uint i = 0; i < count; ++i) {
        mz_zip_archive_file_stat st;
        if (!mz_zip_reader_file_stat(&r.zip, i, &st))
            throw BundleError("the bundle is damaged");
        if (mz_zip_reader_is_file_a_directory(&r.zip, i))
            continue;
        if (st.m_is_encrypted || !st.m_is_supported)
            throw BundleError("the bundle uses an unsupported zip feature");
        const std::string path = st.m_filename;
        if (!isSafePath(path))
            throw BundleError("the bundle contains an unsafe path: '" + path + "'");
        if (entries.contains(path))
            throw BundleError("the bundle lists '" + path + "' twice");
        if (st.m_uncomp_size > limits.maxFileBytes)
            throw BundleError("'" + path + "' is too large");
        total += static_cast<std::size_t>(st.m_uncomp_size);
        if (total > limits.maxTotalBytes)
            throw BundleError("the bundle is too large");

        std::string bytes(static_cast<std::size_t>(st.m_uncomp_size), '\0');
        if (!bytes.empty()
            && !mz_zip_reader_extract_to_mem(&r.zip, i, bytes.data(), bytes.size(), 0))
            throw BundleError("couldn't unpack '" + path + "' (the bundle may be damaged)");
        entries.emplace(path, std::move(bytes));
    }

    const auto manifestIt = entries.find(kManifestPath);
    if (manifestIt == entries.end())
        throw BundleError("the bundle has no manifest.json");

    Bundle bundle;
    try {
        bundle.manifest = Manifest::fromJson(nlohmann::json::parse(manifestIt->second));
    } catch (const nlohmann::json::exception &) {
        throw BundleError("manifest.json isn't valid JSON");
    } catch (const std::invalid_argument &e) {
        throw BundleError(e.what());
    }
    if (const auto errors = bundle.manifest.validate(); !errors.empty())
        throw BundleError("invalid manifest: " + errors.front());
    entries.erase(manifestIt);

    for (const auto &[path, hash] : bundle.manifest.files) {
        const auto it = entries.find(path);
        if (it == entries.end())
            throw BundleError("'" + path + "' is listed in the manifest but missing");
        if (sha256Hex(it->second) != hash)
            throw BundleError("'" + path + "' doesn't match its checksum (damaged or altered)");
    }
    for (const auto &[path, bytes] : entries)
        if (!bundle.manifest.files.contains(path))
            throw BundleError("'" + path + "' isn't listed in the manifest");

    bundle.files = std::move(entries);
    return bundle;
}

} // namespace arcane
