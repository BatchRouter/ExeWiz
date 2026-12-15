use super::*;
use ratatui::{Terminal, backend::TestBackend};

fn render(app: &mut Studio, width: u16, height: u16) -> String {
    let mut term = Terminal::new(TestBackend::new(width, height)).unwrap();
    term.draw(|frame| view::draw(frame, app)).unwrap();
    term.backend()
        .buffer()
        .content()
        .iter()
        .map(|c| c.symbol())
        .collect()
}

fn press(app: &mut Studio, code: KeyCode) {
    app.key(KeyEvent::new(code, KeyModifiers::NONE)).unwrap();
}

#[test]
fn editor_respects_utf8_boundaries_and_filters_controls() {
    let mut edit = Edit::new(Field::Name, "A遊B".into());
    edit.key(KeyEvent::new(KeyCode::Left, KeyModifiers::NONE));
    edit.key(KeyEvent::new(KeyCode::Backspace, KeyModifiers::NONE));
    edit.insert("é\n\t");
    assert_eq!(edit.text, "AéB");
    edit.key(KeyEvent::new(KeyCode::Char('u'), KeyModifiers::CONTROL));
    assert_eq!(edit.cursor, 0);
    assert!(edit.text.is_empty());
}

#[test]
fn forms_fit_small_terminals_and_preserve_drafts() {
    let mut app = Studio::default();
    assert!(render(&mut app, 45, 11).contains("Enlarge"));
    for (width, height) in [(52, 15), (72, 20), (80, 24), (120, 32)] {
        let text = render(&mut app, width, height);
        assert!(text.contains("Browser game or app"));
        assert!(text.contains("Installed apps"));
    }
    press(&mut app, KeyCode::Char('2'));
    assert_eq!(app.project.as_ref().unwrap().recipe.sources.len(), 6);
    press(&mut app, KeyCode::End);
    assert!(render(&mut app, 52, 15).contains("Signing"));
    press(&mut app, KeyCode::Home);
    press(&mut app, KeyCode::Enter);
    app.editor.as_mut().unwrap().insert("! \u{1b}");
    press(&mut app, KeyCode::Enter);
    press(&mut app, KeyCode::Esc);
    press(&mut app, KeyCode::Char('d'));
    assert_eq!(app.project.as_ref().unwrap().recipe.name, "My App!");
    assert_eq!(app.page, Page::Build);
}

#[test]
fn terminal_lua_draft_can_be_diagnosed_and_resumed() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path().join("app");
    fs::create_dir(&root).unwrap();
    fs::write(root.join("main.lua"), "print('portable')").unwrap();
    let mut app = Studio::default();
    assert!(render(&mut app, 52, 15).contains("Compatibility doctor"));

    press(&mut app, KeyCode::Char('6'));
    assert_eq!(app.editor.as_ref().unwrap().field, Field::LuaFolder);
    app.editor.as_mut().unwrap().insert(root.to_str().unwrap());
    press(&mut app, KeyCode::Enter);
    assert_eq!(app.page, Page::Build);
    assert_eq!(
        app.project.as_ref().unwrap().recipe.sources[0].target,
        "lua"
    );

    press(&mut app, KeyCode::Char('d'));
    for _ in 0..400 {
        app.poll().unwrap();
        if app.work.is_none() {
            break;
        }
        std::thread::sleep(Duration::from_millis(10));
    }
    assert_eq!(app.page, Page::Doctor);
    assert!(app.diagnosis.as_ref().unwrap().passed());
    assert!(render(&mut app, 52, 15).contains("Compatibility report"));
    press(&mut app, KeyCode::Esc);
    assert_eq!(app.page, Page::Build);

    let mut from_path = Studio::default();
    from_path.open(root).unwrap();
    assert_eq!(from_path.project.unwrap().recipe.sources[0].target, "lua");
}

#[test]
fn zipwiz_compression_is_opt_in_and_stays_out_of_the_recipe() {
    let folder = tempfile::tempdir().unwrap();
    let dir = folder.path().join("game");
    fs::create_dir(&dir).unwrap();
    let mut app = Studio::default();
    app.set_project(Project::web(dir).unwrap());
    {
        let project = app.project.as_mut().unwrap();
        assert!(!project.zipwiz);
        project.checked = true;
        project.selected = project
            .fields()
            .iter()
            .position(|field| *field == Field::Compression)
            .unwrap();
    }

    let off = render(&mut app, 52, 15);
    assert!(off.contains("ZipWiz compression"));
    assert!(off.contains("Off"));
    assert!(off.contains("launcher version"));
    press(&mut app, KeyCode::Enter);
    let project = app.project.as_ref().unwrap();
    assert!(project.zipwiz);
    assert!(project.checked);
    assert!(app.editor.is_none());
    assert!(render(&mut app, 52, 15).contains("On"));

    let recipe = folder.path().join("game.json");
    app.project.as_ref().unwrap().save(&recipe).unwrap();
    let text = fs::read_to_string(&recipe).unwrap();
    assert!(!text.contains("zipwiz"));
    assert!(!text.contains("compression"));
    let reopened = Project::new(crate::recipe_at(&recipe).unwrap()).unwrap();
    assert!(!reopened.zipwiz);

    press(&mut app, KeyCode::Char(' '));
    assert!(!app.project.as_ref().unwrap().zipwiz);
}

#[test]
fn zipwiz_result_wraps_in_small_terminal() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("Orbit.ewz");
    let recipe = crate::recipe_at(Path::new("examples/orbit.json")).unwrap();
    package::pack(&recipe, &file, None).unwrap();
    let test = test_package(&file).unwrap();
    let without_spacing = |s: &str| {
        s.matches(|c: char| c.is_ascii_graphic())
            .collect::<String>()
    };
    for actual in [36_864, 65_536] {
        let report = exewiz::compression_report(65_536, actual);
        let mut app = Studio {
            page: Page::Report,
            report: Some(Report {
                path: file.clone(),
                test: test.clone(),
                compression: Some(report.clone()),
                output: None,
            }),
            ..Default::default()
        };
        let text = render(&mut app, 52, 15);
        assert!(text.contains("PASS"));
        assert!(without_spacing(&text).contains(&without_spacing(&report)));
    }
}

#[test]
fn saved_recipe_can_be_loaded_and_cannot_overwrite_files() {
    let folder = tempfile::tempdir().unwrap();
    let dir = folder.path().join("Hello World");
    fs::create_dir(&dir).unwrap();
    fs::write(
        dir.join("index.html"),
        "<!doctype html><title>Hello</title>",
    )
    .unwrap();
    let file = folder.path().join("recipe.json");
    let mut project = Project::web(dir.clone()).unwrap();
    project.change(Field::Mode, String::new());
    project.save(&file).unwrap();
    assert!(project.save(&file).is_err());
    assert!(project.save(&dir.join("inside.json")).is_err());
    let saved: Recipe = serde_json::from_slice(&fs::read(&file).unwrap()).unwrap();
    assert_eq!(saved.sources[0].root, Path::new("Hello World"));
    let recipe = crate::recipe_at(&file).unwrap();
    assert_eq!(recipe.mode, "install");
    assert_eq!(package::check(&recipe).unwrap(), vec!["web"]);
}

#[test]
fn tests_never_start_apps_and_confirmation_defaults_to_cancel() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("Orbit.ewz");
    let recipe = crate::recipe_at(Path::new("examples/orbit.json")).unwrap();
    package::pack(&recipe, &file, None).unwrap();
    let mut app = Studio::default();
    app.test(file.clone());
    for _ in 0..400 {
        app.poll().unwrap();
        if app.work.is_none() {
            break;
        }
        std::thread::sleep(Duration::from_millis(10));
    }
    assert_eq!(app.page, Page::Report);
    assert!(app.confirm.is_none());
    assert!(render(&mut app, 80, 24).contains("PASS"));
    for key in ['i', 'r'] {
        press(&mut app, KeyCode::Char(key));
        assert!(app.confirm.is_some());
        assert!(render(&mut app, 52, 15).contains("Confirm"));
        press(&mut app, KeyCode::Enter);
        assert!(app.confirm.is_none());
        assert!(app.work.is_none());
    }
    press(&mut app, KeyCode::Esc);
    assert_eq!(app.page, Page::Home);
}
