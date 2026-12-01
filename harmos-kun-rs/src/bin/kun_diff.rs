//! kun-diff — print the operator as JSON, for differential testing.
//!
//! Usage:
//!     kun-diff 7 '{"j":1,"s":1,"t2":1,"t3":1,"t4":1,"kick":1,"m_sites":8,"t8":1}'
//!
//! The output is the same JSON the pyo3 bridge returns. A shell script can
//! compare the two without Python in the loop.

use harmos_kun_rs::operator::{assemble_operator, OperatorParams};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: kun-diff <n> <params_json>");
        std::process::exit(1);
    }

    let n: usize = args[1].parse().expect("n must be a number");
    let params_json = &args[2];

    #[derive(serde::Deserialize)]
    struct Params {
        laplacian_coeff: u32,
        w0: u32,
        w1: u32,
        #[serde(default)]
        free_entries: Vec<(usize, usize, u32)>,
        kick: u32,
        m_sites: usize,
        g1: u32, g2: u32, g3: u32,
        s1: u32, s2: u32, s3: u32,
        a1: u32, a2: u32,
    }

    let p: Params = serde_json::from_str(params_json).expect("params must be valid JSON");
    let params = OperatorParams {
        laplacian_coeff: p.laplacian_coeff,
        w0: p.w0,
        w1: p.w1,
        free_entries: p.free_entries,
        kick: p.kick,
        m_sites: p.m_sites,
        g1: p.g1, g2: p.g2, g3: p.g3,
        s1: p.s1, s2: p.s2, s3: p.s3,
        a1: p.a1, a2: p.a2,
    };

    let k = assemble_operator(n, &params);
    let out = serde_json::json!({
        "dim": k.dim,
        "nnz": k.nnz(),
        "entries": k.sorted_entries(),
    });
    println!("{}", out);
}
