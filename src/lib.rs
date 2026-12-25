//! Shared operations for the graphical launcher and publisher CLI.
use serde::{Deserialize, Serialize};
use std::path::PathBuf;

pub mod direct;
pub mod doctor;
pub mod lab;
mod manager;
mod runtime;
pub use runtime::{verify_portable, worker_entry};
pub mod package;
pub mod platform;
pub mod sdk;
pub mod test_package;
pub use manager::*;

/// One existing application folder, with its entry relative to the folder.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Source {
    pub target: String,
    pub root: PathBuf,
    pub entry: String,
}

/// Input to the packager. Version is semantic, mode is "run" or "install".
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Recipe {
    pub id: String,
    pub name: String,
    pub version: String,
    pub mode: String,
    #[serde(default)]
    pub update: Option<String>,
    pub sources: Vec<Source>,
}

/// Validated package metadata. Signer identifies a key, not a person.
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct Info {
    pub format: String,
    pub id: String,
    pub name: String,
    pub version: String,
    pub mode: String,
    pub update: Option<String>,
    pub targets: Vec<String>,
    pub signer: Option<String>,
    pub digest: String,
}

impl Info {
    /// Oldest recommended launcher for this manifest and both file extensions.
    pub fn minimum_launcher(&self) -> &'static str {
        match self.format.as_str() {
            "exewiz-1" => "0.2",
            "exewiz-2" => "0.3",
            "exewiz-3" => "0.4",
            _ => "0.5.0",
        }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Entry {
    pub path: PathBuf,
    pub target: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct App {
    pub info: Info,
    pub path: PathBuf,
    pub updates: bool,
    pub installed: bool,
    pub approved: bool,
}
