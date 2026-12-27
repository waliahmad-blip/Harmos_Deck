//! kun hash diff - KUN differential CLI (Rust side of the parity gate).
use std::io::Read;
use harmos_kun_rs::blake3::{blake3, derive_key, mac};
use harmos_kun_rs::poseidon2_hb::{hash_pair, hash_elems};
use harmos_kun_rs::transcript::Transcript;

fn hex_decode(s: &str) -> Vec<u8> {
    (0..s.len()/2).map(|i| u8::from_str_radix(&s[i*2..i*2+2], 16).expect("hex")).collect()
}
fn hex_encode(b: &[u8]) -> String {
    b.iter().map(|x| format!("{:02x}", x)).collect()
}

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).expect("read stdin");
    let input = input.trim();
    if let Some(hex) = input.strip_prefix("blake3:") {
        println!("{}", hex_encode(&blake3(&hex_decode(hex))));
    } else if let Some(rest) = input.strip_prefix("blake3_keyed:") {
        let parts: Vec<&str> = rest.splitn(2, ':').collect();
        let key_bytes = hex_decode(parts[0]);
        let mut key = [0u8; 32];
        key.copy_from_slice(&key_bytes);
        let data = hex_decode(parts[1]);
        println!("{}", hex_encode(&mac(&key, &data)));
    } else if let Some(rest) = input.strip_prefix("blake3_derive:") {
        let parts: Vec<&str> = rest.splitn(2, ':').collect();
        let ctx = hex_decode(parts[0]);
        let data = hex_decode(parts[1]);
        println!("{}", hex_encode(&derive_key(&ctx, &data)));
    } else if let Some(rest) = input.strip_prefix("poseidon2:") {
        let parts: Vec<&str> = rest.split(',').collect();
        let a: u32 = parts[0].parse().unwrap();
        let b: u32 = parts[1].parse().unwrap();
        println!("{:08x}", hash_pair(a, b));
    } else if let Some(rest) = input.strip_prefix("poseidon2_elems:") {
        let elems: Vec<u32> = rest.split(',').map(|s| s.parse().unwrap()).collect();
        println!("{:08x}", hash_elems(&elems));
    } else if let Some(rest) = input.strip_prefix("transcript:") {
        let parts: Vec<&str> = rest.split(':').collect();
        let domain = hex_decode(parts[0]);
        let label = hex_decode(parts[1]);
        let msg = hex_decode(parts[2]);
        let n: usize = parts[3].parse().unwrap();
        let mut t = Transcript::new(&domain);
        t.absorb(&label, &msg);
        println!("{}", hex_encode(&t.challenge(n)));
    } else {
        eprintln!("unknown command");
        std::process::exit(1);
    }
}
