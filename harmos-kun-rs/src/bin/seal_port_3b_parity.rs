//! Differential parity for seal_port_3b — GOLDEN-RULED (turn 17b).
//! Python truth: _enc(x) = x.to_bytes(4, "little"); _h = sha512(tag||concat).
//! 2026-12-09: vector table REGENERATED from first-hand computed Python
//! truth (sha512 of tag||payload, little-endian u32s) — no transcribed
//! constants. Vectors + hex at module level; main replays and exits
//! nonzero on any divergence.

pub fn leaf0(payload: &[u32]) -> [u8; 64] {
    let mut buf = b"kun/batch/leaf0/v1\x00".to_vec();
    for v in payload {
        buf.extend_from_slice(&v.to_le_bytes());
    }
    harmos_kun_rs::sha512::sha512(&buf)
}

pub fn leafk(v: u32) -> [u8; 64] {
    let mut buf = b"kun/batch/leafk/v1\x00".to_vec();
    buf.extend_from_slice(&v.to_le_bytes());
    harmos_kun_rs::sha512::sha512(&buf)
}

const VECTORS: &[(&str, &[u32], &str)] = &[
    ("leaf0", &[1, 2, 3, 4], "e3f3e26c3850e354862f6ebe4bbd1d67237333e18daa6641ac4c8e9e59e41268bbaf93ddbc16aa2379a5aec9f8dceee021a19c94e45d845dcabf0c4b85914c9b"),
    ("leaf0", &[0, 0, 0, 0], "9b73a383fc26c0e200f1dc8f69ebca058ace3044a4d970608cfe0e4a140195efb3efa8d58064ef93f07200caaedee0de6f1958b134a8658e9090fdc14958af5c"),
    ("leafk", &[0], "776803578ff2e9d10b3d244adadbeabb3b47b5cab821964cceddfd84ad38514e8437ffa4bf92a14a9e6ec515da96029d3e35daa5fb3662b1ec0b5b603b06b708"),
    ("leafk", &[1], "24e88f1744b4166effe3c3d107a30f951bbd24cd08e9a81e0b0195cf5911b011cb3b4d5d629515f9a2cb1ffd79f6c4604fb198a9693b6b431fdd2a7a8688c285"),
    ("leafk", &[12345], "b8f7b2e7ad1ff5f6b25ecaf5071f487177820c7dc5b6a4f73671387f4f4761a6033c132ceb35243881aabcc6e94ed08999b8d29654377792fdca48b4b9aedda1"),
];

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{:02x}", x)).collect()
}

fn main() {
    let mut all_match = true;
    for (kind, input, expected) in VECTORS {
        let got = if *kind == "leaf0" {
            hex(&leaf0(input))
        } else {
            hex(&leafk(input[0]))
        };
        let m = got == *expected;
        all_match &= m;
        println!("parity {}({:?}): {}", kind, input, if m { "MATCH" } else { "DIVERGE" });
    }
    if all_match {
        std::process::exit(0);
    }
    std::process::exit(1);
}

#[cfg(test)]
mod parity_tests {
    use super::*;

    #[test]
    fn leaf_vectors_match_python() {
        for (kind, input, expected) in VECTORS {
            let got = if *kind == "leaf0" {
                hex(&leaf0(input))
            } else {
                hex(&leafk(input[0]))
            };
            assert_eq!(got, *expected, "{}({:?}) diverged from Python", kind, input);
        }
    }
}
