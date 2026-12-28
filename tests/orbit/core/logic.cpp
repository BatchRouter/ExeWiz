#include "logic.hpp"
#include "model.hpp"

#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstring>
#include <ctime>
#include <iterator>
#include <limits>
#include <locale>
#include <numeric>
#include <random>
#include <sstream>
#include <stdexcept>
#include <utility>

namespace orbit {
namespace {
using Bytes = std::vector<std::uint8_t>;
constexpr std::size_t rgba = mediaHeader.size(), pcm = rgba + 256 * 4;

void require(bool ok, std::string_view reason) {
    if (!ok) throw std::runtime_error(std::string(reason));
}

void putSample(Bytes& bytes, std::size_t offset, int sample) {
    const auto bits = static_cast<std::uint16_t>(sample);
    bytes[offset] = static_cast<std::uint8_t>(bits);
    bytes[offset + 1] = static_cast<std::uint8_t>(bits >> 8);
}

int readSample(const Bytes& bytes, std::size_t offset) {
    const int bits = bytes[offset] | (int(bytes[offset + 1]) << 8);
    return bits >= 32768 ? bits - 65536 : bits;
}
} // namespace

Bytes makeMedia(std::uint32_t seed) {
    std::mt19937 random(seed);
    Bytes bytes(mediaSize);
    std::copy(mediaHeader.begin(), mediaHeader.end(), bytes.begin());
    for (int i = 0; i < 256; ++i) {
        const auto p = rgba + 4 * i;
        bytes[p] = seed ? random() & 255 : (i % 16) * 17;
        bytes[p + 1] = seed ? random() & 255 : (i / 16) * 17;
        bytes[p + 2] = seed ? random() & 255 : 255 - i;
        bytes[p + 3] = static_cast<std::uint8_t>(i);
        // Use the specified engine directly so the permutation agrees across C++ libraries.
        if (seed) std::swap(bytes[p + 3], bytes[rgba + 4 * (random() % (i + 1)) + 3]);
    }
    constexpr int edges[] = {-32768, 32767, -1, 1};
    for (int i = 0; i < 480; ++i) {
        int value = i < 4 ? edges[i] : std::abs(i % 48 - 24) * 2001 - 24012;
        if (seed && i >= 4) value = int(random() & 65535) - 32768;
        putSample(bytes, pcm + 2 * i, value);
        if (seed) {
            const auto other = pcm + 2 * (random() % (i + 1));
            std::swap(bytes[pcm + 2 * i], bytes[other]);
            std::swap(bytes[pcm + 2 * i + 1], bytes[other + 1]);
        }
    }
    return bytes;
}

bool transformMedia(Bytes& data) {
    if (data.size() != mediaSize) return false;
    for (auto p = rgba; p < pcm; p += 4) {
        for (auto c = p; c < p + 3; ++c)
            data[c] = static_cast<std::uint8_t>((data[c] * data[p + 3] + 127) / 255);
    }
    for (auto p = pcm; p < mediaSize; p += 2)
        putSample(data, p, readSample(data, p) / 2);
    return true;
}

namespace {
// The fixed 48-sample reference wave was evaluated independently at half gain.
constexpr int referenceWave[] = {
    12006, 11005, 10005, 9004, 8004, 7003, 6003, 5002, 4002, 3001, 2001, 1000,
    0, -1000, -2001, -3001, -4002, -5002, -6003, -7003, -8004, -9004, -10005, -11005,
    -12006, -11005, -10005, -9004, -8004, -7003, -6003, -5002, -4002, -3001, -2001, -1000,
    0, 1000, 2001, 3001, 4002, 5002, 6003, 7003, 8004, 9004, 10005, 11005
};

void verifyMedia(std::string_view id, std::uint32_t seed) {
    const auto input = makeMedia(seed);
    auto actual = input;
    require(transformMedia(actual) && actual.size() == mediaSize, "Expected 2000 output bytes");
    const auto checkByte = [&](std::size_t offset, int expected) {
        if (actual[offset] == expected) return;
        std::string location = "header";
        if (offset >= pcm) location = "sample " + std::to_string((offset - pcm) / 2);
        else if (offset >= rgba) {
            const auto pixel = (offset - rgba) / 4;
            location = "pixel (" + std::to_string(pixel % 16) + "," + std::to_string(pixel / 16)
                     + ") channel " + "RGBA"[offset % 4];
        }
        throw std::runtime_error("seed " + std::to_string(seed) + " " + location + " byte "
            + std::to_string(offset) + " expected " + std::to_string(expected)
            + " got " + std::to_string(actual[offset]));
    };
    for (std::size_t i = 0; i < rgba; ++i) checkByte(i, mediaHeader[i]);
    if (id == "G05") {
        std::array<bool, 256> seen{};
        for (auto p = rgba; p < pcm; p += 4) {
            const int alpha = input[p + 3];
            require(!seen[alpha], "Repeated alpha " + std::to_string(alpha));
            seen[alpha] = true;
            for (auto c = p; c < p + 3; ++c) {
                const int product = input[c] * alpha;
                checkByte(c, product / 255 + (product % 255 >= 128));
            }
            checkByte(p + 3, alpha);
        }
        return;
    }
    constexpr int edgeAnswers[] = {-16384, 16383, 0, 0};
    for (int i = 0; i < 480; ++i) {
        const auto p = pcm + 2 * i;
        // Decode the signed high byte independently of the production decoder.
        const int hi = input[p + 1];
        const int sample = (hi < 128 ? hi : hi - 256) * 256 + input[p];
        int half;
        if (id == "L03") half = int(std::trunc(sample * 0.5));
        else if (!seed) half = i < 4 ? edgeAnswers[i] : referenceWave[i % 48];
        else half = (sample < 0 ? -1 : 1) * (std::abs(sample) >> 1);
        const int encoded = half < 0 ? half + 65536 : half;
        checkByte(p, encoded % 256);
        checkByte(p + 1, encoded / 256);
    }
}

void checkTally(bool bounds) {
    Tally tally{parseLimit("999\n")};
    const auto expect = [&](int step, int count) {
        tally.change(step);
        if (tally.count != count)
            throw std::runtime_error("Step " + std::to_string(step) + " expected " +
                std::to_string(count) + " got " + std::to_string(tally.count));
    };
    if (!bounds) {
        expect(1, 1); expect(1, 2); expect(-1, 1); expect(0, 0);
        return;
    }
    expect(-1, 0);
    for (int i = 1; i <= 999; ++i) expect(1, i);
    expect(1, 999);
    expect(-1, 998);
    expect(2, 998); expect(-2, 998);
    expect(std::numeric_limits<int>::max(), 998);
    expect(std::numeric_limits<int>::min(), 998);
    require(verifyModel(), "Changed cap, invalid setting or timer wrap failed");
}

std::uint32_t bits(float value) {
    std::uint32_t raw;
    static_assert(sizeof(value) == sizeof(raw));
    std::memcpy(&raw, &value, sizeof(raw));
    return raw;
}

void checkArithmetic() {
    const auto shift = [](unsigned count, std::uint32_t& result) {
        if (count >= 32) return false;
        result = std::uint32_t{1} << count;
        return true;
    };
    volatile unsigned width = 32;
    std::uint32_t n = 0;
    require(shift(width - 1, n) && n == 0x80000000u && !shift(width, n), "Checked shift 31/32");
    volatile std::uint32_t maximum = UINT32_MAX;
    require(maximum + std::uint32_t{1} == 0, "Unsigned wrap");
    const auto fits = [](std::int32_t a, std::int32_t b) {
        const auto wide = std::int64_t(a) + b;
        return wide >= INT32_MIN && wide <= INT32_MAX;
    };
    require(!fits(INT32_MAX, 1) && !fits(INT32_MIN, -1) && fits(-1, INT32_MAX), "Signed range guard");
    const auto divide = [](std::int32_t x, std::int32_t y, std::int32_t& result) {
        if (y == 0 || (x == INT32_MIN && y == -1)) return false;
        result = x / y;
        return true;
    };
    std::int32_t quotient = 0;
    require(!divide(INT32_MIN, -1, quotient) && !divide(1, 0, quotient)
            && divide(-7, 3, quotient) && quotient == -2 && -7 % 3 == -1, "Checked signed division");
    Bytes word(2);
    putSample(word, 0, -32767);
    require(word == Bytes{1, 128} && readSample(word, 0) == -32767, "Little-endian signed conversion");

    volatile float one = 1.0f, halfUlp = 0x1p-24f, minNormal = 0x1p-126f;
    volatile float odd = 0x1.000002p0f, negativeZero = -0.0f;
    require(bits(one + halfUlp) == 0x3f800000 && bits(odd + halfUlp) == 0x3f800002, "Round-to-even ties");
    require(bits(minNormal * 0.5f) == 0x00400000, "Subnormal flushed");
    require(bits(negativeZero * one) == 0x80000000, "Lost signed zero");
    volatile float infinity = std::numeric_limits<float>::infinity();
    require(std::isinf(infinity) && std::isnan(infinity - infinity), "Infinity / NaN classification");
    volatile double a = 1.0 + 0x1p-27, b = 1.0 - 0x1p-27;
    volatile double product = a * b;
    require(std::fma(a, b, -1.0) == -0x1p-54 && product - 1 == 0 && !std::signbit(product - 1),
            "Fused versus separately rounded product");
    volatile float two = 2.0f;
    require(bits(std::sqrt(two)) == 0x3fb504f3, "sqrt(2) exceeded 0 ULP");
    volatile double fraction = -3.75;
    require(int(fraction) == -3 && std::round(fraction) == -4, "Truncation versus rounding");
}

std::uint32_t squares(Bytes::const_iterator begin, Bytes::const_iterator end) {
    if (begin == end) return 0;
    if (end - begin == 1) return *begin * *begin;
    const auto middle = begin + (end - begin) / 2;
    return squares(begin, middle) + squares(middle, end);
}

void checkCollections(std::uint32_t seed) {
    for (int run = 0; run < 2; ++run) {
        int calls = 0;
        auto probe = [&] { ++calls; return true; };
        volatile bool yes = true, no = false;
        require(!(no && probe()) && calls == 0, "AND failed to short circuit");
        require((yes || probe()) && calls == 0, "OR failed to short circuit");
        require((yes && probe()) && calls == 1, "AND closure not called once");
        require((no || probe()) && calls == 2, "OR closure not called twice");
    }
    constexpr int sizes[] = {0, 1, 15, 16, 17, 31, 32, 33};
    constexpr unsigned answers[] = {0, 1, 1240, 1496, 1785, 10416, 11440, 12529};
    for (std::size_t i = 0; i < std::size(sizes); ++i) {
        Bytes values(sizes[i]);
        std::iota(values.begin(), values.end(), 1);
        require(squares(values.begin(), values.end()) == answers[i], "Recursive sum of squares");
        std::reverse(values.begin(), values.end());
        require(squares(values.begin(), values.end()) == answers[i], "Reversed sum of squares");
    }
    Bytes values(32768);
    std::array<int, 256> counts{};
    std::mt19937 random(seed);
    for (auto& value : values) {
        value = static_cast<std::uint8_t>(random());
        ++counts[value];
    }
    std::sort(values.begin(), values.end());
    auto cursor = values.begin();
    for (std::size_t i = 0; i < counts.size(); ++i)
        for (int j = 0; j < counts[i]; ++j)
            require(*cursor++ == i, "Seeded sort lost order or duplicates");
}

// Return the first malformed byte's offset, or the end of the input on success.
std::size_t decode(std::string_view text, std::u32string& out) {
    for (std::size_t i = 0; i < text.size();) {
        const auto start = i;
        const auto lead = static_cast<unsigned char>(text[i++]);
        if (lead < 0x80) { out += lead; continue; }
        if (lead < 0xc2 || lead > 0xf4) return start;
        const int extra = lead < 0xe0 ? 1 : lead < 0xf0 ? 2 : 3;
        char32_t cp = lead & (0x3f >> extra);
        for (int j = 0; j < extra; ++j) {
            if (i == text.size() || (text[i] & 0xc0) != 0x80) return start;
            cp = (cp << 6) | (text[i++] & 0x3f);
        }
        if ((extra == 2 && cp < 0x800) || (extra == 3 && cp < 0x10000) ||
            (cp >= 0xd800 && cp <= 0xdfff) || cp > 0x10ffff) return start;
        out += cp;
    }
    return text.size();
}

std::string encode(const std::u32string& scalars) {
    std::string result;
    for (auto cp : scalars) {
        if (cp <= 0x7f) { result += static_cast<char>(cp); continue; }
        const int n = cp < 0x800 ? 1 : cp < 0x10000 ? 2 : 3;
        const unsigned prefix[] = {0, 0xc0, 0xe0, 0xf0};
        result += static_cast<char>(prefix[n] | (cp >> (6 * n)));
        for (int j = n - 1; j >= 0; --j)
            result += static_cast<char>(0x80 | ((cp >> (6 * j)) & 0x3f));
    }
    return result;
}

// Unicode canonical Hangul decomposition uses a regular 19 x 21 x 28 grid.
std::u32string decomposeHangul(char32_t syllable) {
    const auto index = syllable - 0xac00;
    std::u32string jamo{0x1100 + index / 588, 0x1161 + index / 28 % 21};
    if (index % 28) jamo += 0x11a7 + index % 28;
    return jamo;
}

bool checkText() {
    constexpr char bytes[] = u8"e\u0301\U0001f642\u05d0\0Z";
    const std::string_view text(bytes, sizeof(bytes) - 1);
    std::u32string scalars;
    require(decode(text, scalars) == text.size() && scalars == std::u32string(U"e\u0301\U0001f642\u05d0\0Z", 6)
        && encode(scalars) == text && scalars.at(2) == 0x1f642 && text.at(9) == 0,
        "UTF-8 scalar indices, embedded NUL or byte round trip");
    for (const auto* malformed : {"\xc0\xaf", "\x80", "\xe0\x80\x80", "\xed\xa0\x80",
                                 "\xf0\x9f", "\xf0\x80\x80\x80", "\xf4\x90\x80\x80", "\xff"}) {
        scalars.clear();
        require(decode(std::string("A\xc3\xa9") + malformed, scalars) == 3, "Expected invalid UTF-8 at byte 3");
    }
    require(decomposeHangul(0xac00) == U"\u1100\u1161"
        && decomposeHangul(0xac01) == U"\u1100\u1161\u11a8"
        && decomposeHangul(0xd7a3) == U"\u1112\u1175\u11c2", "Hangul NFD vectors");
    for (const auto* name : {"C.UTF-8", "en_US.UTF-8", ".UTF-8"}) {
        std::locale locale;
        try { locale = std::locale(name); }
        catch (const std::runtime_error&) { continue; }
        const auto& cases = std::use_facet<std::ctype<wchar_t>>(locale);
        require(cases.tolower(L'\u00c5') == L'\u00e5' && cases.toupper(L'\u03c3') == L'\u03a3',
                "Unicode case conversion mismatch");
        return true;
    }
    return false;
}

// A deliberately narrow JSON schema: one UTF-8 key, with [null, true, uint64] as its value.
using Record = std::pair<std::string, std::uint64_t>;

std::string serialize(const Record& record) {
    std::string out = "{\"";
    for (unsigned char c : record.first) {
        require(c >= 0x20, "Control character in key");
        if (c == '"' || c == '\\') out += '\\';
        out += static_cast<char>(c);
    }
    return out + "\":[null,true," + std::to_string(record.second) + "]}";
}

bool deserialize(std::string_view text, Record& record) {
    if (text.substr(0, 2) != "{\"") return false;
    text.remove_prefix(2);
    std::string key;
    while (!text.empty() && text.front() != '"') {
        if (static_cast<unsigned char>(text.front()) < 0x20) return false;
        if (text.front() == '\\') {
            text.remove_prefix(1);
            if (text.empty() || (text.front() != '"' && text.front() != '\\')) return false;
        }
        key += text.front();
        text.remove_prefix(1);
    }
    std::u32string decoded;
    constexpr std::string_view fields = "\":[null,true,";
    if (decode(key, decoded) != key.size() || text.substr(0, fields.size()) != fields) return false;
    text.remove_prefix(fields.size());
    if (text.size() < 3 || text.substr(text.size() - 2) != "]}") return false;
    text.remove_suffix(2);
    if (text.size() > 1 && text.front() == '0') return false;
    std::uint64_t value = 0;
    const auto end = text.data() + text.size();
    const auto parsed = std::from_chars(text.data(), end, value);
    if (parsed.ec != std::errc{} || parsed.ptr != end) return false;
    record = {std::move(key), value};
    return true;
}

void checkJson() {
    const Record original{u8"\u00c5\u96ea\U0001f9ed", 9007199254740993ULL};
    Record result;
    const auto wire = serialize(original);
    require(wire == u8"{\"\u00c5\u96ea\U0001f9ed\":[null,true,9007199254740993]}"
            && deserialize(wire, result) && result == original, "Unicode key or uint64 precision lost");
    const Record escaped{"quote\"slash\\", UINT64_MAX};
    require(deserialize(serialize(escaped), result) && result == escaped, "Escaped key or uint64 maximum");
    for (const auto* bad : {"{", "{\"x\":[null,true,]}", "{\"x\":[null,true,01]}",
             "{\"x\":[null,true,18446744073709551616]}", "{\"x\":[null,true,3]}x",
             "{\"\\x\":[null,true,0]}", "{\"\xff\":[null,true,1]}", "{\"x\":[nil,true,9]}"}) {
        require(!deserialize(bad, result), "Malformed record accepted");
    }
}

struct Comma : std::numpunct<char> {
    char do_decimal_point() const override { return ','; }
};

std::tm utc(std::time_t timestamp) {
    std::tm result{};
#ifdef _WIN32
    require(gmtime_s(&result, &timestamp) == 0, "UTC conversion failed");
#else
    require(gmtime_r(&timestamp, &result) != nullptr, "UTC conversion failed");
#endif
    return result;
}

// New York fixture for 2024. The switch is 07:00 UTC on the second Sunday of March
// and 06:00 UTC on the first Sunday of November. Never change the process's time zone.
std::tm eastern2024(std::time_t seconds) {
    auto t = utc(seconds);
    const auto afterSunday = [&](int firstDay, int hour) {
        const int sunday = t.tm_mday - t.tm_wday;
        return sunday >= firstDay && (sunday >= firstDay + 7 || t.tm_wday || t.tm_hour >= hour);
    };
    const bool dst = (t.tm_mon > 2 || (t.tm_mon == 2 && afterSunday(8, 7))) &&
                     (t.tm_mon < 10 || (t.tm_mon == 10 && !afterSunday(1, 6)));
    return utc(seconds - (dst ? 4 : 5) * 3600);
}

void checkTime() {
    const auto leap = utc(1709164800);
    require(leap.tm_year == 124 && leap.tm_mon == 1 && leap.tm_mday == 29 && leap.tm_hour == 0
        && utc(1709164800 + 86400).tm_mon == 2, "UTC leap day rollover");
    const auto spring = eastern2024(1710053999), autumn = eastern2024(1730613599);
    require(spring.tm_hour == 1 && spring.tm_min == 59 && spring.tm_sec == 59 &&
            eastern2024(1710054000).tm_hour == 3, "US Eastern spring gap");
    require(autumn.tm_hour == 1 && autumn.tm_min == 59 && autumn.tm_sec == 59 &&
            eastern2024(1730613600).tm_hour == 1 && eastern2024(1730613600).tm_min == 0, "US Eastern fold");
    const auto classic = std::locale::classic();
    const std::locale comma(classic, new Comma);
    std::stringstream a, b;
    a.imbue(classic);
    b.imbue(comma);
    a << 1234.5;
    b << 1234.5;
    require(a.str() == "1234.5" && b.str() == "1234,5", "Decimal separator isolation");
    const std::string x = "Z", y = "a";
    require(classic(x, y) && !classic(y, x) && !classic(x, x), "Classic locale collation");
    Trial trial;
    trial.begin(100);
    trial.update(100.5);
    trial.update(99);
    trial.update(100.5);
    trial.update(101);
    require(trial.intervals == std::vector<double>{500, 500}, "Backward or repeated time corrupted timing");
}
} // namespace

Check checkLogic(std::string_view id, std::uint32_t seed) {
    Check result{std::string(id), "pass", "", ""};
    try {
        if (id == "L01" || id == "L02") {
            result.expected = id == "L01" ? "Add twice, undo, reset" : "Clamp at 0 and 999 and ignore invalid actions";
            checkTally(id == "L02");
            result.observed = id == "L01" ? "Counts 1, 2, 1, 0" : "Both bounds and four invalid steps checked";
        } else if (id == "G05" || id == "A01" || id == "L03") {
            result.expected = id == "G05" ? "All 256 RGBA values, integer nearest rounding" :
                id == "A01" ? "960 bytes of half-gain mono S16LE" : "480 signed halves truncated toward zero";
            const auto variation = seed ? seed : 0x4f524254u;
            verifyMedia(id, 0);
            verifyMedia(id, variation);
            result.observed = std::string(id == "G05" ? "512 pixels" : "960 signed samples") +
                " and both headers matched, seeds 0 and " + std::to_string(variation);
        } else if (id == "L04") {
            result.expected = "Checked integer operations and strict IEEE 754 results";
            checkArithmetic();
            result.observed = "Shift, overflow, S16LE, tie rounding, signed zero, subnormal, NaN, infinity, FMA, sqrt and cast matched";
        } else if (id == "L05") {
            result.expected = "Golden sums, short circuit and seeded sort with duplicates";
            checkCollections(seed);
            result.observed = "Eight sizes, reversal, two closure runs and 32768 sorted bytes matched";
        } else if (id == "L06") {
            result.expected = "UTF-8 round trip and rejection, Hangul NFD and Latin/Greek case";
            if (checkText()) result.observed = "Six scalars, eight malformed sequences, three NFD and two case vectors matched";
            else {
                result.status = "blocked";
                result.observed = "UTF-8 and Hangul NFD checked, Unicode case needs a UTF-8 locale";
            }
        } else if (id == "L07") {
            result.expected = "Nested JSON record and malformed inputs";
            checkJson();
            result.observed = "Typed UTF-8 key, null, boolean, uint64 and escapes preserved, eight malformed records rejected";
        } else if (id == "L08") {
            result.expected = "UTC leap day, Eastern DST, decimal and collation facets, clock rollback";
            checkTime();
            result.observed = "2024 Eastern boundary fixtures, dot/comma locales, classic ordering and injected rollback matched";
        } else if (id == "L09") {
            result.expected = "Version 1 vectors across independently built languages and profiles";
            checkCollections(seed);
            checkArithmetic();
            verifyMedia("A01", 0);
            result.status = "blocked";
            result.observed = "Local C++ vectors matched. External cross-language and build comparison required";
        } else {
            result.status = "pending";
            result.expected = "Recognized logic or media case";
            result.observed = "Outside this module";
        }
    } catch (const std::exception& error) {
        result.status = "fail";
        result.observed = error.what();
    } catch (...) {
        result.status = "fail";
        result.observed = "Unexpected logic check error";
    }
    return result;
}
} // namespace orbit
