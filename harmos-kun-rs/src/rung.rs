//! Rung descriptor shared by the emitter and the gate.
//!
//! A rung is one KUN profile: a quantum floor Q and everything derived from it.
//! The descriptor is the single source of truth for the manifest, the emitter
//! and the conformance checks. Nothing about a rung is typed twice: the fields
//! come from profile_scale::profile_for, and the emitter stops if the oracle
//! and the mirror disagree.
use crate::profile_scale::{next_pow2, profile_for, Profile};
use serde::Serialize;

/// The status a rung carries until every conformance check passes.
pub const STATUS_IN_DEVELOPMENT: &str = "IN DEVELOPMENT";

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Rung {
    pub q_target: u64,
    pub q: u64,
    pub n0: usize,
    pub degree: usize,
    pub lanes: usize,
    pub capacity: usize,
    pub squeezes: usize,
    pub out_bits: usize,
    pub strides: Vec<usize>,
    pub required_query_cap: u64,
    pub quantum: f64,
    pub status: String,
}

/// The doubling strides below `lanes`: 1, 2, 4, ... while strictly below lanes.
pub fn strides_for(lanes: usize) -> Vec<usize> {
    let mut out = Vec::new();
    let mut s = 1usize;
    while s < lanes {
        out.push(s);
        s *= 2;
    }
    out
}

/// Build a rung from the quantum floor Q. Fails closed on any profile error.
pub fn rung_for(q_target: u64, query_cap: u64) -> Result<Rung, String> {
    let p: Profile = profile_for(q_target, 0, 0.0, query_cap)?;
    let required_query_cap = next_pow2(p.q);
    if required_query_cap > query_cap {
        return Err(format!(
            "required_query_cap {} exceeds the enforced cap {}",
            required_query_cap, query_cap
        ));
    }
    Ok(Rung {
        q_target: p.q_target,
        q: p.q,
        n0: p.n0,
        degree: p.degree,
        lanes: p.lanes,
        capacity: p.capacity,
        squeezes: p.squeezes,
        out_bits: p.out_bits,
        strides: strides_for(p.lanes),
        required_query_cap,
        quantum: p.quantum,
        status: STATUS_IN_DEVELOPMENT.to_string(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn strides_are_the_doublings_below_lanes() {
        assert_eq!(strides_for(104), vec![1, 2, 4, 8, 16, 32, 64]);
        assert_eq!(strides_for(948).len(), 10);
        assert!(strides_for(948).iter().all(|s| *s < 948));
    }

    #[test]
    fn q20000_needs_cap_8192() {
        let r = rung_for(20000, 8192).expect("Q=20000 must build under cap 8192");
        assert_eq!(r.q, 5001);
        assert_eq!(r.required_query_cap, 8192);
        assert_eq!(r.lanes, 948);
        assert_eq!(r.capacity, 60160);
        assert_eq!(r.squeezes, 118);
        assert_eq!(r.degree, 1267);
    }

    #[test]
    fn q20000_is_refused_under_the_old_cap() {
        assert!(rung_for(20000, 4096).is_err());
    }

    #[test]
    fn q2000_matches_the_built_rung() {
        let r = rung_for(2000, 4096).expect("Q=2000");
        assert_eq!(r.q, 501);
        assert_eq!(r.lanes, 104);
        assert_eq!(r.capacity, 6144);
        assert_eq!(r.squeezes, 12);
        assert_eq!(r.degree, 128);
    }
}
