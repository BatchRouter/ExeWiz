# What does compiling once save on a short command?

On a Linux x64 laptop with an Intel Core i7-7600U, the fastest path in this test was a prebuilt native program. Loading a locally precompiled WebAssembly module cut median time from 53.87 ms to 6.70 ms compared with compiling it on every launch. The native executable took 2.79 ms.

| Execution path | File size in bytes | Median wall time |
| --- | ---: | ---: |
| Native Rust executable | 337,344 | 2.79 ms |
| Wasmtime with compilation on each launch | 52,119 | 53.87 ms |
| Wasmtime with a locally compiled artifact | 172,560 | 6.70 ms |

The separate compilation took 66.85 ms once. At these medians, two launches recover that cost compared with compiling on each invocation. The cached artifact takes 3.31 times the space of the module. Both numbers depend on the input, processor, runtime and filesystem.

## Reproduce the measurement

Install Rust 1.100.1, the wasm32-wasip1 standard library, Python 3 and Wasmtime 52.0.0. From the repository root, run the following on Linux.

```sh
rustup target add wasm32-wasip1
python3 research/measure.py
```

The [driver](measure.py) builds [one Rust source](workload.rs) twice with optimization enabled. It warms each path once, rotates their order over 21 rounds and checks that all 63 runs print the same integer after one million dependent arithmetic steps. [Raw samples](linux-x64.json) include process creation, output collection and exit. They exclude Rust compilation, package validation and staging. The AOT path includes the Wasmtime process and loading the compiled module. The native path has no runtime process.

## Implications for ExeWiz

Keep native payloads available for latency-sensitive commands. Prototype a local compilation cache behind the portable runtime boundary, then measure end-to-end startup with the same package and permissions. Include the CPU features, runtime version, compiler settings and module digest in cache identity. Treat compiled code as executable. The experiment only loads an artifact it compiled itself in a private temporary directory. Never accept a precompiled artifact from a package as trusted cache data.

The shipping WASI worker uses Wasmi. This experiment runs Wasmtime separately. It establishes neither game throughput nor a speed ranking against other launchers. The next comparison needs equivalent workload limits, package checks and host functions on both engines.
