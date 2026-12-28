#![no_main]
use libfuzzer_sys::fuzz_target;
use harmos_kun_rs::wide_digest2304;

fuzz_target!(|data: &[u8]| {
    if data.len() < 2 {
        return;
    }
    let split = (data[0] as usize) % (data.len() - 1);
    let rest = &data[1..];
    let (domain, msg) = rest.split_at(split);
    let _ = wide_digest2304::hash2304(msg, domain);
});
