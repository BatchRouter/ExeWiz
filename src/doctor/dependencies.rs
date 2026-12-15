use super::{Report, extension};
use std::fs::{self, File};
use std::io::Read;
use std::path::Path;

const FILE_LIMIT: usize = 32;
const ENTRY_LIMIT: usize = FILE_LIMIT * 8;
const READ_LIMIT: u64 = 128 * 1024;
const SOURCES: &[&str] = &[
    "cs", "cpp", "cxx", "cc", "c", "rs", "go", "py", "js", "ts", "java",
];

pub(super) fn project(root: &Path, report: &mut Report) {
    let mut budget = Budget {
        files: FILE_LIMIT,
        entries: ENTRY_LIMIT,
    };
    directory(root, root, report, &mut budget, true);
    if budget.files == 0 || budget.entries == 0 {
        report.finding(
            "info",
            "source-scan-limit",
            "Doctor sampled a bounded number of files and source prefixes.",
            Some(
                "Review other source and dependency files for OS-specific assumptions.".to_owned(),
            ),
        );
    }
}

pub(super) fn file(path: &Path, report: &mut Report) {
    if extension(path, "csproj") || SOURCES.iter().any(|ext| extension(path, ext)) {
        scan(path, path.parent().unwrap_or(path), report);
    }
}

struct Budget {
    files: usize,
    entries: usize,
}

fn directory(root: &Path, dir: &Path, report: &mut Report, budget: &mut Budget, top: bool) {
    let Ok(items) = fs::read_dir(dir) else { return };
    for entry in items.take(budget.entries).flatten() {
        if budget.files == 0 || budget.entries == 0 {
            break;
        }
        budget.entries -= 1;
        let Ok(kind) = entry.file_type() else {
            continue;
        };
        let path = entry.path();
        if kind.is_file()
            && (extension(&path, "csproj") || SOURCES.iter().any(|ext| extension(&path, ext)))
        {
            budget.files -= 1;
            scan(&path, root, report);
        } else if top
            && kind.is_dir()
            && matches!(entry.file_name().to_str(), Some("src" | "app" | "Sources"))
        {
            directory(root, &path, report, budget, false);
        }
    }
}

fn scan(path: &Path, root: &Path, report: &mut Report) {
    let Ok(file) = File::open(path) else { return };
    let mut bytes = Vec::new();
    if file.take(READ_LIMIT).read_to_end(&mut bytes).is_err() {
        return;
    }
    let text = String::from_utf8_lossy(&bytes).to_ascii_lowercase();
    let at = path.strip_prefix(root).unwrap_or(path).display();
    if extension(path, "csproj") {
        let text = without_xml_comments(&text);
        let frameworks = element_values(&text, "targetframework")
            .into_iter()
            .chain(element_values(&text, "targetframeworks"))
            .flat_map(|value| value.split(';'))
            .map(str::trim)
            .filter(|value| !value.is_empty())
            .collect::<Vec<_>>();
        let windows = |tfm: &str| tfm.starts_with("net") && tfm.contains("-windows");
        if frameworks.iter().any(|tfm| windows(tfm)) {
            let message = if frameworks.iter().all(|tfm| windows(tfm)) {
                format!("{at} declares only Windows-specific .NET target frameworks.")
            } else {
                format!("{at} declares both Windows-specific and other .NET target frameworks.")
            };
            report.finding("warning", "dotnet-windows-target", message, Some("Supply a portable target or separate compatible macOS and Linux builds. Confirm target-specific settings in the project.".to_owned()));
        }
        for (element, product, code) in [
            ("usewpf", "WPF", "dotnet-wpf"),
            ("usewindowsforms", "Windows Forms", "dotnet-winforms"),
        ] {
            if element_values(&text, element)
                .into_iter()
                .any(|value| value.trim() == "true")
            {
                report.finding("warning", code, format!("{at} enables {product}, a Windows desktop framework."), Some("Keep it in the Windows build and use a supported UI framework or separate app builds for Linux and macOS.".to_owned()));
            }
        }
        return;
    }

    if [
        "microsoft.win32.registry",
        "registry.currentuser",
        "registry.localmachine",
        "registrykey.openbasekey",
        "hkey_",
        "regopenkey",
        "x/sys/windows/registry",
        "winreg::",
        "import winreg",
        "from winreg",
    ]
    .iter()
    .any(|pattern| text.contains(pattern))
    {
        report.finding("warning", "windows-registry-reference", format!("{at} appears to reference the Windows registry."), Some("Verify that the registry code is Windows-gated and place shared settings behind a platform-neutral interface.".to_owned()));
    }
    if text.as_bytes().windows(4).any(|piece| {
        matches!(piece[0], b'"' | b'\'')
            && piece[1].is_ascii_alphabetic()
            && piece[2] == b':'
            && matches!(piece[3], b'\\' | b'/')
    }) {
        report.finding(
            "warning",
            "windows-drive-path",
            format!("{at} appears to contain a drive-letter path literal."),
            Some(
                "Use a user-selected path or the OS data directory for shared project code."
                    .to_owned(),
            ),
        );
    }
}

fn element_values<'a>(text: &'a str, element: &str) -> Vec<&'a str> {
    let start = format!("<{element}");
    let end = format!("</{element}>");
    text.split(start.as_str())
        .skip(1)
        .filter_map(|tail| {
            let (attributes, body) = tail.split_once('>')?;
            if !(attributes.is_empty() || attributes.starts_with(char::is_whitespace)) {
                return None;
            }
            let (value, _) = body.split_once(end.as_str())?;
            Some(value)
        })
        .collect()
}

fn without_xml_comments(text: &str) -> String {
    let mut remaining = text;
    let mut visible = String::new();
    while let Some((prefix, comment)) = remaining.split_once("<!--") {
        visible.push_str(prefix);
        let Some((_, rest)) = comment.split_once("-->") else {
            return visible;
        };
        remaining = rest;
    }
    visible.push_str(remaining);
    visible
}
