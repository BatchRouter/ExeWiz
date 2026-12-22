use std::io::{self, Read};

fn sum() -> Option<i64> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let input: Box<dyn Read> = match args.as_slice() {
        [] => Box::new(io::stdin()),
        [path] => Box::new(std::fs::File::open(path).ok()?),
        _ => return None,
    };
    let mut bytes = vec![];
    input.take(4097).read_to_end(&mut bytes).ok()?;
    if bytes.len() > 4096 {
        return None;
    }
    let text = std::str::from_utf8(&bytes).ok()?;
    let mut values = text
        .split([' ', '\n', '\r', '\t'])
        .filter(|s| !s.is_empty());
    let parse = |s: &str| {
        if s.starts_with('+') {
            return None;
        }
        s.parse::<i32>().ok().map(i64::from)
    };
    let first = parse(values.next()?)?;
    values.try_fold(first, |total, s| Some(total + parse(s)?))
}

fn main() {
    match sum() {
        Some(total) => println!("{total}"),
        None => {
            eprintln!("invalid");
            std::process::exit(2);
        }
    }
}
