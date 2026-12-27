//! kun recur diff - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::recursion::{deserialize, verify_inner};
use std::io::Read;

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).expect("read stdin");
    let bytes: Vec<u8> = (0..input.len() / 2)
        .map(|i| u8::from_str_radix(&input[i * 2..i * 2 + 2], 16).expect("hex"))
        .collect();
    match deserialize(&bytes) {
        Some(c) => println!("verify={} len={}", verify_inner(&c) as u8, bytes.len()),
        None => println!("verify=0 len={}", bytes.len()),
    }
}
