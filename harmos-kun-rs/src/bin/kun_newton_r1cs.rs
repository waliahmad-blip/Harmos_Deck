//! kun newton r1cs - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::section3_newton_r1cs::{
    constraint_counts, elementary_from_power_sums, power_sums_from_eigenvalues,
};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: kun_newton_r1cs counts <d> | elementary <p1..pd> | fromlam <l1..ld>");
        std::process::exit(2);
    }
    match args[1].as_str() {
        "counts" => {
            let d: usize = args[2].parse().expect("d");
            let (muls, linears) = constraint_counts(d).expect("counts");
            println!("{muls} {linears}");
        }
        "elementary" => {
            let p: Vec<f64> = args[2..].iter().map(|s| s.parse().expect("p")).collect();
            let e = elementary_from_power_sums(&p).expect("elementary");
            let out: Vec<String> = e.iter().map(|x| format!("{x:.17e}")).collect();
            println!("{}", out.join(" "));
        }
        "fromlam" => {
            let lam: Vec<f64> = args[2..].iter().map(|s| s.parse().expect("lam")).collect();
            let p = power_sums_from_eigenvalues(&lam).expect("power sums");
            let out: Vec<String> = p.iter().map(|x| format!("{x:.17e}")).collect();
            println!("{}", out.join(" "));
        }
        other => { eprintln!("unknown mode: {other}"); std::process::exit(2); }
    }
}
