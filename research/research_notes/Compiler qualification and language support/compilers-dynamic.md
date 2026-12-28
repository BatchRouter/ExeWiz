# Native compilation for dynamic languages

## Which JavaScript and TypeScript paths merit a trial?

### Takeaway

Test [Bun 1.5 AOT](https://bun.com/docs/compiler/aot) first on all six hosts. Keep [Hermes native compilation](https://github.com/meta/hermes/blob/52d6dce79baaf16e97acff951c3d040ea0c48c5d/README.md#native-compilation) as a second experiment for code with a small host interface. The [existing six-host results](../../reports/Testing%20native%20EWZ%20applications.md) cover Node execution only.

### Cited Findings

- [Node SEA](https://nodejs.org/api/single-executable-applications.html) puts a script in the Node executable. Snapshots and code caches still rely on V8. [Bun distinguishes two commands](https://bun.com/docs/compiler). Stable `bun build --compile` embeds JavaScript and uses the runtime JIT. [Bytecode caching](https://bun.com/docs/compiler/bytecode) changes startup work. Neither route proves ahead-of-time (AOT) native application code.
- [Bun 1.5](https://bun.com/blog/bun-v1.5) adds experimental `bun compile`, equivalent to `bun build --compile --aot`. It compiles reachable functions, including dependencies, to machine code and attaches them to a Bun runtime. The [AOT guide](https://bun.com/docs/compiler/aot) lists Windows, Linux and macOS on x64 and ARM64, building for the current host only. The [release files](https://github.com/oven-sh/bun/releases/tag/bun-v1.5.0) include those six host tools. Type checking skips JavaScript and can skip some TypeScript. Runtime property lookup alone does not imply interpretation.
- Bun can still **interpret** code from strings and external files. Replacing built-in methods can fail. Environment reads and file locations can change. [Compatibility notes](https://bun.com/docs/compiler/compatibility) describe these cases. [Strict mode](https://bun.com/docs/runtime/code-generation-from-strings) blocks code from strings and outside the compiled program. [Trimming](https://bun.com/docs/compiler/size) can remove the parser and interpreter. Calls to `Bun.build` can retain compiler machinery. [Bun's license](https://github.com/oven-sh/bun/blob/bun-v1.5.0/LICENSE.md) covers MIT code and identifies statically linked LGPL components, including JavaScriptCore. Review notices, source and relinking obligations before distributing tools or runtime copies.
- [Hermes](https://github.com/meta/hermes/blob/52d6dce79baaf16e97acff951c3d040ea0c48c5d/README.md) distinguishes ordinary bytecode, JIT and `shermes -O -o hello hello.js`. The latter can compile both untyped and typed JavaScript to native code without interpreting it. Mixed modes and runtime compilation remain possible. TypeScript support varies by mode. The [build guide](https://github.com/meta/hermes/blob/52d6dce79baaf16e97acff951c3d040ea0c48c5d/doc/BuildingAndRunning.md) covers all three operating systems for Hermes generally. The [native tool](https://github.com/meta/hermes/blob/52d6dce79baaf16e97acff951c3d040ea0c48c5d/tools/shermes/CMakeLists.txt) needs a C toolchain and Hermes runtime libraries. [Hermes uses MIT](https://github.com/meta/hermes/blob/52d6dce79baaf16e97acff951c3d040ea0c48c5d/LICENSE).
- The usual [TypeScript toolchain](https://www.typescriptlang.org/docs/handbook/typescript-tooling-in-5-minutes.html) produces JavaScript. [AssemblyScript](https://www.assemblyscript.org/introduction.html) compiles a TypeScript variant to WebAssembly, outside the [source-only native design](../../reports/Native%20execution%20for%20ExeWiz.md).

### Inferences

Start with the unmodified [Tally JS entry](../../../tests/apps/js/src/main.mjs) and [SDK helper](../../../sdk/js/exewiz-sdk.mjs). Try `bun compile --trim --disallow-code-generation-from-strings=strict ./main.mjs --outfile tally` in a clean workspace, with a Windows output suffix where needed. Repeat with a typed entry. Exercise `node:fs`, `node:path`, environment, argument positions and little-endian Buffer operations. Keep package-supplied flags, external imports, disk code loading, runtime compilation, FFI, addons and Wasm out of the profile. For Hermes, start with the arithmetic and a reviewed SDK binding. Record every change needed to replace Node services.

### Gaps

No six-host EWZ AOT results for either route as of 21 December 2026. A general Hermes build does not establish a working native `shermes` toolchain on each architecture. Bun's documentation does not establish that a specific EWZ dependency graph is free of fallback paths, or that its first offline build works on each host.

## Which Python routes produce independent machine code?

### Takeaway

Trial a named [Codon v0.20.9](https://github.com/exaloop/codon/releases/tag/v0.20.9) subset on four hosts. Keep the existing [Python sample](../../../sdk/conformance/README.md) in the compatibility results. A compiled function can still depend on CPython for the rest of the application.

### Cited Findings

- [Nuitka](https://github.com/Nuitka/Nuitka/blob/develop/README.rst) translates modules to C, links `libpython` and supports mixing compiled and uncompiled code. [Standalone and onefile](https://nuitka.net/user-documentation/user-manual.html) solve distribution. The [AGPLv3 compiler](https://github.com/Nuitka/Nuitka/blob/develop/LICENSE.txt) has a [runtime exception](https://github.com/Nuitka/Nuitka/blob/develop/LICENSE-RUNTIME.txt) for qualifying output. It does not exempt redistribution of the compiler itself.
- [Cython embedding](https://cython.readthedocs.io/en/latest/src/tutorial/embedding.html) still initializes Python and imports the extension. [mypyc](https://mypyc.readthedocs.io/en/latest/introduction.html) compiles typed modules running on CPython. It [checks types at runtime and leaves standard library modules uncompiled](https://mypyc.readthedocs.io/en/latest/differences_from_python.html). Reuse either for native extensions in a compatibility profile. Check [Cython's Apache license](https://github.com/cython/cython/blob/master/LICENSE.txt) and [mypyc's MIT and component terms](https://github.com/python/mypy/blob/master/LICENSE) separately from CPython.
- [Codon's native build](https://github.com/exaloop/codon/blob/v0.20.9/docs/start/usage.md) can produce an executable, object or LLVM IR. Its [native library](https://github.com/exaloop/codon/blob/v0.20.9/docs/libraries/stdlib.md) works independently of CPython. `from python import …` [loads the Python runtime](https://github.com/exaloop/codon/blob/v0.20.9/docs/integrations/python/python-from-codon.md). Default [64-bit integers](https://github.com/exaloop/codon/blob/v0.20.9/docs/start/faq.md) differ from Python's arbitrary precision. The native regex engine omits backreferences and lookaround.
- [Release assets](https://github.com/exaloop/codon/releases/tag/v0.20.9) and the [pinned CI matrix](https://github.com/exaloop/codon/blob/v0.20.9/.github/workflows/ci.yml) cover Linux x64 and ARM64, macOS ARM64 and Windows x64. [Windows](https://github.com/exaloop/codon/blob/v0.20.9/docs/start/usage.md) needs Clang, lld-link, the MSVC and Windows SDK environment and discoverable runtime DLLs. [This release is Apache 2.0](https://github.com/exaloop/codon/blob/v0.20.9/LICENSE). Check each older version separately.

### Inferences

Try `codon build -release -exe -o tally main.py` with the [existing entry](../../../tests/apps/python/src/main.py) and [helper](../../../sdk/python/exewiz_sdk.py). Test `pathlib`, regex slot validation and `struct.pack_into`/`unpack_from` independently. If a library fails, record the failure and try a separate source variant with explicit little-endian arithmetic. Forbid CPython imports, JIT decorators, plugins and arbitrary native calls. Compare signed division, negative audio rounding and integer limits. Reject programs requiring unbounded integers unless an exact implementation passes.

### Gaps

No matching Windows ARM64 or Intel Mac kit in the pinned release. No claim about the feasibility of a source port. Individual Python library calls, the runtime library closure and the four local builds remain unverified.

## Which other routes qualify, and how should ExeWiz decide?

### Takeaway

Keep the [released Lua worker](../../../docs/portable.md) separate. Reserve new language names for dialects that can demonstrate native compilation and expose their limits.

### Cited Findings

- [Lua 5.4](https://www.lua.org/manual/5.4/manual.html#1) interprets bytecode. Even a [LuaJIT object file](https://luajit.org/running.html) can just hold bytecode. [Nelua](https://nelua.io/) is a distinct typed language with native compilation through [C and an MIT implementation](https://github.com/edubart/nelua-lang). Its compile-time Lua metaprogramming is an additional build trust boundary.
- [Ruby YJIT](https://docs.ruby-lang.org/en/master/jit/yjit_md.html) compiles lazily inside CRuby. [Natalie](https://github.com/natalie-lang/natalie#readme) offers an MIT-licensed experimental AOT compiler. Its executable mode restricts dynamic evaluation. The project tests macOS and Ubuntu and excludes Windows.
- [PHP OPcache](https://www.php.net/manual/en/function.opcache-compile-file.php) caches opcodes and has [optional JIT modes](https://www.php.net/manual/en/opcache.configuration.php). [KPHP](https://github.com/VKCOM/kphp#readme) compiles a subset to native code, with restrictions on calls by name, heterogeneous arrays and generators. Its README links macOS and Linux workflows and identifies GPLv3. Review linked runtime rights before distributing any pack.

### Inferences

Use the [native study](../../reports/Native%20execution%20for%20ExeWiz.md) and [qualification catalog](../../reports/EWZ%20platform%20qualification.md) to gate each compiler mode separately.

1. Build the identical reviewed source archive offline on each advertised physical architecture with pinned tools outside the package. Reject precompiled objects, bytecode, engines, scripts that run during the build and unapproved imports. A missing tool must stop the build.
2. Keep the compiler report, generated application code or symbol map, linked libraries, loaded modules and child-process trace. Verify the native process architecture. Exercise cold, hot, error and late-import paths with interpreter and JIT entry points instrumented to fail. Include an intentionally interpreted control to prove the detector works. A PE, ELF or Mach-O header alone cannot distinguish an engine from a compiled app.
3. Compare the [Tally contract](../../../sdk/conformance/README.md) and media bytes against fixed expected results, then repeat with an independent program. Reject dynamic code, hidden plugins, Wasm, emulation and any silent fallback. Report a pass only for the tested source profile, compiler version and host. Measure cold build, installed tool size, first output and repeated execution separately.

### Gaps

These are proposed tests. No compiler was installed or run for this study. Six-host support for Nelua, Natalie or KPHP and redistribution clearance for a complete toolchain remain open.
