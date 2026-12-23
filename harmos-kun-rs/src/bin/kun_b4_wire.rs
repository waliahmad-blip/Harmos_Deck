//! kun_b4_wire: print the wire v5 bytes of a lifted batched v4 proof.
//! Usage: wire <n0> <final_size> <q> <f> <tr>;<tr>;...
//! Trace values are comma separated. Prints "wire <hex>" then "verify <bool> <why>".
use std::io::{self, Read};

use harmos_kun_rs::batched_v4_lifted as B;

fn hex_encode(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes.iter() {
        s.push_str(&format!("{:02x}", b));
    }
    s
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).expect("stdin");
    for line in input.lines() {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let p: Vec<&str> = line.split_whitespace().collect();
        if p[0] != "wire" || p.len() < 6 {
            eprintln!("usage: wire <n0> <final_size> <q> <f> <tr>;<tr>;...");
            std::process::exit(2);
        }
        let n0: usize = p[1].parse().expect("n0");
        let final_size: usize = p[2].parse().expect("final_size");
        let q: usize = p[3].parse().expect("q");
        let f: usize = p[4].parse().expect("f");
        let mut traces: Vec<Vec<u64>> = Vec::new();
        for tr in p[5].split(';') {
            traces.push(tr.split(',').map(|v| v.parse::<u64>().expect("u64")).collect());
        }
        match B::prove(&traces, n0, final_size, q, f) {
            Err(e) => {
                eprintln!("prove failed: {}", e);
                std::process::exit(1);
            }
            Ok(prf) => {
                println!("wire {}", hex_encode(&B::serialize_v5(&prf)));
                let (ok, why) = B::verify(&prf);
                println!("verify {} {}", ok, why);
            }
        }
    }
}
