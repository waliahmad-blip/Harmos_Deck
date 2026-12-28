#![no_main]
use libfuzzer_sys::fuzz_target;
use harmos_kun_rs::merkle6144;

// Regression target. Before the length guard in verify_path, a wrong-length
// leaf or path element reached node() and panicked. Input [10, 10] reproduced
// it. verify_path must now return false and never panic.
fuzz_target!(|data: &[u8]| {
    if data.len() < 3 {
        return;
    }
    let out = merkle6144::OUT;
    let root_len = (data[0] as usize) % (out + 1);
    let leaf_len = (data[1] as usize) % (out + 1);
    let rest = &data[2..];
    if rest.len() < root_len + leaf_len {
        return;
    }
    let root = &rest[0..root_len];
    let leaf = &rest[root_len..root_len + leaf_len];
    let tail = &rest[root_len + leaf_len..];
    let mut path: Vec<Vec<u8>> = Vec::new();
    let mut p = 0usize;
    while p < tail.len() {
        let n = (tail[p] as usize) % (out + 1);
        p += 1;
        if p + n > tail.len() {
            break;
        }
        path.push(tail[p..p + n].to_vec());
        p += n;
    }
    let _ = merkle6144::verify_path(root, leaf, 0usize, &path, 2usize);
});
