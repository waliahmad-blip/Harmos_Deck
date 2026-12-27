//! kun b3r1cs diff - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::batched_r1cs::{build_cs, counts, satisfy, synth_witness};
use std::io::Read;

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).expect("read stdin");
    let nums: Vec<usize> = input
        .split_whitespace()
        .map(|x| x.parse().expect("uint"))
        .collect();
    let (t, f, r) = (nums[0], nums[1], nums[2]);
    let (l, cs) = build_cs(t, f, r);
    let (quad, lin, total) = counts(&cs);
    let (_lay, w) = synth_witness(t, f, r);
    let sat = satisfy(&l, &cs, &w);
    let fp = harmos_kun_rs::batched_r1cs::structural_fingerprint(t, f, r);
    let hexs: String = fp.iter().map(|b| format!("{:02x}", b)).collect();
    println!("quad={} lin={} total={} sat={} hash={}", quad, lin, total, sat as u8, hexs);
}
