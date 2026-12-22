//! kun_b4_lifted: probe for the lifted batched v4 (Stage 2-B1 components + 2-B2 proof).
//! One request per stdin line; response lines in order.
//!   draw rho|alpha|rho_q <root_hex> [<k>]   -> 34 comma-separated coefficients
//!   combine <rho_csv> <payload_csv>         -> 34 comma-separated coefficients
//!   fold <f> <alpha_csv> <v;v;...>          -> ';'-joined csv elements
//!   leaf0 <payload_csv>                     -> 192-byte hex
//!   leafk <elem_csv>                        -> 192-byte hex
//!   prove <n0> <final_size> <q> <f> <tr>;...-> "fp <hex>" then "verify <bool> <why>"
//! A bare integer field is embedded into coefficient 0.

use std::io::Read;

use harmos_kun_rs::batched_v4_lifted as B;
use harmos_kun_rs::ext_field34 as ef;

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
        B::embed(s.parse::<u64>().expect("u64"))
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
                let root = hex_decode(p[2]);
                let e = match p[1] {
                    "rho" => B::draw_rho(&root, None),
                    "alpha" => B::draw_alpha(&root, p[3].parse::<u32>().expect("u32")),
                    "rho_q" => B::draw_rho(&root, Some(p[3].parse::<u32>().expect("u32"))),
                    other => {
                        eprintln!("bad draw kind {}", other);
                        std::process::exit(2);
                    }
                };
                println!("{}", elem_str(&e));
            }
            "combine" => {
                let rho = parse_elem(p[1]);
                println!("{}", elem_str(&B::combine(&rho, &parse_u64s(p[2]))));
            }
            "fold" => {
                let f: usize = p[1].parse().expect("f");
                let alpha = parse_elem(p[2]);
                let vals: Vec<ef::Elem> = p[3].split(';').map(parse_v).collect();
                let out = B::fold(&vals, &alpha, f);
                let s: Vec<String> = out.iter().map(elem_str).collect();
                println!("{}", s.join(";"));
            }
            "leaf0" => {
                println!("{}", hex_encode(&B::leaf0(&parse_u64s(p[1]))));
            }
            "leafk" => {
                println!("{}", hex_encode(&B::leafk(&parse_v(p[1]))));
            }
            "prove" => {
                let n0: usize = p[1].parse().expect("n0");
                let final_size: usize = p[2].parse().expect("final_size");
                let q: usize = p[3].parse().expect("q");
                let f: usize = p[4].parse().expect("f");
                let traces: Vec<Vec<u64>> = p[5].split(';').map(parse_u64s).collect();
                match B::prove(&traces, n0, final_size, q, f) {
                    Err(e) => {
                        eprintln!("prove failed: {}", e);
                        std::process::exit(3);
                    }
                    Ok(prf) => {
                        println!("fp {}", hex_encode(&B::fingerprint(&prf)));
                        let (ok, why) = B::verify(&prf);
                        println!("verify {} {}", ok, why);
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
