//! kun_wide_digest2048_benchmark: KAT + parity probe + throughput for HARMOS-W2048.
//! usage: kat | hash <domain_hex> <data_hex> | bench
use harmos_kun_rs::wide_digest2048 as W;

fn hex(b: &[u8]) -> String {
    let mut s = String::with_capacity(b.len() * 2);
    for x in b.iter() {
        s.push_str(&format!("{:02x}", x));
    }
    s
}

fn unhex(s: &str) -> Vec<u8> {
    let b = s.as_bytes();
    let mut v = Vec::with_capacity(b.len() / 2);
    let mut i = 0;
    while i + 2 <= b.len() {
        let hi = (b[i] as char).to_digit(16).expect("hex");
        let lo = (b[i + 1] as char).to_digit(16).expect("hex");
        v.push(((hi << 4) | lo) as u8);
        i += 2;
    }
    v
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: kat | hash <domain_hex> <data_hex> | bench");
        std::process::exit(2);
    }
    match args[1].as_str() {
        "kat" => {
            println!("kat_empty {}", hex(&W::hash2048(b"", b"kat")));
            println!("kat_abc {}", hex(&W::hash2048(b"abc", b"kat")));
        }
        "hash" => {
            let domain = if args.len() > 2 { unhex(&args[2]) } else { Vec::new() };
            let data = if args.len() > 3 { unhex(&args[3]) } else { Vec::new() };
            println!("hash {}", hex(&W::hash2048(&data, &domain)));
        }
        "bench" => {
            let data = vec![b'x'; 136];
            let n: usize = 2000;
            let t0 = std::time::Instant::now();
            for _ in 0..n {
                let _ = W::hash2048(&data, b"bench");
            }
            let el = t0.elapsed().as_secs_f64();
            println!("RUST_W2048_SPEED hashes_per_s={:.1} us_per_hash={:.3} n={}",
                     (n as f64) / el, el * 1.0e6 / (n as f64), n);
        }
        other => {
            eprintln!("unknown command: {}", other);
            std::process::exit(2);
        }
    }
}
