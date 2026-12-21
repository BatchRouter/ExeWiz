mod exewiz_sdk;
fn main() {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 3
        || !exewiz_sdk::save_path("tally").is_ok_and(|p| p.ends_with("slot-tally.txt"))
        || exewiz_sdk::save_path("../escape").is_ok()
    {
        std::process::exit(2);
    }
    if args[2] == "http" {
        use std::io::{Read, Write};
        let port = args[1].parse::<u16>().unwrap();
        let mut socket =
            std::net::TcpStream::connect((std::net::Ipv4Addr::LOCALHOST, port)).unwrap();
        socket.write_all(b"GET /probe HTTP/1.0\r\n\r\n").unwrap();
        let mut data = Vec::new();
        socket.take(128).read_to_end(&mut data).unwrap();
        let header = b"HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n";
        if data.len() != header.len() + 8 || !data.starts_with(header) {
            std::process::exit(2);
        }
        std::io::stdout().write_all(&data[header.len()..]).unwrap();
        return;
    }
    if args[2] == "media" {
        let mut b = std::fs::read("input.bin").unwrap();
        if b.len() != 2000 {
            std::process::exit(2);
        }
        for pixel in b[16..1040].chunks_exact_mut(4) {
            let alpha = pixel[3] as u32;
            for c in &mut pixel[..3] {
                *c = ((*c as u32 * alpha + 127) / 255) as u8;
            }
        }
        for pair in b[1040..].chunks_exact_mut(2) {
            let value = i16::from_le_bytes([pair[0], pair[1]]);
            pair.copy_from_slice(&((value as f64 * 0.5) as i16).to_le_bytes());
        }
        std::fs::write("output.bin", b).unwrap();
        return;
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
