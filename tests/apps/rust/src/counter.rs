pub fn next(count: u16, event: &str) -> Option<u16> {
    let source = std::fs::read_to_string("assets/counter/limit.txt").ok()?;
    let limit = source.trim().parse::<u16>().ok()?;
    match event {
        "add" => Some(count.saturating_add(1).min(limit)),
        "undo" => Some(count.saturating_sub(1)),
        "reset" => Some(0),
        _ => None,
    }
}
