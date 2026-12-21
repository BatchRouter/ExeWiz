# Research: one .ewz that runs natively on every machine

Start with [Native execution for ExeWiz](reports/Native%20execution%20for%20ExeWiz.md). On 21 December 2026, six hosts compiled the same 631-byte source package into local programs and ran them. The package contained Go source and a manifest. The test used the installed Go compiler and a fixed fixture. [Raw host results](native/host-runs.json) · [Test code](native/probe.go)

The current research target excludes embedded executables, emulation, interpreters and WebAssembly. The earlier Wasmtime proposal and the [startup comparison](launch.md) remain here as background. Existing ExeWiz formats continue to support native payloads, Lua, WASI and web apps.

## SDK and host qualification

[Testing native EWZ applications](reports/Testing%20native%20EWZ%20applications.md) lists the checks for each language, OS and CPU. The [Tally lab](../sdk/conformance/README.md) runs one source package per binding through the same desktop, terminal, image and audio checks.

| Research question | Technical notes |
| --- | --- |
| Which code can be compiled on the destination? | [Compiler inputs](research_notes/Native%20execution%20for%20ExeWiz/compilers.md), [language profiles](research_notes/Native%20execution%20for%20ExeWiz/languages.md), [platform requirements](research_notes/Native%20execution%20for%20ExeWiz/platforms.md) |
| What proves that the program works? | [Functions and calculations](research_notes/Testing%20native%20EWZ%20applications/semantics.md), [graphics and audio](research_notes/Testing%20native%20EWZ%20applications/media.md), [release qualification](research_notes/Testing%20native%20EWZ%20applications/qualification.md) |

## Earlier research

| File | What it holds |
| --- | --- |
| [plan.md](plan.md) | The plan: problem, architecture, SDK, build pipeline, security, roadmap, risks and open decisions |
| [capabilities.md](capabilities.md) | Everything a native exe can do, how the portable format does each natively, and its status |
| [prior-art.md](prior-art.md) | Systems that already "run everywhere", open-source projects to study, papers, per-language toolchains |
| [findings.md](findings.md) | Measured speed, language readiness, GPU gaps, signing rules, embedding Wasmtime, interfaces to adopt, developer workflow, history and security |
| [sources.md](sources.md) | Every source used, and what still needs checking |

Plan written 2026-12-19. First local timing run on 2026-12-21. The working copy with diagrams is a Claude doc; these files are the version kept with the code.
Facts from sources are linked in [sources.md](sources.md); anything not yet checked is marked as such.
