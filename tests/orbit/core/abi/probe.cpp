#include "probe.hpp"
#include "caller.h"
#include "provider.h"
#include "generated.hpp"

#include <array>
#include <filesystem>
#include <future>
#include <memory>
#include <stdexcept>
#include <thread>
#include <typeinfo>
#include <vector>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <dlfcn.h>
#ifdef __APPLE__
#include <mach-o/dyld.h>
#endif
#endif

namespace orbit {
namespace {
namespace fs = std::filesystem;

class Library {
#ifdef _WIN32
    HMODULE handle = nullptr;
    auto symbol(const char *name) const { return GetProcAddress(handle, name); }
#else
    void *handle = nullptr;
    auto symbol(const char *name) const { return dlsym(handle, name); }
#endif
public:
    Library() {
#ifdef _WIN32
        std::wstring path(32768, L'\0');
        auto length = GetModuleFileNameW(nullptr, path.data(), static_cast<DWORD>(path.size()));
        if (!length || length >= path.size()) throw std::runtime_error("executable path unavailable");
        path.resize(length);
        auto file = fs::path(path).parent_path() / ORBIT_LIBRARY;
        handle = LoadLibraryExW(file.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
#else
#ifdef __ANDROID__
        // Android's native loader resolves packaged libraries within the app namespace.
        const fs::path file = ORBIT_LIBRARY;
#elif defined(__APPLE__)
        std::uint32_t length = 0;
        _NSGetExecutablePath(nullptr, &length);
        std::vector<char> path(length);
        if (!length || _NSGetExecutablePath(path.data(), &length)) throw std::runtime_error("executable path unavailable");
        const auto file = fs::canonical(path.data()).parent_path() / ORBIT_LIBRARY;
#else
        const auto file = fs::read_symlink("/proc/self/exe").parent_path() / ORBIT_LIBRARY;
#endif
        handle = dlopen(file.c_str(), RTLD_NOW | RTLD_LOCAL);
#endif
        if (!handle) throw std::runtime_error("cannot load " ORBIT_LIBRARY);
    }
    Library(const Library &) = delete;
    Library &operator=(const Library &) = delete;
    ~Library() {
#ifdef _WIN32
        FreeLibrary(handle);
#else
        dlclose(handle);
#endif
    }
    const Extension &open() const {
        auto entry = reinterpret_cast<OpenExtension>(symbol("orbit_extension_v1"));
        if (!entry) throw std::runtime_error("missing orbit_extension_v1");
        if (symbol("orbit_private_invoke")) throw std::runtime_error("internal symbol exported");
        const Extension *api = entry();
        if (!api || api->version != 1 || !api->operations || !api->check_caller || !api->invoke)
            throw std::runtime_error("incompatible extension interface");
        return *api;
    }
};

struct Context {
    const Operations &service;
    std::thread::id origin;
    int offset = 7;
    int calls = 0;
    bool worker = false;
};

extern "C" int reenter(void *opaque, int value) noexcept {
    Context &context = *static_cast<Context *>(opaque);
    if (context.worker != (context.origin != std::this_thread::get_id()) || ++context.calls != value)
        return -2;
    return context.service.add(context.offset, value);
}

void callbacks(const Operations &api, bool retained) {
    Slot slot{};
    std::array<int,3> outputs{};
    {
        Context context{api, std::this_thread::get_id()};
        context.worker = retained;
        api.bind(&slot, reenter, &context);
        auto dispatch = [&] {
            for (int i = 0; i < 3; ++i) outputs[i] = api.dispatch(&slot, i + 1);
        };
        if (retained) {
            std::vector<std::vector<int>> pressure(128, std::vector<int>(256, 7));
            std::thread worker(dispatch);
            worker.join();
            if (pressure.back().back() != 7) throw std::runtime_error("allocation pressure");
        } else dispatch();
        api.bind(&slot, nullptr, nullptr);
        if (slot.function || slot.context || context.calls != 3 || outputs != std::array<int,3>{8,9,10})
            throw std::runtime_error(retained ? "retained callback" : "synchronous callback");
    }
    if (api.dispatch(&slot, 4) != -1) throw std::runtime_error("callback survived unregister");
}

void checkABI(const Extension &ext) {
    if (auto error = ext.check_caller(ext.operations)) throw std::runtime_error(std::string("C to C: ") + error);
    if (auto error = check_calls(ext.operations)) throw std::runtime_error(std::string("C++ to C: ") + error);
    if (auto error = ext.check_caller(&provider)) throw std::runtime_error(std::string("C to C++: ") + error);
    callbacks(*ext.operations, false);
    callbacks(*ext.operations, true);
}

struct Trace {
    int &order;
    int digit;
    ~Trace() { order = order * 10 + digit; }
};

struct Tag { virtual ~Tag() = default; };
struct Answer : Tag { int value = scale(21); };

extern "C" int recover(void *opaque, int fail) noexcept {
    auto &order = *static_cast<int *>(opaque);
    try {
        Trace outer{order, 2};
        Trace inner{order, 1};
        if (fail) throw 17;
        return scale(21);
    } catch (int status) {
        return status;
    } catch (...) {
        return -1;
    }
}

void checkRuntime(const Extension &ext) {
    int order = 0;
    if (ext.invoke(recover, &order, 1) != 17 || order != 12)
        throw std::runtime_error("exception status or cleanup order");
    order = 0;
    if (ext.invoke(recover, &order, 0) != 42 || order != 12)
        throw std::runtime_error("post-exception recovery");
    const auto origin = std::this_thread::get_id();
    auto task = std::async(std::launch::async, [origin]() -> std::unique_ptr<Tag> {
        if (std::this_thread::get_id() == origin) throw std::runtime_error("deferred task");
        return std::make_unique<Answer>();
    });
    auto result = task.get();
    auto *answer = dynamic_cast<Answer *>(result.get());
    if (!answer || typeid(*result) != typeid(Answer) || answer->value != 42 || scale(1.25) != 2.5)
        throw std::runtime_error("generated template, async ownership or RTTI");
}
} // namespace

Check checkExtension(std::string_view id) {
    const bool abi = id == "B09";
    Check row{std::string(id), "fail", abi ? "C and C++ agree in both directions across a native library"
                                          : "Generated templates, RTTI, async ownership and exception recovery", ""};
    try {
        Library library;
        const auto &api = library.open();
        if (abi) {
            checkABI(api);
            row.observed = "C/C, C++/C, C/C++: record 24, offsets 0/8/16, pointer/long/size_t 8/" +
                std::to_string(sizeof(long)) + "/8, sums 55/50, float4, guarded 4100ff, free once, "
                "sync and worker callbacks 8/9/10 drained, private symbol hidden";
        } else {
            checkRuntime(api);
            row.observed = "C boundary status 17, inner then outer cleanup, retry 42, generated int/double, "
                           "async RTTI. C++17 has no standard general reflection or managed GC";
        }
        row.status = "pass";
    } catch (const std::exception &error) {
        row.observed = error.what();
    }
    return row;
}
}
