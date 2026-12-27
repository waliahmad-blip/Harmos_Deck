//! kun cross field - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::cross_field::{cross_field_check, golden_vector};

fn parse_ints(args: &[String]) -> Vec<i64> {
    args.iter().map(|s| s.parse().expect("int")).collect()
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: kun_cross_field golden | check <weights...> -- <xs...>");
        std::process::exit(2);
    }
    match args[1].as_str() {
        "golden" => match golden_vector() {
            Ok(r) => println!(
                "{} {} {} {} {} {}",
                r.exact, r.koalabear, r.mersenne31,
                r.in_safe_range as i32, r.agree as i32, r.provenance_ok as i32
            ),
            Err(e) => { eprintln!("{e}"); std::process::exit(1); }
        },
        "check" => {
            let rest: Vec<String> = args[2..].to_vec();
            let sep = rest.iter().position(|s| s == "--");
            let sep = match sep {
                Some(i) => i,
                None => { eprintln!("check needs weights -- xs"); std::process::exit(2); }
            };
            let weights = parse_ints(&rest[..sep]);
            let xs = parse_ints(&rest[sep + 1..]);
            match cross_field_check(&weights, &xs) {
                Ok(r) => println!(
                    "{} {} {} {} {} {}",
                    r.exact, r.koalabear, r.mersenne31,
                    r.in_safe_range as i32, r.agree as i32, r.provenance_ok as i32
                ),
                Err(e) => { eprintln!("{e}"); std::process::exit(1); }
            }
        }
        other => { eprintln!("unknown mode: {other}"); std::process::exit(2); }
    }
}
