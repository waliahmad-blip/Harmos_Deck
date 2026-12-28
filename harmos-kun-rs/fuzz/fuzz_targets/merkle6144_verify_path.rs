#![no_main]
use libfuzzer_sys::fuzz_target;
use harmos_kun_rs::merkle6144;

fuzz_target!(|data: &[u8]| {
    let out = merkle6144::OUT;
    if data.len() < 2 * out + 16 {
        return;
    }
    let root = &data[0..out];
    let leaf = &data[out..2 * out];
    let mut p = 2 * out;
    let mut b = [0u8; 8];
    b.copy_from_slice(&data[p..p + 8]);
    let index = u64::from_le_bytes(b) as usize;
    p += 8;
    b.copy_from_slice(&data[p..p + 8]);
    let count = u64::from_le_bytes(b) as usize;
    p += 8;
    let mut path: Vec<Vec<u8>> = Vec::new();
    while p + out <= data.len() {
        path.push(data[p..p + out].to_vec());
        p += out;
    }
    let _ = merkle6144::verify_path(root, leaf, index, &path, count);
});
