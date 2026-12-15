use super::OUTPUT_LIMIT;
use crate::Info;
use anyhow::{Context, Result, ensure};
use std::io::{self, Write};
use wasmi::{
    Config, EnforcedLimits, Engine, ExternType, Linker, Module, Store, StoreLimits,
    StoreLimitsBuilder,
};
use wasmi_wasi::{WasiCtx, WasiCtxBuilder, wasi_common::pipe::WritePipe};

#[derive(Default)]
struct Console {
    output: Vec<u8>,
    exceeded: bool,
}

impl Write for Console {
    fn write(&mut self, data: &[u8]) -> io::Result<usize> {
        if data.len() > OUTPUT_LIMIT - self.output.len() {
            self.exceeded = true;
            return Err(io::Error::other("WASI output limit exceeded"));
        }
        self.output.extend_from_slice(data);
        Ok(data.len())
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

struct Host {
    wasi: WasiCtx,
    limits: StoreLimits,
}

fn compile(code: &[u8]) -> Result<(Engine, Module)> {
    ensure!(
        code.starts_with(b"\0asm\x01\0\0\0"),
        "Expected a WebAssembly core module"
    );
    let mut config = Config::default();
    config
        .consume_fuel(true)
        .enforced_limits(EnforcedLimits::strict());
    let engine = Engine::new(&config);
    let module = Module::new(&engine, code).context("Validate WebAssembly module")?;
    ensure!(
        matches!(module.get_export("_start"), Some(ExternType::Func(f)) if f.params().is_empty() && f.results().is_empty()),
        "WASI program needs an exported _start() function with no arguments or results"
    );
    // Resolve only the host functions. Instantiation can execute a guest start section.
    let mut store = Store::new(&engine, WasiCtxBuilder::new().build());
    let mut externals = Vec::new();
    wasmi_wasi::add_to_externals(&mut store, &module, &mut externals, |host| host)
        .context("Unsupported WASI import")?;
    for (import, external) in module.imports().zip(externals) {
        ensure!(
            matches!((import.ty(), external), (ExternType::Func(expected), wasmi::Extern::Func(actual)) if *expected == actual.ty(&store)),
            "WASI signature mismatch for {}.{}",
            import.module(),
            import.name()
        );
    }
    Ok((engine, module))
}

pub(super) fn check(code: &[u8]) -> Result<()> {
    compile(code)?;
    Ok(())
}

pub(super) fn run(code: &[u8], info: &Info) -> Result<Vec<u8>> {
    let (engine, module) = compile(code)?;
    let pipe = WritePipe::new(Console::default());
    // No inherited files, network sockets, system environment or stdin.
    let wasi = WasiCtxBuilder::new()
        .arg(&info.name)?
        .env("EXEWIZ_APP_ID", &info.id)?
        .env("EXEWIZ_APP_VERSION", &info.version)?
        .stdout(Box::new(pipe.clone()))
        .stderr(Box::new(pipe.clone()))
        .build();
    let limits = StoreLimitsBuilder::new()
        .memory_size(128 * 1024 * 1024)
        .memories(1)
        .tables(2)
        .table_elements(100_000)
        .instances(1)
        .build();
    let mut store = Store::new(&engine, Host { wasi, limits });
    store.limiter(|host| &mut host.limits);
    store.set_fuel(100_000_000)?;
    let mut linker = Linker::<Host>::new(&engine);
    wasmi_wasi::add_to_linker(&mut linker, |host| &mut host.wasi)?;
    let instance = linker
        .instantiate_and_start(&mut store, &module)
        .context("Link WASI program")?;
    let start = instance.get_typed_func::<(), ()>(&store, "_start")?;
    if let Err(error) = start.call(&mut store, ())
        && error.i32_exit_status() != Some(0)
    {
        return Err(error).context("WASI execution failed");
    }
    drop(store);
    let console = pipe
        .try_into_inner()
        .map_err(|_| anyhow::anyhow!("WASI output is still open"))?;
    ensure!(!console.exceeded, "WASI output limit exceeded");
    Ok(console.output)
}
