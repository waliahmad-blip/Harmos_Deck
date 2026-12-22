//! kun_batched_v4_diff -- v4 differential: stdin header+traces -> serialized hex.
//! Same contract as kun_batched_diff (v3): header "t n0 final_size q [fold]",
//! then t comma-separated trace lines. Stdout is the hex of serialize_v4.

use harmos_kun_rs::batched_v4::{batched_prove_v4, serialize_v4};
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
    let (t, n0, fs, q) = (header[0], header[1], header[2], header[3]);
    let fold = if header.len() > 4 { header[4] } else { 2 };
    let mut traces: Vec<Vec<u64>> = Vec::new();
    for _ in 0..t {
        let line = lines.next().expect("trace line");
        traces.push(line.split(',').map(|x| x.trim().parse().expect("elem")).collect());
    }
    let pr = batched_prove_v4(&traces, n0, fs, q, fold);
    let blob = serialize_v4(&pr);
    println!("{}", blob.iter().map(|b| format!("{:02x}", b)).collect::<String>());
}
