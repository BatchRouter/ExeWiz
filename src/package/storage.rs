use super::*;

pub(super) struct SharedSource {
    pub sha256: String,
    pub executable: bool,
}

type SharedSources = BTreeMap<String, BTreeMap<String, SharedSource>>;

pub(super) fn open_source_file(path: &Path, size: u64, seed: Option<&[u8; 32]>) -> Result<File> {
    let mut file = open_regular(path)?;
    ensure!(
        file.metadata()?.len() == size,
        "{} changed during packaging",
        path.display()
    );
    if size == 32
        && let Some(seed) = seed
    {
        let mut bytes = [0; 32];
        file.read_exact(&mut bytes)?;
        ensure!(
            &bytes != seed,
            "The source contains the private signing key: {}",
            path.display()
        );
        file.rewind()?;
    }
    Ok(file)
}

pub(super) fn source_sharing(
    trees: &BTreeMap<String, SourceTree>,
    seed: Option<&[u8; 32]>,
) -> Result<SharedSources> {
    if trees.len() < 2 {
        return Ok(BTreeMap::new());
    }

    // Only read ahead when the same size occurs in two targets. Unique
    // sizes and portable single-target packages stay on the one-pass path.
    let mut sizes = BTreeMap::new();
    for (index, tree) in trees.values().enumerate() {
        for metadata in tree.files.values() {
            *sizes.entry(metadata.len()).or_insert(0_u8) |= 1 << index;
        }
    }

    let mut groups = BTreeMap::<(String, u64, bool), Vec<(&str, &str)>>::new();
    for (target, tree) in trees {
        for (name, metadata) in &tree.files {
            let size = metadata.len();
            if sizes[&size].count_ones() < 2 {
                continue;
            }
            let mut file = open_source_file(&tree.root.join(name), size, seed)?;
            let executable = *name == tree.binary || executable_file(&mut file, metadata)?;
            let sha256 = stream(&mut BufReader::new(file), size, &mut io::sink())?;
            groups
                .entry((sha256, size, executable))
                .or_default()
                .push((target, name));
        }
    }

    let mut shared = SharedSources::new();
    for ((sha256, _, executable), aliases) in groups {
        if let Some((first, _)) = aliases.first()
            && aliases.iter().any(|(target, _)| target != first)
        {
            for (target, name) in aliases {
                shared.entry(target.to_owned()).or_default().insert(
                    name.to_owned(),
                    SharedSource {
                        sha256: sha256.clone(),
                        executable,
                    },
                );
            }
        }
    }
    Ok(shared)
}

pub(super) fn needs_storage_format(
    trees: &BTreeMap<String, SourceTree>,
    shared: &SharedSources,
) -> bool {
    if !shared.is_empty() || trees.contains_key("wasi") || trees.contains_key("lua") {
        return true;
    }

    let mut bytes = 0;
    let mut count = 0;
    for metadata in trees.values().flat_map(|tree| tree.files.values()) {
        bytes += metadata.len();
        count += 1;
        if count > LEGACY_MAX_FILES
            || metadata.len() > LEGACY_MAX_MEMBER
            // Leave room for deflate overhead, headers and the manifest.
            || bytes >= LEGACY_MAX_ARCHIVE - (256 << 20)
        {
            return true;
        }
    }
    false
}
