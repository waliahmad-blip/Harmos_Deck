//! Nova-style folded R1CS — mirror of harmos.lib.kun.folding.
//! Fold two instances: Az = Az1 + r*Az2, Bz = Bz1 + r*Bz2,
//! T = Az1∘Bz2 + Az2∘Bz1, Cz = Cz1 + r*Cz2 + r²*T.
//! The folded instance satisfies Az∘Bz == Cz iff both originals did.

use crate::field::P;

#[derive(Clone)]
pub struct Instance {
    pub az: Vec<u32>,
    pub bz: Vec<u32>,
    pub cz: Vec<u32>,
    pub x: Vec<u32>,
}

#[derive(Clone)]
pub struct FoldedInstance {
    pub az: Vec<u32>,
    pub bz: Vec<u32>,
    pub cz: Vec<u32>,
    pub x: Vec<u32>,
    pub t: Vec<u32>,
}

impl From<&Instance> for FoldedInstance {
    fn from(i: &Instance) -> Self {
        FoldedInstance {
            az: i.az.clone(), bz: i.bz.clone(), cz: i.cz.clone(),
            x: i.x.clone(), t: vec![0u32; i.az.len()],
        }
    }
}

pub fn fold(acc: &FoldedInstance, i2: &Instance, r: u32) -> FoldedInstance {
    // Design §2: same structure required.
    assert_eq!(acc.az.len(), i2.az.len(), "instances must share structure (az)");
    assert_eq!(acc.bz.len(), i2.bz.len(), "instances must share structure (bz)");
    assert_eq!(acc.cz.len(), i2.cz.len(), "instances must share structure (cz)");
    let n = acc.az.len();
    let mut az = vec![0u32; n];
    let mut bz = vec![0u32; n];
    let mut t = vec![0u32; n];
    let mut cz = vec![0u32; n];
    let r2 = (r as u64 * r as u64) % P;
    for k in 0..n {
        az[k] = ((acc.az[k] as u64 + r as u64 * i2.az[k] as u64) % P) as u32;
        bz[k] = ((acc.bz[k] as u64 + r as u64 * i2.bz[k] as u64) % P) as u32;
        t[k] = ((acc.az[k] as u64 * i2.bz[k] as u64 + i2.az[k] as u64 * acc.bz[k] as u64) % P) as u32;
        // STACK-STRENGTH §6.3: (Az1+r*Az2)∘(Bz1+r*Bz2)
        //   = Cz1 + r*T + r²*Cz2. Coefficients attach to T and Cz2
        //   respectively — the first landing had them swapped.
        cz[k] = ((acc.cz[k] as u64 + r as u64 * t[k] as u64 + r2 * i2.cz[k] as u64) % P) as u32;
    }
    let mut x = vec![0u32; acc.x.len()];
    for k in 0..x.len() {
        x[k] = ((acc.x[k] as u64 + r as u64 * i2.x[k] as u64) % P) as u32;
    }
    FoldedInstance { az, bz, cz, x, t }
}

pub fn satisfies(inst: &FoldedInstance) -> bool {
    inst.az.iter().zip(inst.bz.iter()).zip(inst.cz.iter())
        .all(|((&a, &b), &c)| ((a as u64 * b as u64) % P) as u32 == c)
}
