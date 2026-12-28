mod counter;
mod exewiz_sdk;
mod media;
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
        return media::transform();
    }
    let count = args[1].parse().unwrap();
    let next = counter::next(count, &args[2]).unwrap_or_else(|| std::process::exit(2));
    println!("{next}");
}
