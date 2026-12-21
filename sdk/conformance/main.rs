mod exewiz_sdk;
fn main() {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 3
        || !exewiz_sdk::save_path("tally").is_ok_and(|p| p.ends_with("slot-tally.txt"))
        || exewiz_sdk::save_path("../escape").is_ok()
    {
        std::process::exit(2);
    }
    let count: u16 = args[1].parse().unwrap();
    let next = match args[2].as_str() {
        "add" => (count + 1).min(999),
        "undo" => count.saturating_sub(1),
        "reset" => 0,
        _ => std::process::exit(2),
    };
    println!("{next}");
}
