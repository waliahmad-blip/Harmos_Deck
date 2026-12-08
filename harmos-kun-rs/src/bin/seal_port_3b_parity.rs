//! Differential parity for seal_port_3b — REGENERATED from the verbatim
//! Python construction (turn 17): _h = sha512(tag || concat(enc(v))),
//! _enc = v.to_bytes(8, "big").
//! Vectors are Python-computed truth; any divergence fails the gate.

pub fn leaf0(payload: &[u64]) -> [u8; 64] {
    let mut buf = b"kun/batch/leaf0/v1\x00".to_vec();
    for v in payload {
        buf.extend_from_slice(&v.to_be_bytes());
    }
    let mut out = [0u8; 64];
    out.copy_from_slice(harmos_kun_rs::sha512::sha512(&buf).as_slice());
    out
}

pub fn leafk(v: u64) -> [u8; 64] {
    let mut buf = b"kun/batch/leafk/v1\x00".to_vec();
    buf.extend_from_slice(&v.to_be_bytes());
    let mut out = [0u8; 64];
    out.copy_from_slice(harmos_kun_rs::sha512::sha512(&buf).as_slice());
    out
}

#[cfg(test)]
mod parity_tests {
    use super::*;

    const VECTORS: &[(&str, &[u64], &str)] = &[
        ("leaf0", &[1,2,3,4], "e3f3e26c3850e354862f6ebe4bbd1d67237333e18daa6641ac4c8e9e59e41268bbaf93ddbc16aa2379a5aec9f8dceee021a19c94e45d845dcabf0c4b85914c9b"),
        ("leaf0", &[0,0,0,0], "9b73a383fc26c0e200f1dc8f69ebca058ace3044a4d970608cfe0e4a140195efb3efa8d58064ef93f07200caaedee0de6f1958b134a8658e9090fdc14958af5c"),
        ("leafk", &[0], "776803578ff2e9d10b3d244adadbeabb3b47b5cab821964cceddfd84ad38514e8437ffa4bf92a14a9e6ec515da96029d3e35daa5fb3662b1ec0b5b603b06b708"),
        ("leafk", &[1], "24e88f1744b4166effe3c3d107a30f951bbd24cd08e9a81e0b0195cf5911b011cb3b4d5d629515f9a2cb1ffd79f6c4604fb198a9693b6b431fdd2a7a8688c285"),
        ("leafk", &[12345], "b8f7b2e7ad1ff5f6b25ecaf5071f487177820c7dc5b6a4f73671387f4f4761a6033c132ceb35243881aabcc6e94ed08999b8d29654377792fdca48b4b9aedda1"),
    ];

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

    fn hex(b: &[u8]) -> String {
        b.iter().map(|x| format!("{:02x}", x)).collect()
    }
}
