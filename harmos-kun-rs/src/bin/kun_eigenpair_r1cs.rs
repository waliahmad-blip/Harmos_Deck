//! kun eigenpair r1cs - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::section4_eigenpair_r1cs::{constraint_counts, residuals};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: kun_eigenpair_r1cs counts <d> | residual <d> <vals...>");
        std::process::exit(2);
    }
    let mode = &args[1];
    let d: usize = args[2].parse().expect("d");
    match mode.as_str() {
        "counts" => {
            let (muls, linears) = constraint_counts(d).expect("counts");
            println!("{muls} {linears}");
        }
        "residual" => {
            let need = 4 * d * d + d;
            if args.len() != 3 + need {
                eprintln!("residual needs {need} values after d");
                std::process::exit(2);
            }
            let mut m: Vec<Vec<(f64, f64)>> = vec![vec![(0.0, 0.0); d]; d];
            let mut v: Vec<Vec<(f64, f64)>> = vec![vec![(0.0, 0.0); d]; d];
            let mut lam: Vec<f64> = vec![0.0; d];
            let mut idx = 3;
            for i in 0..d {
                for j in 0..d {
                    let re: f64 = args[idx].parse().expect("m re");
                    let im: f64 = args[idx + 1].parse().expect("m im");
                    m[i][j] = (re, im);
                    idx += 2;
                }
            }
            for i in 0..d {
                for j in 0..d {
                    let re: f64 = args[idx].parse().expect("v re");
                    let im: f64 = args[idx + 1].parse().expect("v im");
                    v[i][j] = (re, im);
                    idx += 2;
                }
            }
            for i in 0..d {
                lam[i] = args[idx].parse().expect("lam");
                idx += 1;
            }
            let r = residuals(&m, &v, &lam).expect("residuals");
            let out: Vec<String> = r.iter().map(|x| format!("{x:.17e}")).collect();
            println!("{}", out.join(" "));
        }
        other => { eprintln!("unknown mode: {other}"); std::process::exit(2); }
    }
}
