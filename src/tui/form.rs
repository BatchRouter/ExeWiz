use super::*;
use std::io::Write;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(super) enum Field {
    Folder,
    LuaFolder,
    WasiFolder,
    DoctorPath,
    OpenRecipe,
    OpenPackage,
    Save,
    Name,
    Id,
    Version,
    Mode,
    Output,
    Compression,
    Sign,
    Update,
    Root(usize),
    Entry(usize),
}

impl Field {
    pub fn path(self) -> bool {
        matches!(
            self,
            Self::Folder
                | Self::LuaFolder
                | Self::WasiFolder
                | Self::DoctorPath
                | Self::OpenRecipe
                | Self::OpenPackage
                | Self::Save
                | Self::Output
                | Self::Root(_)
        )
    }

    pub fn browsable(self) -> bool {
        matches!(
            self,
            Self::Folder
                | Self::LuaFolder
                | Self::WasiFolder
                | Self::DoctorPath
                | Self::OpenRecipe
                | Self::OpenPackage
                | Self::Root(_)
        )
    }

    pub fn title(self) -> &'static str {
        match self {
            Self::Folder => "Browser app folder",
            Self::LuaFolder => "Lua script folder",
            Self::WasiFolder => "WASI program folder",
            Self::DoctorPath => "Inspect a release input",
            Self::OpenRecipe => "Open recipe",
            Self::OpenPackage => "Test a package",
            Self::Save => "Save recipe as",
            Self::Name => "App name",
            Self::Id => "App ID",
            Self::Version => "Version",
            Self::Mode => "Default action",
            Self::Output => "Output file",
            Self::Compression => "ZipWiz compression",
            Self::Sign => "Signing",
            Self::Update => "Update source",
            Self::Root(_) => "Build folder",
            Self::Entry(_) => "Entry point",
        }
    }

    pub fn hint(self) -> &'static str {
        match self {
            Self::Folder => "Choose a clean folder with index.html. All files inside will ship.",
            Self::LuaFolder => {
                "Choose a clean folder with your UTF-8 Lua script. Default entry is main.lua."
            }
            Self::WasiFolder => {
                "Choose a folder with a WASI Preview 1 command. Default entry is main.wasm."
            }
            Self::DoctorPath => "Choose a package, recipe, project folder or source file.",
            Self::OpenRecipe => "Load a JSON project. Its folders resolve relative to the recipe.",
            Self::OpenPackage => "Verify and temporarily extract all builds. No code will run.",
            Self::Save => "Save a new .json recipe. Existing files are never overwritten.",
            Self::Name => "Display name shown to anyone who opens your package.",
            Self::Id => "Stable lowercase ID such as org.example.game. Keep it across updates.",
            Self::Version => "Use a semantic version such as 1.0.0. Increase it for each release.",
            Self::Mode => "Enter switches which action the launcher offers first.",
            Self::Output => "Use a new .ewz or .ewiz name outside all source folders.",
            Self::Compression => "Enter to toggle. The report shows the required launcher version.",
            Self::Sign => "Sign using this account's private key. Updates require signing.",
            Self::Update => {
                "Optional HTTPS address or absolute local path. Users opt in separately."
            }
            Self::Root(_) => "Include only release files. Every file in this folder will ship.",
            Self::Entry(_) => "Path inside this folder. Use a .app directory for macOS.",
        }
    }
}

#[derive(Clone, Debug)]
pub(super) struct Project {
    pub recipe: Recipe,
    pub output: PathBuf,
    pub sign: bool,
    pub zipwiz: bool,
    pub selected: usize,
    pub checked: bool,
}

impl Project {
    pub fn web(root: PathBuf) -> Result<Self> {
        Self::portable(root, "web", "index.html")
    }

    pub fn portable(root: PathBuf, target: &str, entry: &str) -> Result<Self> {
        ensure!(
            root.is_dir(),
            "Choose a folder containing your release files."
        );
        let name = root
            .canonicalize()?
            .file_name()
            .context("Choose an app folder")?
            .to_string_lossy()
            .to_string();
        let mut recipe = crate::starter(false);
        recipe.id = crate::local_id(&name);
        recipe.name = name;
        recipe.sources[0].root = root;
        recipe.sources[0].target = target.to_owned();
        recipe.sources[0].entry = entry.to_owned();
        Self::new(recipe)
    }

    pub fn new(recipe: Recipe) -> Result<Self> {
        ensure!(
            recipe.sources.len() <= 7,
            "Too many sources for this project"
        );
        let parent = output_dir(&recipe)?;
        let stem: String = recipe
            .name
            .chars()
            .filter(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_'))
            .take(64)
            .collect();
        let stem = if stem.is_empty() { "MyApp" } else { &stem };
        let mut output = parent.join(format!("{stem}.ewz"));
        for n in 2..=1000 {
            if !output.try_exists()? {
                break;
            }
            output = parent.join(format!("{stem}-{n}.ewz"));
        }
        Ok(Self {
            recipe,
            output,
            sign: false,
            zipwiz: false,
            selected: 0,
            checked: false,
        })
    }

    pub fn fields(&self) -> Vec<Field> {
        use Field::*;
        let mut fields = vec![Name, Id, Version, Mode, Output, Compression];
        for i in 0..self.recipe.sources.len() {
            fields.extend([Root(i), Entry(i)]);
        }
        fields.extend([Update, Sign]);
        fields
    }

    pub fn value(&self, field: Field) -> String {
        match field {
            Field::Name => self.recipe.name.clone(),
            Field::Id => self.recipe.id.clone(),
            Field::Version => self.recipe.version.clone(),
            Field::Mode => self.recipe.mode.clone(),
            Field::Output => self.output.display().to_string(),
            Field::Compression => if self.zipwiz { "On" } else { "Off" }.into(),
            Field::Sign if self.recipe.update.is_some() => "On (required for updates)".into(),
            Field::Sign => if self.sign { "On" } else { "Off" }.into(),
            Field::Update => self.recipe.update.clone().unwrap_or_default(),
            Field::Root(i) => self.recipe.sources[i].root.display().to_string(),
            Field::Entry(i) => self.recipe.sources[i].entry.clone(),
            Field::Save => self.output.with_extension("json").display().to_string(),
            _ => String::new(),
        }
    }

    pub fn change(&mut self, field: Field, value: String) {
        if field == Field::Compression {
            self.zipwiz = !self.zipwiz;
            return;
        }
        self.checked = false;
        match field {
            Field::Name => self.recipe.name = value,
            Field::Id => self.recipe.id = value,
            Field::Version => self.recipe.version = value,
            Field::Mode => {
                self.recipe.mode = if self.recipe.mode == "run" {
                    "install"
                } else {
                    "run"
                }
                .into()
            }
            Field::Sign => {
                if self.recipe.update.is_none() {
                    self.sign = !self.sign;
                }
            }
            Field::Update => self.recipe.update = (!value.is_empty()).then_some(value),
            Field::Output => self.output = value.into(),
            Field::Root(i) => self.recipe.sources[i].root = value.into(),
            Field::Entry(i) => self.recipe.sources[i].entry = value.replace('\\', "/"),
            _ => unreachable!("not a project field"),
        }
    }

    pub fn save(&self, path: &Path) -> Result<()> {
        ensure!(is_json(path), "Use a .json filename for the recipe");
        let parent = std::path::absolute(path)?
            .parent()
            .context("Missing recipe folder")?
            .canonicalize()?;
        let mut recipe = self.recipe.clone();
        for src in &mut recipe.sources {
            let folder = std::path::absolute(&src.root)?;
            let folder = folder.canonicalize().unwrap_or(folder);
            ensure!(
                !parent.starts_with(&folder),
                "Save the recipe outside your build folders."
            );
            src.root = folder
                .strip_prefix(&parent)
                .unwrap_or(&folder)
                .to_path_buf();
        }
        let bytes = serde_json::to_vec_pretty(&recipe)?;
        let mut file = fs::File::create_new(path)
            .with_context(|| format!("Cannot create {}. Choose a new filename.", path.display()))?;
        file.write_all(&bytes)?;
        file.sync_all()?;
        Ok(())
    }
}

fn output_dir(recipe: &Recipe) -> Result<PathBuf> {
    let cwd = std::env::current_dir()?.canonicalize()?;
    let mut parent = cwd.clone();
    for src in &recipe.sources {
        if let Ok(root) = src.root.canonicalize()
            && parent.starts_with(&root)
        {
            parent = root
                .parent()
                .context("Choose a smaller build folder")?
                .to_owned();
        }
    }
    Ok(if parent == cwd {
        PathBuf::new()
    } else {
        parent
    })
}

pub(super) fn is_json(path: &Path) -> bool {
    path.extension()
        .is_some_and(|ext| ext.eq_ignore_ascii_case("json"))
}

pub(super) struct Edit {
    pub field: Field,
    pub text: String,
    pub cursor: usize,
}

impl Edit {
    pub fn new(field: Field, text: String) -> Self {
        Self {
            field,
            cursor: text.len(),
            text,
        }
    }

    pub fn insert(&mut self, input: &str) {
        let input: String = input
            .chars()
            .filter(|c| !c.is_control())
            .take(4096)
            .collect();
        if self.text.len() + input.len() <= 8192 {
            self.text.insert_str(self.cursor, &input);
            self.cursor += input.len();
        }
    }

    pub fn key(&mut self, key: KeyEvent) {
        let before = self.text[..self.cursor]
            .char_indices()
            .next_back()
            .map(|(i, _)| i)
            .unwrap_or(0);
        let after = self.cursor
            + self.text[self.cursor..]
                .chars()
                .next()
                .map(char::len_utf8)
                .unwrap_or(0);
        let ctrl = key.modifiers.contains(KeyModifiers::CONTROL);
        match key.code {
            KeyCode::Home => self.cursor = 0,
            KeyCode::End => self.cursor = self.text.len(),
            KeyCode::Left => self.cursor = before,
            KeyCode::Right => self.cursor = after,
            KeyCode::Backspace => {
                self.text.replace_range(before..self.cursor, "");
                self.cursor = before;
            }
            KeyCode::Delete => self.text.replace_range(self.cursor..after, ""),
            KeyCode::Char('u') if ctrl => {
                self.text.clear();
                self.cursor = 0;
            }
            KeyCode::Char(c) if !ctrl => self.insert(&c.to_string()),
            _ => (),
        }
    }
}

pub(super) struct Picker {
    pub dir: PathBuf,
    pub paths: Vec<PathBuf>,
    pub index: usize,
    pub folder: bool,
    pub file_or_folder: bool,
}

impl Picker {
    pub fn new(field: Field, dir: PathBuf) -> Result<Self> {
        let dir = std::path::absolute(dir)?;
        let file_or_folder = field == Field::DoctorPath;
        let folder = matches!(
            field,
            Field::Folder
                | Field::LuaFolder
                | Field::WasiFolder
                | Field::DoctorPath
                | Field::Root(_)
        );
        let mut paths: Vec<_> = fs::read_dir(&dir)?
            .flatten()
            .map(|e| e.path())
            .filter(|path| {
                path.is_dir()
                    || match field {
                        Field::OpenRecipe => is_json(path),
                        Field::OpenPackage => package::is_package(path),
                        Field::DoctorPath => path.is_file(),
                        _ => false,
                    }
            })
            .collect();
        paths.sort_by_cached_key(|p| {
            (
                !p.is_dir(),
                p.file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
                    .to_lowercase(),
            )
        });
        if let Some(parent) = dir.parent() {
            paths.insert(0, parent.to_path_buf());
        }
        if folder {
            paths.insert(0, dir.clone());
        }
        Ok(Self {
            dir,
            paths,
            index: 0,
            folder,
            file_or_folder,
        })
    }
}
