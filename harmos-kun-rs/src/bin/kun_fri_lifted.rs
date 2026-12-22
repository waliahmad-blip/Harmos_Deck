//! kun_fri_lifted: probe for the lifted plain FRI (Stage A1).
//!   draw <k> <root_hex>            -> 34 csv coefficients
//!   fold <alpha_csv> <v1> <v2> <x> -> 34 csv coefficients
//!   leaf <elem_csv|int>            -> 192-byte hex
//!   prove <n0> <q> <evals_csv>     -> "fp <hex>" then "verify <bool>"

use std::io::Read;

use harmos_kun_rs::ext_field34 as ef;
use harmos_kun_rs::fri_ext as X;
use harmos_kun_rs::fri_lifted as L;

fn hex_decode(s: &str) -> Vec<u8> {
    (0..s.len() / 2)
        .map(|i| u8::from_str_radix(&s[i * 2..i * 2 + 2], 16).expect("hex"))
        .collect()
}

fn hex_encode(b: &[u8]) -> String {
    b.iter().map(|x| format!("{:02x}", x)).collect()
}

fn parse_elem(s: &str) -> ef::Elem {
    let mut e = ef::ZERO;
    for (i, t) in s.split(',').enumerate() {
        assert!(i < ef::DEG, "elem overflow");
        e[i] = t.parse::<u64>().expect("u64");
    }
    e
}

fn parse_v(s: &str) -> ef::Elem {
    if s.contains(',') {
        parse_elem(s)
    } else {
        X::embed(s.parse::<u64>().expect("u64"))
    }
}

fn elem_str(e: &ef::Elem) -> String {
    e.iter().map(|c| c.to_string()).collect::<Vec<String>>().join(",")
}

fn parse_u64s(s: &str) -> Vec<u64> {
    s.split(',').map(|t| t.parse::<u64>().expect("u64")).collect()
}

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).expect("read stdin");
    for line in input.lines() {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let p: Vec<&str> = line.split(' ').collect();
        match p[0] {
            "draw" => {
                let k: usize = p[1].parse().expect("k");
                let root = hex_decode(p[2]);
                println!("{}", elem_str(&L::fs_alpha(k, &root)));
            }
            "fold" => {
                let alpha = parse_elem(p[1]);
                let v1 = parse_v(p[2]);
                let v2 = parse_v(p[3]);
                let x: u64 = p[4].parse().expect("x");
                println!("{}", elem_str(&X::fold_ext(&v1, &v2, x, &alpha)));
            }
            "leaf" => {
                println!("{}", hex_encode(&X::leaf_hash(&parse_v(p[1]))));
            }
            "prove" => {
                let n0: usize = p[1].parse().expect("n0");
                let q: usize = p[2].parse().expect("q");
                let evals = parse_u64s(p[3]);
                if evals.len() != n0 {
                    eprintln!("eval count mismatch: {}", evals.len());
                    std::process::exit(4);
                }
                match L::prove_ext(&evals, q) {
                    Err(e) => {
                        eprintln!("prove failed: {}", e);
                        std::process::exit(3);
                    }
                    Ok(prf) => {
                        println!("fp {}", hex_encode(&L::fingerprint(&prf)));
                        println!("verify {}", L::verify_ext(&prf));
                    }
                }
            }
            other => {
                eprintln!("unknown op {}", other);
                std::process::exit(2);
            }
        }
    }
}
