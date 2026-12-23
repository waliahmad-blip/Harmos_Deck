//! kun_fri_lifted_deep: probe for the lifted DEEP path (Stage A2).
//!   commit <evals_csv>                        -> 192-byte hex statement commitment
//!   prove_deep <n0> <s> <q> <evals_csv> [<stmt_hex>] -> "fp <hex>" then "verify <bool>"

use std::io::Read;

use harmos_kun_rs::fri_lifted_deep as D;

fn hex_decode(s: &str) -> Vec<u8> {
    (0..s.len() / 2)
        .map(|i| u8::from_str_radix(&s[i * 2..i * 2 + 2], 16).expect("hex"))
        .collect()
}

fn hex_encode(b: &[u8]) -> String {
    b.iter().map(|x| format!("{:02x}", x)).collect()
}

fn parse_u64s(s: &str) -> Vec<u64> {
    s.split(',').map(|t| t.parse::<u64>().expect("u64")).collect()
}

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).expect("read stdin");
    for line in input.lines() {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let p: Vec<&str> = line.split(' ').collect();
        match p[0] {
            "commit" => {
                println!("{}", hex_encode(&D::deep_statement_commitment_ext(&parse_u64s(p[1]))));
            }
            "prove_deep" => {
                let n0: usize = p[1].parse().expect("n0");
                let s: usize = p[2].parse().expect("s");
                let q: usize = p[3].parse().expect("q");
                let evals = parse_u64s(p[4]);
                if evals.len() != n0 {
                    eprintln!("eval count mismatch: {}", evals.len());
                    std::process::exit(4);
                }
                let sr_opt: Option<[u8; harmos_kun_rs::kun_digest::DIGEST_BYTES]> = if p.len() > 5 {
                    let raw = hex_decode(p[5]);
                    if raw.len() != harmos_kun_rs::kun_digest::DIGEST_BYTES {
                        eprintln!("statement root must be 256 bytes");
                        std::process::exit(5);
                    }
                    let mut arr = [0u8; harmos_kun_rs::kun_digest::DIGEST_BYTES];
                    arr.copy_from_slice(&raw);
                    Some(arr)
                } else {
                    None
                };
                let sr_ref = sr_opt.as_ref();
                match D::prove_deep_ext(&evals, q, s, sr_ref) {
                    Err(e) => {
                        eprintln!("prove_deep failed: {}", e);
                        std::process::exit(3);
                    }
                    Ok(prf) => {
                        println!("fp {}", hex_encode(&D::fingerprint(&prf)));
                        println!("verify {}", D::verify_deep_ext(&prf, None, sr_ref));
                    }
                }
            }
            other => {
                eprintln!("unknown op {}", other);
                std::process::exit(2);
            }
        }
    }
}
