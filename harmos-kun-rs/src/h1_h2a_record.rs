//! H1 explicit QROM loss budget and H2a per-site order record for KUN-2000.
//!
//! Branch B stands: no delta is used in the argument. Every value here is
//! derived from profile_kun2000::ledger_terms() or computed by executing the
//! shipped verifiers; no security figure is typed by hand and no `true` is
//! trusted without a computation. claimable stays false while A1/H3, A2, A3/G12
//! and the full multi-round Fiat-Shamir reduction remain open.
use crate::{challenge_sites128 as CS, ext_field128 as E, fri2000, fri2000_compact, profile_kun2000 as P, wide_digest6144 as W};

const LEGACY_TAGS: &[&[u8]] = &[b"kun/fri/deep/v4", b"HARMOS-FRI-LEAF\x00", b"HARMOS-FRI-NODE\x00"];

#[derive(Debug, Clone, PartialEq, serde::Serialize)]
pub struct H1Budget {
    pub qrom_loss: f64,
    pub grinding_bits: u64,
    pub fs: f64,
    pub quantum: f64,
    pub floor_quantum_bits: u64,
    pub l_max_for_floor: f64,
    pub l_max_for_printed_quantum: f64,
    pub meets_floor: bool,
    pub claimable: bool,
}

pub fn ledger_budget(qrom_loss: f64, grinding_bits: u64) -> Result<H1Budget, String> {
    if qrom_loss < 0.0 || !qrom_loss.is_finite() {
        return Err("invalid_qrom_loss".to_string());
    }
    if grinding_bits != 0 {
        return Err("grinding_exceeds_implementation".to_string());
    }
    let t = P::ledger_terms();
    let fs = t.fs;
    let quantum = (4.0 * P::Q_PROOF as f64)
        .min((fs - qrom_loss) / 2.0)
        .min(W::CAPACITY_BITS as f64 / 3.0)
        .min((W::OUT_BYTES * 8) as f64 / 3.0);
    Ok(H1Budget {
        qrom_loss, grinding_bits, fs, quantum,
        floor_quantum_bits: P::FLOOR_QUANTUM_BITS,
        l_max_for_floor: P::l_max_for_floor(),
        l_max_for_printed_quantum: P::l_max_for_printed_quantum(),
        meets_floor: quantum >= P::FLOOR_QUANTUM_BITS as f64,
        claimable: false,
    })
}

pub fn draw_sites() -> Vec<(&'static str, &'static str, Vec<&'static str>)> {
    vec![
        ("rho_base", std::str::from_utf8(CS::TAG_RHO).unwrap_or("invalid_tag"), vec!["root0"]),
        ("rho_q", std::str::from_utf8(CS::TAG_RHO).unwrap_or("invalid_tag"), vec!["root0", "idx0"]),
        ("alpha", std::str::from_utf8(CS::TAG_ALPHA).unwrap_or("invalid_tag"), vec!["chain_root", "k"]),
        ("fri_alpha", std::str::from_utf8(P::DEEP_DOMAIN).unwrap_or("invalid_tag"), vec!["roots[-1]", "k"]),
        ("query_indices", std::str::from_utf8(P::DEEP_DOMAIN).unwrap_or("invalid_tag"), vec!["roots", "n0", "q"]),
    ]
}

pub fn domain_tags_disjoint_from_legacy() -> bool {
    let mine = [P::DEEP_DOMAIN, P::LEAF_PREFIX, P::NODE_PREFIX,
                CS::TAG_RHO, CS::TAG_ALPHA];
    mine.iter().all(|m| LEGACY_TAGS.iter().all(|l| m != l))
}

fn sample_vals() -> Vec<E::Elem> {
    (0..P::N0).map(|i| {
        let mut e = [0u64; E::DEG];
        e[0] = (i + 1) as u64;
        for j in 1..E::DEG { e[j] = (i % 7) as u64; }
        e
    }).collect()
}

/// Compute order enforcement by executing swapped-index rejection on both verifiers.
pub fn order_enforced() -> bool {
    let mut pr = fri2000::prove(sample_vals());
    if !fri2000::verify(&pr) { return false; }
    pr.queries.swap(0, 1);
    let raw_rejects = !fri2000::verify(&pr);
    let mut cp = fri2000_compact::compact(&fri2000::prove(sample_vals()));
    if !fri2000_compact::verify_compact(&cp) { return false; }
    cp.queries.swap(0, 1);
    let compact_rejects = !fri2000_compact::verify_compact(&cp);
    raw_rejects && compact_rejects
}

pub fn record() -> serde_json::Value {
    let budget = ledger_budget(0.0, 0).unwrap_or_else(|_| panic!("ledger_budget(0,0) failed"));
    serde_json::json!({
        "profile_id": P::PROFILE_ID,
        "branch": "B",
        "h1_budget": budget,
        "draw_sites": draw_sites(),
        "domain_tags_disjoint_from_legacy": domain_tags_disjoint_from_legacy(),
        "order_enforced": order_enforced(),
        "claimable": false,
        "scope": "H1/H2a computed record; no delta, no established security claim",
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn h1_budget_is_generator_derived() {
        let b = ledger_budget(0.0, 0).unwrap();
        assert_eq!(b.quantum, P::ledger_terms().quantum);
        assert!(b.meets_floor);
        assert!(!b.claimable);
        assert_eq!(b.l_max_for_floor, P::l_max_for_floor());
        assert_eq!(b.l_max_for_printed_quantum, P::l_max_for_printed_quantum());
    }

    #[test]
    fn qrom_loss_above_budget_breaks_floor() {
        let b = ledger_budget(0.0, 0).unwrap();
        assert!(ledger_budget(b.l_max_for_floor, 0).unwrap().meets_floor);
        assert!(!ledger_budget(b.l_max_for_floor + 1.0, 0).unwrap().meets_floor);
    }

    #[test]
    fn invalid_budget_inputs_fail_closed() {
        assert!(ledger_budget(-1.0, 0).is_err());
        assert!(ledger_budget(f64::NAN, 0).is_err());
        assert!(ledger_budget(f64::INFINITY, 0).is_err());
        assert!(ledger_budget(0.0, 1).is_err());
    }

    #[test]
    fn draw_sites_and_domain_tags() {
        assert_eq!(draw_sites().len(), 5);
        assert!(domain_tags_disjoint_from_legacy());
    }

    #[test]
    fn order_enforcement_is_computed_not_typed() {
        assert!(order_enforced());
    }

    #[test]
    fn record_is_deterministic_and_claimable_false() {
        assert_eq!(record(), record());
        assert_eq!(record()["claimable"], false);
        assert_eq!(record()["branch"], "B");
        assert_eq!(record()["order_enforced"], true);
    }
}
