use crate::model;
use eframe::egui::{ColorImage, Event, Rect, Ui, ViewportCommand};

pub struct Trial {
    start: f64,
    last: f64,
    intervals: Vec<f64>,
    requested: usize,
    samples: Vec<[u64; 2]>,
    pub result: Option<(usize, String)>,
}

// The image and shader occupy disjoint areas without labels or changing text.
fn sample(image: &ColorImage, area: Rect, scale: f32) -> u64 {
    let mut total = 0;
    for y in ((area.top() * scale) as usize..image.height().min((area.bottom() * scale) as usize))
        .step_by(4)
    {
        for x in ((area.left() * scale) as usize
            ..image.width().min((area.right() * scale) as usize))
            .step_by(4)
        {
            let color = image[(x, y)];
            if color.b() > 100 || color.r() > 120 {
                total += (x + 4096 * y) as u64 * color.b() as u64;
            }
        }
    }
    total
}

impl Trial {
    pub fn start(now: f64) -> Self {
        Self {
            start: now,
            last: now,
            intervals: Vec::new(),
            requested: 0,
            samples: Vec::new(),
            result: None,
        }
    }

    pub fn tick(&mut self, ui: &Ui, now: f64, areas: [Rect; 2]) {
        if self.result.is_some() {
            return;
        }
        if now > self.last {
            self.intervals.push((now - self.last) * 1000.);
        }
        self.last = now;
        if let Some(frame) = ui.input(|i| {
            i.events.iter().find_map(|e| match e {
                Event::Screenshot { image, .. } => Some(image.clone()),
                _ => None,
            })
        }) {
            self.samples
                .push(areas.map(|r| sample(&frame, r, ui.ctx().pixels_per_point())));
        }
        let elapsed = now - self.start;
        if self.requested == self.samples.len()
            && self.requested < 3
            && elapsed > 0.15 + 1.6 * self.requested as f64
        {
            self.requested += 1;
            ui.ctx()
                .send_viewport_cmd(ViewportCommand::Screenshot(Default::default()));
        }
        let n = self.intervals.len();
        if elapsed < 6. || n == 0 {
            return;
        }
        self.intervals.sort_by(f64::total_cmp);
        let median = self.intervals[(n - 1) / 2];
        let p95 = self.intervals[(95 * n - 1) / 100];
        let mut passed =
            usize::from(model::verify()) + usize::from(n > 1 && median > 0. && p95 >= median);
        for region in 0..2 {
            if self.samples.len() == 3
                && self.samples.iter().all(|pair| pair[region] != 0)
                && self
                    .samples
                    .windows(2)
                    .any(|s| s[0][region] != s[1][region])
            {
                passed += 1;
            }
        }
        let metrics = format!(
            "{:.1} FPS     Median {median:.2} ms     p95 {p95:.2} ms",
            n as f64 / elapsed
        );
        println!("Rust native | {elapsed:.3} s | {n} frames | {metrics} | {passed}/4 passed");
        self.result = Some((passed, metrics));
    }
}
