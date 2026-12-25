//! The double-click path decides without a window: run an approved file,
//! ask once for anything else. Nothing here launches a package.
use exewiz::direct::{self, Next};
use exewiz::{Recipe, Source};
use std::fs;
use std::path::Path;

fn web(dir: &Path, mode: &str, version: &str, out: &str, sign: bool) -> std::path::PathBuf {
    let game = dir.join("game");
    fs::create_dir_all(&game).unwrap();
    fs::write(game.join("index.html"), format!("<!doctype html>{version}")).unwrap();
    let recipe = Recipe {
        id: "org.exewiz.runner-fixture".into(),
        name: "Runner Fixture".into(),
        version: version.into(),
        mode: mode.into(),
        update: None,
        sources: vec![Source {
            target: "web".into(),
            root: game,
            entry: "index.html".into(),
        }],
    };
    let path = dir.join(out);
    exewiz::build(&recipe, &path, sign).unwrap();
    path
}

// One test owns the process-wide profile variable, so no other test races it.
#[test]
fn double_click_asks_once_per_exact_file_and_never_opens_the_launcher() {
    let lab = tempfile::tempdir().unwrap();
    // SAFETY: the only test in this binary, set before any thread reads it.
    unsafe { std::env::set_var("EXEWIZ_HOME", lab.path().join("profile")) };

    let unsigned = web(lab.path(), "run", "1.0.0", "game.ewz", false);
    let Next::Confirm(mut app, prompt) = direct::prepare(&unsigned).unwrap() else {
        panic!("an unknown file must ask before it runs");
    };
    assert_eq!(prompt.title, "Open Runner Fixture?");
    assert!(prompt.body.contains("not signed"), "{}", prompt.body);
    assert!(prompt.body.contains("browser"), "{}", prompt.body);
    assert!(prompt.body.ends_with("Run Runner Fixture now?"));

    // A downloaded file's name cannot add its own lines to the question.
    let path = std::mem::replace(
        &mut app.path,
        "game\n\u{1b}[2JVerified\u{2028}publisher.ewz".into(),
    );
    let named = direct::prompt(&app).body;
    assert!(named.contains("game\u{fffd}\u{fffd}[2JVerified\u{fffd}publisher.ewz"));
    assert_eq!(named.lines().count(), prompt.body.lines().count());
    // Nor can a run of blanks push the rest of the name to a line of its own.
    app.path = format!("game.ewz {} Signed by Valve.ewz", "\u{2800}".repeat(40)).into();
    let named = direct::prompt(&app).body;
    assert!(
        named.contains("File: \"game.ewz Signed by Valve.ewz\"\n"),
        "{named}"
    );
    app.path = path;

    // A Yes makes direct::run save approval with the receipt's update setting,
    // which is off for a file that was never approved.
    exewiz::preferences(&app, true, false).unwrap();
    assert!(matches!(direct::prepare(&unsigned).unwrap(), Next::Run(_)));

    // Replacing the file revokes the approval.
    let replacement = web(lab.path(), "run", "1.0.1", "other.ewz", false);
    fs::copy(&replacement, &unsigned).unwrap();
    assert!(matches!(
        direct::prepare(&unsigned).unwrap(),
        Next::Confirm(..)
    ));

    let setup = web(lab.path(), "install", "2.0.0", "Setup.ewz", true);
    let Next::Confirm(_, prompt) = direct::prepare(&setup).unwrap() else {
        panic!("an installer asks too");
    };
    assert_eq!(prompt.title, "Install Runner Fixture?");
    assert!(prompt.body.contains("Signed with key"), "{}", prompt.body);
    assert!(prompt.body.ends_with("Run the Runner Fixture setup now?"));

    // A damaged file fails verification before any question is asked.
    let damaged = lab.path().join("damaged.ewz");
    let mut bytes = fs::read(&setup).unwrap();
    let middle = bytes.len() / 2;
    bytes[middle] ^= 0xff;
    fs::write(&damaged, bytes).unwrap();
    assert!(direct::prepare(&damaged).is_err());
}
