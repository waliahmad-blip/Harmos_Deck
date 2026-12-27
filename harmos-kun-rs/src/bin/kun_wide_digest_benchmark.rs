//! kun wide digest benchmark - KUN differential CLI (Rust side of the parity gate).
use harmos_kun_rs::batched::sha512;
use std::time::Instant;

const DIGEST_BITS: usize = 1024;
const WIDE_DOMAIN_A: &[u8] = b"KUN-WIDE-DIGEST-A-V1";
const WIDE_DOMAIN_B: &[u8] = b"KUN-WIDE-DIGEST-B-V1";
const WIDE_LEAF_DOMAIN: &[u8] = b"KUN-WIDE-LEAF-V1";

fn wide_digest(msg: &[u8]) -> [u8; 128] {
    // Mirror Python: sha512(A||msg) || sha512(B||msg||a). Plain sha512,
    // NOT h() (which is wide_sha since R4 and would double-wrap).
    let mut buf1 = Vec::with_capacity(WIDE_DOMAIN_A.len() + msg.len());
    buf1.extend_from_slice(WIDE_DOMAIN_A);
    buf1.extend_from_slice(msg);
    let a = sha512(&buf1);
    let mut buf2 = Vec::with_capacity(WIDE_DOMAIN_B.len() + msg.len() + 64);
    buf2.extend_from_slice(WIDE_DOMAIN_B);
    buf2.extend_from_slice(msg);
    buf2.extend_from_slice(&a);
    let b = sha512(&buf2);
    let mut out = [0u8; 128];
    out[..64].copy_from_slice(&a);
    out[64..].copy_from_slice(&b);
    out
}

fn leaf_wide(i: u32) -> [u8; 128] {
    let mut msg = Vec::with_capacity(WIDE_LEAF_DOMAIN.len() + 4);
    msg.extend_from_slice(WIDE_LEAF_DOMAIN);
    msg.extend_from_slice(&i.to_be_bytes());
    wide_digest(&msg)
}

fn parent_wide(left: &[u8; 128], right: &[u8; 128]) -> [u8; 128] {
    let mut msg = Vec::with_capacity(256);
    msg.extend_from_slice(left);
    msg.extend_from_slice(right);
    wide_digest(&msg)
}

fn merkle_root(n: usize) -> [u8; 128] {
    assert!(n >= 1);
    assert!(n <= (1usize << 24));
    let mut cur: Vec<[u8; 128]> = (0..n).map(|i| leaf_wide(i as u32)).collect();
    while cur.len() > 1 {
        let mut nxt = Vec::with_capacity((cur.len() + 1) / 2);
        let mut i = 0usize;
        while i + 1 < cur.len() {
            nxt.push(parent_wide(&cur[i], &cur[i + 1]));
            i += 2;
        }
        if cur.len() % 2 == 1 {
            nxt.push(cur[cur.len() - 1]);
        }
        cur = nxt;
    }
    cur[0]
}

fn hex(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        s.push_str(&format!("{:02x}", b));
    }
    s
}

fn root_command(n: usize) {
    println!("{}", hex(&merkle_root(n)));
}

fn bench_command(n: usize, repetitions: usize) {
    assert!(repetitions >= 1);
    let mut samples: Vec<u128> = Vec::with_capacity(repetitions);
    let mut root = [0u8; 128];
    for _ in 0..repetitions {
        let start = Instant::now();
        root = merkle_root(n);
        let elapsed = start.elapsed().as_nanos();
        samples.push(elapsed);
    }
    let min_ns = *samples.iter().min().unwrap();
    let max_ns = *samples.iter().max().unwrap();
    let sum: u128 = samples.iter().sum();
    let avg_ns = sum / repetitions as u128;
    let leaves_per_sec = if avg_ns > 0 {
        n as u128 * 1_000_000_000u128 / avg_ns
    } else {
        0
    };
    let samples_text = samples
        .iter()
        .map(|x| x.to_string())
        .collect::<Vec<String>>()
        .join(",");
    println!(
        "{{\"avg_ns\":{},\"digest_bits\":{},\"leaves_per_sec\":{},\"max_ns\":{},\"min_ns\":{},\"n\":{},\"repetitions\":{},\"root\":\"{}\",\"samples_ns\":[{}]}}",
        avg_ns,
        DIGEST_BITS,
        leaves_per_sec,
        max_ns,
        min_ns,
        n,
        repetitions,
        hex(&root),
        samples_text
    );
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: kun_wide_digest_benchmark root N | bench N REPETITIONS");
        std::process::exit(2);
    }
    let cmd = args[1].as_str();
    let n: usize = args[2].parse().expect("leaf count");
    if cmd == "root" {
        root_command(n);
    } else if cmd == "bench" {
        let repetitions: usize = if args.len() >= 4 {
            args[3].parse().expect("repetition count")
        } else {
            1
        };
        bench_command(n, repetitions);
    } else {
        eprintln!("unknown command");
        std::process::exit(2);
    }
}
