//! kun sos r1cs - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::section6_sos_r1cs::{
    certificate_witness, constraint_counts, four_square, verify_witness,
};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!(
            "usage: kun_sos_r1cs counts <S> <P> | four <delta> | cert <tau> <rtilde> <S> <P>"
        );
        std::process::exit(2);
    }
    match args[1].as_str() {
        "counts" => {
            let s: usize = args[2].parse().expect("S");
            let p: usize = args[3].parse().expect("P");
            let (m, l) = constraint_counts(s, p).expect("counts");
            println!("{m} {l}");
        }
        "four" => {
            let delta: i64 = args[2].parse().expect("delta");
            match four_square(delta) {
                Ok((a, b, c, d)) => println!("{a} {b} {c} {d}"),
                Err(e) => { eprintln!("{e}"); std::process::exit(1); }
            }
        }
        "cert" => {
            let tau: i64 = args[2].parse().expect("tau");
            let r: i64 = args[3].parse().expect("rtilde");
            let s: usize = args[4].parse().expect("S");
            let p: usize = args[5].parse().expect("P");
            match certificate_witness(tau, r, s, p) {
                Ok(w) => {
                    let ok = verify_witness(s, p, &w).unwrap_or(false);
                    println!("{}", if ok { 1 } else { 0 });
                }
                Err(_) => println!("0"),
            }
        }
        other => { eprintln!("unknown mode: {other}"); std::process::exit(2); }
    }
}
