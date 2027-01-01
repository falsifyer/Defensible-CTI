#![forbid(unsafe_code)]
use std::fs;
type Row = (Vec<f64>, f64);
fn sigmoid(z: f64) -> f64 {
    1. / (1. + (-z).exp())
}
fn linear(w: &[f64], x: &[f64]) -> f64 {
    assert_eq!(w.len(), x.len() + 1);
    w[0] + x.iter().zip(&w[1..]).map(|(a, b)| a * b).sum::<f64>()
}
// Batch gradient descent. The intercept is unpenalized.
fn fit(rows: &[Row]) -> Vec<f64> {
    let mut w = vec![0.; rows[0].0.len() + 1];
    for _ in 0..600 {
        let mut g = vec![0.; w.len()];
        for (x, y) in rows {
            let error = sigmoid(linear(&w, x)) - y;
            g[0] += error;
            for (k, v) in x.iter().enumerate() {
                g[k + 1] += error * v;
            }
        }
        for j in 0..w.len() {
            w[j] -= 0.15 * (g[j] / rows.len() as f64 + if j > 0 { 0.001 * w[j] } else { 0. });
        }
    }
    w
}
fn stats(rows: &[Row]) -> RowStats {
    let n = rows.len() as f64;
    let mut params = vec![];
    for j in 0..rows[0].0.len() {
        let mean = rows.iter().map(|r| r.0[j]).sum::<f64>() / n;
        let var = rows.iter().map(|r| (r.0[j] - mean).powi(2)).sum::<f64>() / n;
        params.push((mean, var.max(0.01)));
    }
    params
}
type RowStats = Vec<(f64, f64)>;
fn gaussian(x: &[f64], p: &RowStats) -> f64 {
    -0.5 * x
        .iter()
        .zip(p)
        .map(|(v, (m, s))| s.ln() + (v - m).powi(2) / s)
        .sum::<f64>()
}
fn main() {
    let data = fs::read_to_string("features.txt").unwrap();
    let mut sets: [Vec<Row>; 3] = Default::default();
    for line in data.lines() {
        let v: Vec<usize> = line
            .split_whitespace()
            .map(|s| s.parse().unwrap())
            .collect();
        assert!(v.len() == 10 && v[0] < 10 && v[1] <= 1);
        sets[match v[0] {
            0..=5 => 0,
            6..=7 => 1,
            _ => 2,
        }]
        .push((
            v[2..].iter().map(|n| (*n as f64).ln_1p()).collect(),
            v[1] as f64,
        ));
    }
    let normal = stats(&sets[0]);
    for set in &mut sets {
        for (x, _) in set {
            for (v, (m, s)) in x.iter_mut().zip(&normal) {
                *v = (*v - m) / s.sqrt();
            }
        }
    }
    let [train, cal, test] = sets;
    let w = fit(&train);
    let class = |y: f64| {
        stats(
            &train
                .iter()
                .filter(|r| r.1 == y)
                .cloned()
                .collect::<Vec<_>>(),
        )
    };
    let (neg, pos) = (class(0.), class(1.));
    let prior = train.iter().map(|r| r.1).sum::<f64>() / train.len() as f64;
    let scores = |x: &[f64]| {
        [
            linear(&w, x),
            (gaussian(x, &pos) - gaussian(x, &neg) + (prior / (1. - prior)).ln()).clamp(-12., 12.),
        ]
    };
    let calibrate = |j: usize| {
        fit(&cal
            .iter()
            .map(|(x, y)| (vec![scores(x)[j]], *y))
            .collect::<Vec<_>>())
    };
    let (a, b) = (calibrate(0), calibrate(1));
    let mut output = String::new();
    for (x, y) in &test {
        let [l, g] = scores(x);
        output += &format!(
            "[{y},{prior:.9},{:.9},{:.9},{:.9},{:.9}],\n",
            sigmoid(l),
            sigmoid(linear(&a, &[l])),
            sigmoid(g),
            sigmoid(linear(&b, &[g]))
        );
    }
    let results = format!(
        r#"{{"sizes":[{},{},{}],"rows":[{}]}}"#,
        train.len(),
        cal.len(),
        test.len(),
        output.trim_end_matches(",\n")
    );
    fs::write("predictions.json", &results).unwrap();
    fs::write(
        "Panel-V6.html",
        include_str!("panel.html").replace("/*DATA*/", &results),
    )
    .unwrap();
}
#[test]
fn midpoint() {
    assert_eq!(sigmoid(0.), 0.5);
}
#[test]
fn learning() {
    let w = fit(&[(vec![-1.], 0.), (vec![1.], 1.)]);
    assert!(w[1] > 0. && w[0].abs() < 1e-8);
}
#[test]
fn constant_feature() {
    assert!(gaussian(&[0.], &stats(&[(vec![0.], 0.)])).is_finite());
}
