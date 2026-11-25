#pragma once

#include "arcane/platform/manifest.h"

#include <map>
#include <stdexcept>
#include <string>
#include <string_view>

namespace arcane {

class BundleError : public std::runtime_error
{
public:
    using std::runtime_error::runtime_error;
};

// The contents of a .aa bundle: a zip with manifest.json, content.json and optional extra
// files (images…). Every file except the manifest is listed in manifest.files with its sha256.
struct Bundle
{
    Manifest manifest;
    std::map<std::string, std::string> files; // path -> bytes; always includes "content.json"
};

struct BundleLimits
{
    std::size_t maxFiles = 512;
    std::size_t maxFileBytes = 64u * 1024 * 1024;   // one image or content file
    std::size_t maxTotalBytes = 256u * 1024 * 1024; // whole bundle, uncompressed (zip bombs)
};

// Hex sha256 of some bytes.
std::string sha256Hex(std::string_view bytes);

// Builds the zip. Fills in manifest.files from `files` (any hashes already there are
// replaced) and validates the result. Throws BundleError.
std::string writeBundle(Manifest manifest, const std::map<std::string, std::string> &files);

// Opens and checks a zip: safe paths, size limits, a valid manifest, every listed file
// present with a matching hash, and no unlisted files. Throws BundleError with a readable
// message, so the Receive screen can show why a file was rejected.
Bundle readBundle(std::string_view zipBytes, const BundleLimits &limits = {});

} // namespace arcane
