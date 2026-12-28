pub fn transform() {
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
}
