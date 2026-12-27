//! kun batched diff - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::batched::{prove, serialize};
use std::io::Read;

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).expect("read stdin");
    let mut lines = input.lines().filter(|l| !l.trim().is_empty());
    let header: Vec<usize> = lines
        .next()
        .expect("header line")
        .split_whitespace()
        .map(|x| x.parse().expect("uint"))
        .collect();
    let (t, n0, final_size, q) = (header[0], header[1], header[2], header[3]);
    let fold = if header.len() > 4 { header[4] } else { 2 };
    let mut traces = Vec::new();
    for _ in 0..t {
        let line = lines.next().expect("trace line");
        traces.push(line.split(',').map(|x| x.trim().parse().expect("elem")).collect());
    }
    let pr = prove(&traces, n0, final_size, q, fold);
    let hexs: String = serialize(&pr).iter().map(|b| format!("{:02x}", b)).collect();
    println!("{}", hexs);
}
