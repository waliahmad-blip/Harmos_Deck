//! kun fold diff - KUN differential CLI (Rust side of the parity gate).
use std::io::Read;
use harmos_kun_rs::folding::{fold, satisfies, FoldedInstance, Instance};
use serde_json::json;

fn parse_inst(v: &serde_json::Value) -> Instance {
    Instance {
        az: v["az"].as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as u32).collect(),
        bz: v["bz"].as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as u32).collect(),
        cz: v["cz"].as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as u32).collect(),
        x: v["x"].as_array().unwrap().iter().map(|x| x.as_u64().unwrap() as u32).collect(),
    }
}

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).expect("read stdin");
    let v: serde_json::Value = serde_json::from_str(&input).expect("json");
    let i1 = parse_inst(&v["i1"]);
    let i2 = parse_inst(&v["i2"]);
    let r = v["r"].as_u64().unwrap() as u32;
    let acc = FoldedInstance::from(&i1);
    let folded = fold(&acc, &i2, r);
    let out = json!({
        "az": folded.az, "bz": folded.bz, "cz": folded.cz,
        "x": folded.x, "t": folded.t,
        "satisfies": satisfies(&folded),
    });
    println!("{}", out);
}
