#![no_main]
use libfuzzer_sys::fuzz_target;
use harmos_kun_rs::h1_h2a_record;

// Must never panic for any f64 (NaN, inf, subnormal, negative zero) or any u64.
fuzz_target!(|data: &[u8]| {
    if data.len() < 16 {
        return;
    }
    let mut f = [0u8; 8];
    f.copy_from_slice(&data[0..8]);
    let qrom_loss = f64::from_le_bytes(f);
    let mut g = [0u8; 8];
    g.copy_from_slice(&data[8..16]);
    let grinding_bits = u64::from_le_bytes(g);
    let _ = h1_h2a_record::ledger_budget(qrom_loss, grinding_bits);
});
