#[derive(Default)]
pub struct Tally {
    pub count: u16,
    pub limit: u16,
}

impl Tally {
    pub fn from_settings(input: &str) -> Option<Self> {
        let digits = input
            .strip_suffix("\r\n")
            .or_else(|| input.strip_suffix('\n'))
            .unwrap_or(input);
        if !digits.bytes().all(|b| b.is_ascii_digit()) {
            return None;
        }
        let limit = digits.parse().ok()?;
        (1..=999)
            .contains(&limit)
            .then_some(Self { count: 0, limit })
    }
    pub fn add(&mut self) {
        self.count = (self.count + 1).min(self.limit);
    }
    pub fn undo(&mut self) {
        self.count = self.count.saturating_sub(1);
    }
    pub fn reset(&mut self) {
        self.count = 0;
    }
}

pub struct Motion {
    pub angle: f32,
    pub morph: f32,
    pub x: f32,
    pub y: f32,
}
impl Motion {
    pub fn at(time: f64) -> Self {
        let angle = ((time % 6.) * std::f64::consts::TAU / 6.) as f32;
        let wave = |period: f64| (1. - ((time % period) * 2. / period - 1.).abs()) as f32;
        Self {
            angle,
            morph: (1. - angle.cos()) / 2.,
            x: wave(4.),
            y: wave(3.),
        }
    }
}
pub fn verify() -> bool {
    let Some(mut t) = Tally::from_settings("7\r\n") else {
        return false;
    };
    for _ in 0..10 {
        t.add();
    }
    if t.count != 7 {
        return false;
    }
    t.undo();
    if t.count != 6 {
        return false;
    }
    t.reset();
    t.undo();
    t.count == 0
        && Tally::from_settings("7x").is_none()
        && Motion::at(3.).morph == 1.
        && Motion::at(86400.).angle == 0.
        && Motion::at(2.).x == 1.
        && Motion::at(1.5).y == 1.
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn model() {
        assert!(verify());
        for bad in ["", "0", "+7", "7\n\n", "1000", "-1", "7\0"] {
            assert!(Tally::from_settings(bad).is_none());
        }
        assert_eq!(Motion::at(2.5).x, 0.75);
        assert_eq!(Motion::at(2.25).y, 0.5);
        assert_eq!(Motion::at(6.).morph, 0.);
    }
}
