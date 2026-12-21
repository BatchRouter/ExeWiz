# Research: one .ewz that runs natively on every machine

The first [local launch experiment](launch.md) measures the cost of compiling WebAssembly on each start. The portable native runtime remains a proposal.

**The goal.** A developer writes software in any language, picks **ewz** as the build target, and gets one file
that runs as real native code on Windows, macOS and Linux, on x64 and ARM64. That includes full games. No
emulation, no Wine, no Rosetta, no interpreter.

**The idea in one paragraph.** One file of finished machine code cannot run on every CPU and OS. So the `.ewz`
carries the program as WebAssembly, a CPU-neutral form, and ExeWiz compiles it into native machine code on each
machine, once, then caches it. The compiled program calls the OS through ExeWiz's native platform layer (SDL3 for
windows, input and audio; wgpu for the GPU). Android, GPU drivers and WebAssembly runtimes already work this way.

| File | What it holds |
| --- | --- |
| [plan.md](plan.md) | The plan: problem, architecture, SDK, build pipeline, security, roadmap, risks and open decisions |
| [capabilities.md](capabilities.md) | Everything a native exe can do, how the portable format does each natively, and its status |
| [prior-art.md](prior-art.md) | Systems that already "run everywhere", open-source projects to study, papers, per-language toolchains |
| [findings.md](findings.md) | Measured speed, language readiness, GPU gaps, signing rules, embedding Wasmtime, interfaces to adopt, developer workflow, history and security |
| [sources.md](sources.md) | Every source used, and what still needs checking |

Plan written 2026-12-19. First local timing run on 2026-12-21. The working copy with diagrams is a Claude doc; these files are the version kept with the code.
Facts from sources are linked in [sources.md](sources.md); anything not yet checked is marked as such.
