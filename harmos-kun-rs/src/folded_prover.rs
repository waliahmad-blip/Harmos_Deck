//! Fold N instances, verify once — mirror of harmos.lib.kun.folded_prover.

use crate::folding::{fold, satisfies, FoldedInstance, Instance};
use crate::transcript::Transcript;

pub fn fold_n(instances: &[Instance], transcript: &mut Transcript) -> FoldedInstance {
    assert!(instances.len() >= 2, "need >= 2 instances");
    let mut acc = FoldedInstance::from(&instances[0]);
    for inst in &instances[1..] {
        let r = transcript.challenge_field();
        acc = fold(&acc, inst, r);
    }
    acc
}

pub fn verify_folded(folded: &FoldedInstance) -> bool {
    satisfies(folded)
}

pub fn verify_flat(instances: &[Instance]) -> bool {
    instances.iter().all(|i| {
        let f = FoldedInstance::from(i);
        satisfies(&f)
    })
}
