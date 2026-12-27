//! kun zk blinding - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::zk_blinding::{derive_challenge, reconstruct, split_seeded};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: kun_zk_blinding split <v> <seed> | sum <v> <seed> | challenge <counter>");
        std::process::exit(2);
    }
    match args[1].as_str() {
        "split" => {
            let v: i128 = args[2].parse().expect("v");
            let seed: u64 = args[3].parse().expect("seed");
            match split_seeded(v, seed) {
                Ok((a, b)) => println!("{} {}", a.value, b.value),
                Err(e) => { eprintln!("{e}"); std::process::exit(1); }
            }
        }
        "sum" => {
            let v: i128 = args[2].parse().expect("v");
            let seed: u64 = args[3].parse().expect("seed");
            match split_seeded(v, seed) {
                Ok((a, b)) => println!("{}", reconstruct(&a, &b).unwrap_or(i128::MIN)),
                Err(e) => { eprintln!("{e}"); std::process::exit(1); }
            }
        }
        "challenge" => {
            let counter: u64 = args[2].parse().expect("counter");
            match derive_challenge(b"kun-zk-transcript", b"session", counter) {
                Ok(c) => println!("{}", hex_encode(&c)),
                Err(e) => { eprintln!("{e}"); std::process::exit(1); }
            }
        }
        other => { eprintln!("unknown mode: {other}"); std::process::exit(2); }
    }
}

fn hex_encode(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}
