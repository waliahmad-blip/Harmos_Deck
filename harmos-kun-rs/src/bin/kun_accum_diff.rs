//! kun accum diff - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::accumulate::parse;
use std::io::Read;

fn to_hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{:02x}", x)).collect()
}

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).expect("read stdin");
    let blob: Vec<u8> = (0..input.len() / 2)
        .map(|i| u8::from_str_radix(&input[i * 2..i * 2 + 2], 16).expect("hex"))
        .collect();
    match parse(&blob) {
        Some(acc) => {
            let consistent =
                acc.count == acc.links.len() && acc.tip == acc.links[acc.links.len() - 1];
            println!(
                "parse=1 consistent={} reserialize={}",
                consistent as u8,
                to_hex(&acc.serialize())
            );
        }
        None => println!("parse=0"),
    }
}
