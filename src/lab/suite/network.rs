use anyhow::{Result, bail, ensure};
use std::io::{ErrorKind, Read, Write};
use std::net::{TcpListener, TcpStream, UdpSocket};
use std::time::{Duration, Instant};

const LIMIT: Duration = Duration::from_secs(2);

const GET: &[u8] = b"GET /probe HTTP/1.0\r\n\r\n";
const HEADER: &[u8] = b"HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n";

/// The adapter must read its own socket. Two runs distinguish a working reader
/// from one which silently accepts a short response.
pub(super) fn language(app: &super::App) -> Result<String> {
    for truncated in [false, true] {
        let listener = TcpListener::bind("127.0.0.1:0")?;
        listener.set_nonblocking(true)?;
        let mut random = [0; 4];
        getrandom::fill(&mut random)?;
        let token = hex::encode(random);
        let mut child = app
            .command()
            .arg(listener.local_addr()?.port().to_string())
            .arg("http")
            .stdin(std::process::Stdio::null())
            .stdout(std::process::Stdio::piped())
            .spawn()?;
        let deadline = Instant::now() + Duration::from_secs(10);
        let result = (|| -> Result<()> {
            let (mut socket, peer) = loop {
                match listener.accept() {
                    Ok(pair) => break pair,
                    Err(e)
                        if matches!(e.kind(), ErrorKind::WouldBlock | ErrorKind::Interrupted) =>
                    {
                        ensure!(
                            child.try_wait()?.is_none(),
                            "Adapter exited before connecting"
                        );
                        ensure!(Instant::now() < deadline, "Adapter connection timed out");
                        std::thread::sleep(Duration::from_millis(2));
                    }
                    Err(e) => return Err(e.into()),
                }
            };
            ensure!(peer.ip().is_loopback(), "Expected loopback");
            socket.set_nonblocking(false)?;
            socket.set_read_timeout(Some(LIMIT))?;
            socket.set_write_timeout(Some(LIMIT))?;
            socket.set_nodelay(true)?;
            serve(&mut socket, &token, truncated)?;
            drop(socket);
            while child.try_wait()?.is_none() {
                ensure!(Instant::now() < deadline, "Adapter did not exit");
                std::thread::sleep(Duration::from_millis(2));
            }
            Ok(())
        })();
        if result.is_err() {
            let _ = child.kill();
            let _ = child.wait();
        }
        result?;
        let out = child.wait_with_output()?;
        if truncated {
            ensure!(
                out.status.code() == Some(2) && out.stdout.is_empty(),
                "Expected rejection of a short HTTP response"
            );
        } else {
            ensure!(
                out.status.success() && out.stdout == token.as_bytes(),
                "HTTP body mismatch"
            );
        }
    }
    Ok(format!(
        "{} read 8 bytes and rejected a 7-byte body",
        app.language
    ))
}

fn serve(socket: &mut TcpStream, token: &str, truncated: bool) -> Result<()> {
    let mut request = [0; GET.len()];
    socket.read_exact(&mut request)?;
    ensure!(request == GET, "Unexpected adapter request");
    socket.write_all(HEADER)?;
    socket.write_all(&token.as_bytes()[..3])?;
    std::thread::sleep(Duration::from_millis(8));
    socket.write_all(&token.as_bytes()[3..if truncated { 7 } else { 8 }])?;
    Ok(())
}

pub(super) fn check(id: &str) -> Result<String> {
    if id == "N03" {
        let a = UdpSocket::bind("127.0.0.1:0")?;
        let b = UdpSocket::bind("127.0.0.1:0")?;
        b.set_read_timeout(Some(LIMIT))?;
        a.set_write_timeout(Some(LIMIT))?;
        let payload = b"EWZ\0\xff";
        a.send_to(payload, b.local_addr()?)?;
        let mut buf = [0; 32];
        let (n, sender) = b.recv_from(&mut buf)?;
        ensure!(
            sender == a.local_addr()? && &buf[..n] == payload,
            "Datagram mismatch"
        );
        return Ok("5 bytes via UDP".into());
    }
    let listener = TcpListener::bind(if id == "N05" {
        "[::1]:0"
    } else {
        "127.0.0.1:0"
    })?;
    let mut client = TcpStream::connect_timeout(&listener.local_addr()?, LIMIT)?;
    listener.set_nonblocking(true)?;
    let start = Instant::now();
    let (mut server, peer) = loop {
        match listener.accept() {
            Ok(pair) => break pair,
            Err(e)
                if matches!(e.kind(), ErrorKind::WouldBlock | ErrorKind::Interrupted)
                    && start.elapsed() < LIMIT =>
            {
                std::thread::sleep(Duration::from_millis(1))
            }
            Err(e) => return Err(e.into()),
        }
    };
    ensure!(
        peer == client.local_addr()? && peer.ip().is_loopback(),
        "Unexpected peer"
    );
    for socket in [&client, &server] {
        // Darwin can inherit the listening socket's nonblocking flag. Set the
        // stream mode explicitly before using read_exact with a deadline.
        socket.set_nonblocking(false)?;
        socket.set_read_timeout(Some(LIMIT))?;
        socket.set_write_timeout(Some(LIMIT))?;
    }
    match id {
        "N04" => {
            client.set_read_timeout(Some(Duration::from_millis(50)))?;
            ensure!(
                matches!(
                    client.read(&mut [0u8]).err().map(|e| e.kind()),
                    Some(ErrorKind::WouldBlock | ErrorKind::TimedOut)
                ),
                "No timeout"
            );
            return Ok("Read timed out as expected".into());
        }
        "N05" => {
            ensure!(peer.is_ipv6(), "Expected IPv6");
            return Ok("IPv6 loopback".into());
        }
        "N01" | "N02" => {}
        _ => bail!("Unknown network test"),
    }
    let (request, reply): (&[u8], &[u8]) = if id == "N02" {
        (
            b"GET /probe HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n",
            "HTTP/1.1 200 OK\r\nContent-Length: 5\r\nConnection: close\r\n\r\nÅ雪".as_bytes(),
        )
    } else {
        (b"\x00\x03EWZ", b"\x00\x02OK")
    };
    client.write_all(request)?;
    let mut data = vec![0; request.len()];
    server.read_exact(&mut data)?;
    ensure!(data == request, "Request mismatch");
    server.write_all(reply)?;
    drop(server);
    data.clear();
    client.take(1024).read_to_end(&mut data)?;
    ensure!(data == reply, "Response mismatch");
    Ok(format!(
        "{} bytes sent, {} received",
        request.len(),
        data.len()
    ))
}

#[cfg(test)]
mod tests {
    #[test]
    fn loopback_streams_wait_for_their_payload() {
        for _ in 0..12 {
            for id in ["N01", "N02"] {
                super::check(id).unwrap();
            }
        }
        let start = std::time::Instant::now();
        super::check("N04").unwrap();
        assert!(start.elapsed() >= std::time::Duration::from_millis(20));
    }
}
