use super::OUTPUT_LIMIT;
use crate::{Entry, Info, sdk};
use anyhow::{Result, ensure};
use mlua::chunk::ChunkMode;
use mlua::{HookTriggers, Lua, LuaOptions, StdLib, Value, Variadic, VmState};
use sha2::{Digest, Sha256};
use std::cell::{Cell, RefCell};
use std::rc::Rc;

fn interpreter() -> Result<Lua> {
    let libs = StdLib::STRING | StdLib::TABLE | StdLib::MATH | StdLib::UTF8;
    let lua = Lua::new_with(libs, LuaOptions::default())?;
    lua.set_memory_limit(32 * 1024 * 1024)?;
    // No OS, debug, dynamic loading, subprocess, package loader or general filesystem.
    for name in [
        "load",
        "loadfile",
        "dofile",
        "require",
        "collectgarbage",
        "warn",
    ] {
        lua.globals().set(name, Value::Nil)?;
    }
    Ok(lua)
}

fn compile(lua: &Lua, code: &[u8]) -> Result<mlua::Function> {
    let text = std::str::from_utf8(code)?;
    ensure!(!text.contains('\0'), "Lua entry must be UTF-8 source code");
    Ok(lua
        .load(text.trim_start_matches('\u{feff}'))
        .set_name("main.lua")
        .set_mode(ChunkMode::Text)
        .into_function()?)
}

pub(super) fn check(code: &[u8]) -> Result<()> {
    compile(&interpreter()?, code)?;
    Ok(())
}

pub(super) fn run(code: &[u8], info: &Info, entry: &Entry) -> Result<Vec<u8>> {
    let lua = interpreter()?;
    let remaining = Cell::new(5000_u32);
    lua.set_hook(
        HookTriggers::new().every_nth_instruction(10_000),
        move |_, _| {
            let n = remaining
                .get()
                .checked_sub(1)
                .ok_or_else(|| mlua::Error::runtime("Lua instruction limit exceeded"))?;
            remaining.set(n);
            Ok(VmState::Continue)
        },
    )?;
    let stdout = Rc::new(RefCell::new(Vec::new()));
    let output = stdout.clone();
    lua.globals().set(
        "print",
        lua.create_function(move |_, values: Variadic<Value>| {
            for (index, value) in values.iter().enumerate() {
                let text = value.to_string()?;
                let mut buf = output.borrow_mut();
                if buf.len() + text.len() + 2 > OUTPUT_LIMIT {
                    return Err(mlua::Error::runtime("Lua output limit exceeded"));
                }
                if index != 0 {
                    buf.push(b'\t');
                }
                buf.extend_from_slice(text.as_bytes());
            }
            let mut buf = output.borrow_mut();
            if buf.len() >= OUTPUT_LIMIT {
                return Err(mlua::Error::runtime("Lua output limit exceeded"));
            }
            buf.push(b'\n');
            Ok(())
        })?,
    )?;
    // Different publishers cannot access each other's portable saves by claiming a name.
    let mut scoped = info.clone();
    let identity = info.signer.as_ref().unwrap_or(&info.digest);
    let digest = Sha256::digest(format!("{}\0{}", info.id, identity));
    scoped.id = format!("lua.{}", hex::encode(digest));
    let env = sdk::environment(&scoped, entry)?;
    let reads = env.clone();
    let api = lua.create_table()?;
    api.set("id", info.id.clone())?;
    api.set("name", info.name.clone())?;
    api.set("version", info.version.clone())?;
    api.set("target", "lua")?;
    api.set(
        "read_save",
        lua.create_function(move |_, slot: String| {
            sdk::read_save(&reads, &slot).map_err(mlua::Error::external)
        })?,
    )?;
    let writes = Cell::new(0_usize);
    api.set(
        "write_save",
        lua.create_function(move |_, (slot, value): (String, String)| {
            let total = writes.get() + value.len().max(4096);
            if total > 4 * 1024 * 1024 {
                return Err(mlua::Error::runtime("Save budget exceeded"));
            }
            writes.set(total);
            sdk::write_save(&env, &slot, &value).map_err(mlua::Error::external)?;
            Ok(true)
        })?,
    )?;
    lua.globals().set("ewiz", api)?;
    compile(&lua, code)?.call::<()>(())?;
    Ok(stdout.take())
}
