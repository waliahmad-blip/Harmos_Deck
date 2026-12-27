//! kun biortho r1cs - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::biorthogonality_r1cs::{constraint_counts, verify_witness, witness_assignment};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: kun_biortho_r1cs counts <d> | check <d> <vals...>");
        std::process::exit(2);
    }
    match args[1].as_str() {
        "counts" => {
            let d: usize = args[2].parse().expect("d");
            let (m, l) = constraint_counts(d).expect("counts");
            println!("{m} {l}");
        }
        "check" => {
            // check <d> <k re im (d*d)> <phi re im (d)> <psi re im (d)> <eres re im>
            let d: usize = args[2].parse().expect("d");
            let need = 2 * d * d + 4 * d + 2;
            if args.len() != 3 + need {
                eprintln!("check needs {need} values after d");
                std::process::exit(2);
            }
            let mut idx = 3;
            let mut k: Vec<Vec<(f64, f64)>> = vec![vec![(0.0, 0.0); d]; d];
            for i in 0..d {
                for j in 0..d {
                    let re: f64 = args[idx].parse().expect("k re");
                    let im: f64 = args[idx + 1].parse().expect("k im");
                    k[i][j] = (re, im);
                    idx += 2;
                }
            }
            let mut phi: Vec<(f64, f64)> = vec![(0.0, 0.0); d];
            let mut psi: Vec<(f64, f64)> = vec![(0.0, 0.0); d];
            for m in 0..d {
                phi[m] = (args[idx].parse().expect("phi re"), args[idx + 1].parse().expect("phi im"));
                idx += 2;
            }
            for m in 0..d {
                psi[m] = (args[idx].parse().expect("psi re"), args[idx + 1].parse().expect("psi im"));
                idx += 2;
            }
            let eres = (args[idx].parse().expect("eres re"), args[idx + 1].parse().expect("eres im"));
            match witness_assignment(&k, &phi, &psi, eres) {
                Ok(w) => {
                    let ok = verify_witness(d, &w, 1e-9).unwrap_or(false);
                    println!("{}", if ok { 1 } else { 0 });
                }
                Err(_) => println!("0"),
            }
        }
        other => { eprintln!("unknown mode: {other}"); std::process::exit(2); }
    }
}
