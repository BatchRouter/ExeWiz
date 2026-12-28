// Fixed input, dependent integer operations and one observable result.
fn main() {
    let mut value = std::hint::black_box(123456789u32);
    for _ in 0..1_000_000 {
        value = value
            .rotate_left(7)
            .wrapping_mul(1664525)
            .wrapping_add(1013904223);
    }
    println!("{value}");
}
