use super::*;
use ratatui::{
    Frame,
    layout::{Constraint, Layout, Rect},
    style::{Color, Modifier, Style, Stylize},
    text::{Line, Span, Text},
    widgets::{Block, Clear, Paragraph, Wrap},
};

const BG: Color = Color::Rgb(14, 23, 33);
const PANEL: Color = Color::Rgb(22, 35, 49);
const BLUE: Color = Color::Rgb(123, 198, 255);
const SOFT: Color = Color::Rgb(165, 187, 206);
const INK: Color = Color::Rgb(230, 239, 249);
const MINT: Color = Color::Rgb(100, 224, 179);
const WARN: Color = Color::Rgb(255, 195, 115);
const EDGE: Color = Color::Rgb(57, 82, 105);
const FOCUS: Color = Color::Rgb(33, 70, 99);

fn clean(v: &str) -> String {
    v.chars()
        .map(|c| {
            if c.is_control() || matches!(c, '\u{202a}'..='\u{202e}'|'\u{2066}'..='\u{2069}') {
                '�'
            } else {
                c
            }
        })
        .collect()
}

fn panel(title: &str) -> Block<'_> {
    Block::bordered()
        .border_type(ratatui::widgets::BorderType::Rounded)
        .border_style(Style::new().fg(EDGE))
        .bg(PANEL)
        .fg(INK)
        .title(format!("  {title}  ").fg(BLUE).bold())
}

fn row(area: Rect, offset: u16) -> Rect {
    Rect::new(area.x, area.y.saturating_add(offset), area.width, 1)
}

fn inset(area: Rect, x: u16, y: u16) -> Rect {
    Rect::new(
        area.x + x,
        area.y + y,
        area.width.saturating_sub(x * 2),
        area.height.saturating_sub(y * 2),
    )
}

fn hint(frame: &mut Frame, rect: Rect, value: &str) {
    frame.render_widget(
        Paragraph::new(clean(value))
            .fg(SOFT)
            .wrap(Wrap { trim: false }),
        rect,
    )
}

fn selected(frame: &mut Frame, area: Rect, active: bool, spans: Vec<Span<'_>>) {
    let style = if active {
        Style::new().bg(FOCUS).fg(INK).add_modifier(Modifier::BOLD)
    } else {
        Style::new().fg(SOFT)
    };
    let marker = if active {
        " › ".fg(BLUE)
    } else {
        "   ".into()
    };
    let line = Line::from(std::iter::once(marker).chain(spans).collect::<Vec<_>>());
    frame.render_widget(Paragraph::new(line).style(style), area);
}

fn home(frame: &mut Frame, area: Rect, app: &Studio) {
    let wide = area.width >= 76;
    let [left, right] = Layout::horizontal([
        Constraint::Length(if wide { 33 } else { area.width }),
        Constraint::Fill(1),
    ])
    .spacing(1)
    .areas(area);
    frame.render_widget(panel("Start"), left);
    let list = inset(left, 1, 1);
    let rows = START.len() as u16;
    let step = if list.height > rows * 2 { 2 } else { 1 };
    for (i, (name, _)) in START.iter().enumerate() {
        let y = (i as u16 + 1) * step - 1;
        selected(
            frame,
            row(list, y),
            app.menu == i,
            vec![format!("{}  ", i + 1).fg(BLUE), (*name).into()],
        );
    }
    if app.project.is_some() && list.height > rows * step {
        selected(
            frame,
            row(list, list.height - 1),
            false,
            vec!["D  ".fg(MINT), "Resume draft".into()],
        );
    }
    if !wide {
        let y = rows * step;
        if list.height >= y + 3 {
            hint(
                frame,
                Rect::new(list.x + 2, list.y + y, list.width - 4, 2),
                START[app.menu].1,
            );
        }
        return;
    }
    frame.render_widget(panel("Workflow"), right);
    let area = inset(right, 3, 1);
    let tips = [
        [
            "Pick the folder with index.html.",
            "Choose Run or Install.",
            "Build and test the package.",
        ],
        [
            "Add Windows, Linux and macOS.",
            "Include both x64 and ARM64.",
            "Check coverage before building.",
        ],
        [
            "Choose a .json recipe.",
            "Review paths, ID and version.",
            "Build a new file without overwriting.",
        ],
        [
            "Verify files and signatures.",
            "Stage and compare every target.",
            "Run locally only if you choose.",
        ],
        [
            "Choose an installed copy.",
            "Test its packaged files.",
            "Review before launching.",
        ],
        [
            "Choose a clean folder with main.lua.",
            "Select the script if it has another name.",
            "Build and test the portable package.",
        ],
        [
            "Choose a folder with main.wasm.",
            "Use a WASI Preview 1 command module.",
            "Build and test the portable package.",
        ],
        [
            "Choose a package, recipe or project.",
            "Read the coverage and next steps.",
            "Release tests still run separately.",
        ],
    ];
    let mut lines = vec![
        Line::from(START[app.menu].0.fg(INK).bold()),
        Line::from(START[app.menu].1.fg(SOFT)),
        Line::default(),
    ];
    for (i, tip) in tips[app.menu].iter().enumerate() {
        lines.push(Line::from(vec![
            format!("0{}  ", i + 1).fg(MINT),
            (*tip).fg(INK),
        ]));
        if area.height > 14 {
            lines.push(Line::default());
        }
    }
    if area.height >= 12 {
        lines.extend([
            Line::default(),
            Line::from("Working folder".fg(BLUE)),
            Line::from(
                clean(
                    &std::env::current_dir()
                        .unwrap_or_default()
                        .display()
                        .to_string(),
                )
                .fg(SOFT),
            ),
        ]);
    }
    frame.render_widget(Paragraph::new(lines).wrap(Wrap { trim: true }), area);
}

fn build(frame: &mut Frame, area: Rect, project: &Project) {
    let fields = project.fields();
    let target = project
        .recipe
        .sources
        .first()
        .map_or("", |s| s.target.as_str());
    let portable = package::is_portable_target(target);
    let title = format!(
        "{}   ·   {} / {}   ·   {}",
        match target {
            "web" => "Browser app",
            "lua" => "Lua script",
            "wasi" => "WASI program",
            _ => "Native builds",
        },
        project.selected + 1,
        fields.len(),
        if project.checked { "Checked" } else { "Draft" }
    );
    frame.render_widget(panel(&title), area);
    let list = inset(area, 1, 1);
    let start = (project.selected + 1).saturating_sub(list.height as usize);
    for (offset, field) in fields
        .iter()
        .skip(start)
        .take(list.height as usize)
        .enumerate()
    {
        let label = match *field {
            Field::Root(i) if !portable => {
                format!("{} folder", clean(&project.recipe.sources[i].target))
            }
            Field::Entry(_) if !portable => "  ↳ Entry point".to_owned(),
            field => field.title().into(),
        };
        let value = clean(&project.value(*field));
        let color = match field {
            Field::Mode | Field::Sign | Field::Compression => BLUE,
            Field::Output => MINT,
            _ => INK,
        };
        let item = if value.is_empty() && *field != Field::Update {
            "Required".fg(WARN)
        } else if value.is_empty() {
            "Optional".fg(SOFT)
        } else {
            value.fg(color)
        };
        selected(
            frame,
            row(list, offset as u16),
            project.selected == start + offset,
            vec![format!("{label:<23}").into(), item],
        );
    }
}

fn scrollable(frame: &mut Frame, area: Rect, lines: Vec<Line<'_>>, offset: &mut u16) {
    let mut wrapped = Vec::new();
    for line in lines {
        if line.width() <= area.width as usize {
            wrapped.push(line);
            continue;
        }
        let mut current = Line::default();
        for span in line.spans {
            let mut s = String::new();
            for c in span.content.chars() {
                let width = Span::raw(c.to_string()).width();
                if current.width() + Span::raw(&s).width() + width > area.width as usize {
                    current.push_span(Span::styled(std::mem::take(&mut s), span.style));
                    wrapped.push(std::mem::take(&mut current));
                }
                s.push(c);
            }
            current.push_span(Span::styled(s, span.style));
        }
        wrapped.push(current);
    }
    *offset = (*offset).min(
        wrapped
            .len()
            .saturating_sub(area.height as usize)
            .min(u16::MAX as usize) as u16,
    );
    frame.render_widget(Paragraph::new(wrapped).scroll((*offset, 0)), area);
}

fn report(frame: &mut Frame, area: Rect, data: &Report, offset: &mut u16) {
    let info = &data.test.info;
    let target = info.targets.first().map_or("", String::as_str);
    let mut lines = vec![Line::from(vec![
        " PASS ".bg(MINT).fg(BG).bold(),
        format!(
            "  {}   {}   ·   {}",
            clean(&info.name),
            info.version,
            info.mode
        )
        .fg(INK)
        .bold(),
    ])];
    if let Some(compression) = &data.compression {
        lines.push(Line::from(clean(compression).fg(MINT)));
    }
    lines.push(Line::from(
        format!("Requires ExeWiz {}+", info.minimum_launcher()).fg(SOFT),
    ));
    if let Some(output) = &data.output {
        lines.push(Line::from("Program output".fg(BLUE)));
        lines.extend(output.lines().map(|line| Line::from(clean(line).fg(INK))));
    }
    lines.extend([
        Line::from(clean(&data.path.display().to_string()).fg(SOFT)),
        Line::default(),
        Line::from(
            match target {
                "web" => "Browser payload  ·  Windows / Linux / macOS",
                "lua" => "Lua payload  ·  Windows / Linux / macOS",
                "wasi" => "WASI payload  ·  Windows / Linux / macOS",
                _ => "Native payloads  ·  required targets",
            }
            .fg(BLUE),
        ),
    ]);
    for target in &data.test.results {
        lines.push(Line::from(vec![
            " ✓  ".fg(MINT),
            format!("{:<15}", target.target).fg(INK),
            format!(
                "{:>4} {:<5}   {:>9} B   ",
                target.files,
                if target.files == 1 { "file" } else { "files" },
                target.bytes
            )
            .fg(SOFT),
            clean(&target.entry).fg(INK),
        ]));
    }
    lines.push(Line::default());
    lines.push(Line::from(vec![
        "App ID   ".fg(SOFT),
        info.id.clone().fg(INK),
    ]));
    lines.push(Line::from(vec![
        "SHA-256  ".fg(SOFT),
        info.digest.clone().fg(INK),
    ]));
    lines.push(match &info.signer {
        Some(key) => Line::from(vec!["Key      ".fg(MINT), key.clone().fg(INK)]),
        None => Line::from("Unsigned package".fg(WARN)),
    });
    lines.push(Line::from(
        "Integrity and extraction passed. No app was run during testing.".fg(MINT),
    ));
    lines.push(Line::from(
        "Check real runtime behavior on each intended OS.".fg(SOFT),
    ));
    frame.render_widget(panel("Test report"), area);
    scrollable(frame, inset(area, 2, 1), lines, offset);
}

fn edit(frame: &mut Frame, area: Rect, editor: &Edit) {
    frame.render_widget(panel(editor.field.title()), area);
    let inside = inset(area, 2, 1);
    let input = Rect::new(inside.x, inside.y + 3, inside.width, 1);
    hint(
        frame,
        Rect::new(inside.x, inside.y, inside.width, 2),
        editor.field.hint(),
    );
    let prefix = clean(&editor.text[..editor.cursor]);
    let suffix = clean(&editor.text[editor.cursor..]);
    let mut start = 0;
    let mut width = Span::raw(&prefix).width();
    for (i, c) in prefix.char_indices() {
        if width < input.width as usize - 1 {
            break;
        }
        width = width.saturating_sub(Span::raw(c.to_string()).width());
        start = i + c.len_utf8();
    }
    frame.render_widget(
        Paragraph::new(format!("{}{suffix}", &prefix[start..]))
            .fg(INK)
            .bg(FOCUS),
        input,
    );
    frame.set_cursor_position((input.x + width as u16, input.y));
    let browse = editor.field.browsable();
    if browse && inside.height >= 6 {
        frame.render_widget(
            Line::from(vec![
                "F2  ".fg(MINT).bold(),
                "Browse files and folders".fg(SOFT),
            ]),
            row(inside, 5),
        );
    }
}

fn browser(frame: &mut Frame, area: Rect, picker: &Picker) {
    frame.render_widget(
        panel(if picker.file_or_folder {
            "Choose a file or folder"
        } else if picker.folder {
            "Choose a folder"
        } else {
            "Choose a file"
        }),
        area,
    );
    let inside = inset(area, 1, 1);
    frame.render_widget(
        Line::from(format!("  {}", clean(&picker.dir.display().to_string())).fg(BLUE)),
        row(inside, 0),
    );
    let count = inside.height.saturating_sub(2) as usize;
    let start = (picker.index + 1).saturating_sub(count);
    for (n, path) in picker.paths.iter().skip(start).take(count).enumerate() {
        let label = if path == &picker.dir {
            "Use this folder".fg(MINT)
        } else if Some(path.as_path()) == picker.dir.parent() {
            "..   Parent folder".fg(SOFT)
        } else {
            let name = clean(&path.file_name().unwrap_or_default().to_string_lossy());
            if path.is_dir() {
                format!("{name}/").fg(BLUE)
            } else {
                name.fg(INK)
            }
        };
        selected(
            frame,
            row(inside, n as u16 + 2),
            picker.index == start + n,
            vec![label],
        );
    }
}

fn overlay(area: Rect, max_width: u16, height: u16) -> Rect {
    let width = max_width.min(area.width.saturating_sub(2));
    let height = height.min(area.height);
    Rect::new(
        area.x + (area.width - width) / 2,
        area.y + (area.height - height) / 2,
        width,
        height,
    )
}

pub(super) fn draw(frame: &mut Frame, app: &mut Studio) {
    let size = frame.area();
    frame.render_widget(Block::default().bg(BG).fg(INK), size);
    if size.width < 52 || size.height < 15 {
        hint(frame, size, "Enlarge to 52 × 15 or more. Ctrl+C exits.");
        return;
    }
    let area = inset(size, 1, 0);
    let [bar, body, status, keys] = Layout::vertical([
        Constraint::Length(2),
        Constraint::Fill(1),
        Constraint::Length(2),
        Constraint::Length(1),
    ])
    .areas(area);
    let page = match app.page {
        Page::Home => "Start",
        Page::Build => "Build",
        Page::Report => "Test",
        Page::Doctor => "Doctor",
        Page::Library => "Library",
    };
    frame.render_widget(
        Line::from(vec![
            " EW ".bg(BLUE).fg(BG).bold(),
            "  ExeWiz".fg(INK).bold(),
            "   /   ".fg(EDGE),
            page.fg(BLUE),
            format!("    v{}", env!("CARGO_PKG_VERSION")).fg(SOFT),
        ]),
        row(bar, 0),
    );
    let (mut help, mut keys_text) = match app.page {
        Page::Home => {
            home(frame, body, app);
            (
                "One package for Windows, Linux and macOS.  .ewz / .ewiz",
                if app.project.is_some() {
                    "↑↓ Select  Enter Open  1–8 Jump  D Draft  Q Quit"
                } else {
                    "↑↓ Select    Enter Open    1–8 Shortcuts    Q Quit"
                },
            )
        }
        Page::Build => {
            let project = app.project.as_ref().unwrap();
            build(frame, body, project);
            (
                project.fields()[project.selected].hint(),
                if size.width < 62 {
                    "Enter Edit  C Check  D Doctor  B Build  S Save"
                } else {
                    "Enter Edit  C Check  D Doctor  B Build+test  S Save  Esc"
                },
            )
        }
        Page::Library => {
            frame.render_widget(panel("Installed apps"), body);
            let area = inset(body, 1, 1);
            if app.library.is_empty() {
                hint(
                    frame,
                    inset(area, 2, 1),
                    "No installed apps yet. Test a package and choose Install to add one.",
                );
            }
            let start = (app.selected + 1).saturating_sub(area.height as usize);
            for (n, item) in app
                .library
                .iter()
                .skip(start)
                .take(area.height as usize)
                .enumerate()
            {
                selected(
                    frame,
                    row(area, n as u16),
                    app.selected == n + start,
                    vec![
                        clean(&item.info.name).fg(INK),
                        format!("    {}    {}", item.info.version, item.info.id).fg(BLUE),
                    ],
                );
            }
            (
                "Select an installed copy to verify its contents.",
                "↑↓ Select    Enter Test   Esc Back    Q Quit",
            )
        }
        Page::Report => {
            report(frame, body, app.report.as_ref().unwrap(), &mut app.offset);
            (
                "Run only if you trust the source.",
                if app.previous == Page::Library {
                    "R Run    T Retest    ↑↓ Scroll    Esc Back"
                } else {
                    "R Run    I Install    T Retest    ↑↓ Scroll    Esc Back"
                },
            )
        }
        Page::Doctor => {
            frame.render_widget(panel("Compatibility report"), body);
            let report = app.diagnosis.as_ref().unwrap();
            let lines = report
                .to_string()
                .lines()
                .map(|line| Line::from(clean(line).fg(INK)))
                .collect();
            scrollable(frame, inset(body, 2, 1), lines, &mut app.offset);
            ("Read-only checks", "↑↓ Scroll    Esc Back    Q Quit")
        }
    };
    if let Some(editor) = &app.editor {
        frame.render_widget(Clear, body);
        if let Some(picker) = &app.picker {
            browser(frame, body, picker);
            keys_text = "↑↓ Select   Enter Open   Backspace Up   Esc Back";
        } else {
            edit(frame, body, editor);
            keys_text = "Enter Apply   Ctrl+U Clear   Esc Cancel";
        }
        help = if editor.field.path() {
            "Paths may be relative to your working folder."
        } else {
            "Use ← and → to move within the field. Esc keeps the previous value."
        };
    }
    if let Some(work) = &app.work {
        let spinner = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"][work.tick % 10];
        frame.render_widget(
            Paragraph::new(format!("{spinner}  {}", work.label))
                .fg(MINT)
                .wrap(Wrap { trim: true }),
            status,
        );
        keys_text = "Please wait for the current operation to finish.";
    } else if let Some(error) = &app.error {
        frame.render_widget(Clear, body);
        frame.render_widget(
            panel("Action needed").border_style(Style::new().fg(WARN)),
            body,
        );
        let lines = error
            .lines()
            .map(|v| Line::from(clean(v).fg(INK)))
            .collect();
        scrollable(frame, inset(body, 2, 1), lines, &mut app.offset);
        hint(frame, status, "Your draft has been kept.");
        keys_text = "↑↓ Scroll   Enter Return   Esc Back";
    } else if let Some(intent) = app.confirm {
        let report = app.report.as_ref().unwrap();
        let info = &report.test.info;
        let area = overlay(body, 80, 11);
        frame.render_widget(Clear, area);
        let verb = if intent == Intent::Launch {
            "Run this version?"
        } else {
            "Install and approve direct launch?"
        };
        frame.render_widget(panel(verb).border_style(Style::new().fg(WARN)), area);
        let text = Text::from(vec![
            Line::from(
                format!("{}  {}", clean(&info.name), info.version)
                    .fg(INK)
                    .bold(),
            ),
            Line::from(
                format!(
                    "{}   ·   {}",
                    info.id,
                    if info.signer.is_none() {
                        "Unsigned"
                    } else {
                        "Signed, verify publisher"
                    }
                )
                .fg(WARN),
            ),
            Line::default(),
            Line::from(match info.targets.first().map(String::as_str) {
                Some("web") => "Browser apps can use the network.",
                Some("lua" | "wasi") => "The ExeWiz runtime runs the packaged entry.",
                _ => "Native apps run with your account's permissions.",
            }),
            Line::from(if intent == Intent::Install {
                "This will keep a copy with updates off and allow direct launch."
            } else {
                "Runs the tested version on this computer."
            }),
        ]);
        frame.render_widget(
            Paragraph::new(text).wrap(Wrap { trim: true }),
            inset(area, 2, 1),
        );
        hint(
            frame,
            status,
            "Continue only if you trust this application.",
        );
        keys_text = "Y Confirm    N / Enter / Esc Cancel";
    } else if !app.notice.is_empty() && app.editor.is_none() {
        frame.render_widget(
            Paragraph::new(clean(&app.notice))
                .fg(MINT)
                .wrap(Wrap { trim: false }),
            status,
        );
    } else {
        hint(frame, status, help);
    }
    frame.render_widget(Paragraph::new(keys_text).fg(BLUE).bold(), keys);
}
