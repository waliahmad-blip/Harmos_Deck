//! kun wide digest2304 benchmark - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::wide_digest2304 as W;

fn hex(b: &[u8]) -> String {
    let mut s = String::with_capacity(b.len() * 2);
    for x in b { s.push_str(&format!("{:02x}", x)); }
    s
}
fn unhex(s: &str) -> Vec<u8> {
    let b = s.as_bytes();
    let mut out = Vec::with_capacity(b.len() / 2);
    let mut i = 0;
    while i + 1 < b.len() + 1 && i + 1 < b.len() + 1 {
        if i + 1 >= b.len() { break; }
        let hi = (b[i] as char).to_digit(16).unwrap_or(0) as u8;
        let lo = (b[i + 1] as char).to_digit(16).unwrap_or(0) as u8;
        out.push((hi << 4) | lo);
        i += 2;
    }
    out
}
fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() >= 2 && args[1] == "kat" {
        println!("kat_empty {}", hex(&W::hash2304(b"", b"kat")));
        println!("kat_abc {}", hex(&W::hash2304(b"abc", b"kat")));
        return;
    }
    if args.len() >= 4 && args[1] == "hash" {
        let dom = unhex(&args[2]);
        let data = unhex(&args[3]);
        println!("hash {}", hex(&W::hash2304(&data, &dom)));
        return;
    }
    eprintln!("usage: kun_wide_digest2304_benchmark kat | hash <domain_hex> <data_hex>");
    std::process::exit(2);
}
