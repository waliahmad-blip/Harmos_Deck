//! kun power sum r1cs - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::section2_power_sums_r1cs::{constraint_counts, witness_assignment};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 4 {
        eprintln!("usage: kun_power_sum_r1cs counts <d> <k> | trace <d> <k> <vals...>");
        std::process::exit(2);
    }
    let mode = &args[1];
    let d: usize = args[2].parse().expect("d");
    let k: usize = args[3].parse().expect("k");
    match mode.as_str() {
        "counts" => {
            let (muls, linears) = constraint_counts(d, k).expect("counts");
            println!("{muls} {linears}");
        }
        "trace" => {
            let need = 2 * d * d;
            if args.len() != 4 + need {
                eprintln!("trace needs {need} values after d and k");
                std::process::exit(2);
            }
            let mut rho: Vec<Vec<(f64, f64)>> = vec![vec![(0.0, 0.0); d]; d];
            let mut idx = 4;
            for i in 0..d {
                for j in 0..d {
                    let re: f64 = args[idx].parse().expect("re");
                    let im: f64 = args[idx + 1].parse().expect("im");
                    rho[i][j] = (re, im);
                    idx += 2;
                }
            }
            let w = witness_assignment(&rho, k).expect("witness");
            println!("{:.17e} {:.17e}", w["trace_re"], w["trace_im"]);
        }
        other => { eprintln!("unknown mode: {other}"); std::process::exit(2); }
    }
}
