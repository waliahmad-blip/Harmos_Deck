//! kun_fri_ext: prefix-protocol probe for the lifted primitive (Stage 1b).
//! One request per stdin line, one response line each, in order:
//!   alpha <round> <root_hex>            -> 34 comma-separated coefficients
//!   fold <v1> <v2> <x> <alpha>          -> 34 comma-separated coefficients
//!   leaf <elem|int>                     -> 192-byte hex
//!   payload <elem|int>                  -> hex of the canonical leaf payload
//!   root <elem;elem;...>                -> 192-byte hex
//! <elem> is comma-separated; a bare integer is embedded into coefficient 0.

use std::io::Read;

use harmos_kun_rs::ext_field34 as ef;
use harmos_kun_rs::fri_ext as X;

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

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).expect("read stdin");
    for line in input.lines() {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let parts: Vec<&str> = line.splitn(2, ' ').collect();
        match parts[0] {
            "alpha" => {
                let mut it = parts[1].splitn(2, ' ');
                let round: u32 = it.next().expect("round").parse().expect("u32");
                let root = hex_decode(it.next().expect("root"));
                println!("{}", elem_str(&X::fs_alpha_ext34(round, &root)));
            }
            "fold" => {
                let f: Vec<&str> = parts[1].split_whitespace().collect();
                let v1 = parse_v(f[0]);
                let v2 = parse_v(f[1]);
                let x: u64 = f[2].parse().expect("u64");
                let alpha = parse_elem(f[3]);
                println!("{}", elem_str(&X::fold_ext(&v1, &v2, x, &alpha)));
            }
            "leaf" => {
                println!("{}", hex_encode(&X::leaf_hash(&parse_v(parts[1]))));
            }
            "payload" => {
                println!("{}", hex_encode(&X::leaf_payload(&parse_v(parts[1]))));
            }
            "root" => {
                let elems: Vec<ef::Elem> = parts[1].split(';').map(parse_v).collect();
                let leaves: Vec<[u8; harmos_kun_rs::kun_digest::DIGEST_BYTES]> = elems.iter().map(|e| X::leaf_hash(e)).collect();
                println!("{}", hex_encode(&X::merkle_root(&leaves)));
            }
            other => {
                eprintln!("unknown op {}", other);
                std::process::exit(2);
            }
        }
    }
}
