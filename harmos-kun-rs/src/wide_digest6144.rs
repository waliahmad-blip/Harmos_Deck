//! HARMOS-W6144: 104-lane sponge, capacity 6144, output 6144 bits (12 squeezes).
pub const LANES: usize = 104;
pub const RATE_LANES: usize = 8;
pub const RATE_BYTES: usize = 64;
pub const OUT_BYTES: usize = 768;
pub const CAPACITY_BITS: usize = LANES * 64 - RATE_LANES * 64;   // 6144, computed not typed
pub const ROUNDS: usize = 12;
pub const LANE_SHIFT: usize = 11;
const MASK: u64 = u64::MAX;

fn rotl(x: u64, n: u32) -> u64 { x.rotate_left(n) }

fn mk_rc(i: u64) -> u64 {
    let mut x = 0x9E3779B97F4A7C15u64.wrapping_mul(i + 1);
    x ^= x >> 29;
    x = x.wrapping_mul(0xBF58476D1CE4E5B9);
    x ^= x >> 32;
    x
}

fn permute(s: &mut [u64; LANES]) {
    let rc: Vec<u64> = (0..ROUNDS as u64).map(mk_rc).collect();
    for r in 0..ROUNDS {
        let mut i = 0;
        while i < LANES {
            let (mut a, mut b, mut c, mut d) = (s[i], s[i+1], s[i+2], s[i+3]);
            a = a.wrapping_add(b); d ^= a; d = rotl(d, 16);
            c = c.wrapping_add(d); b ^= c; b = rotl(b, 12);
            a = a.wrapping_add(b); d ^= a; d = rotl(d, 8);
            c = c.wrapping_add(d); b ^= c; b = rotl(b, 7);
            s[i] = a; s[i+1] = b; s[i+2] = c; s[i+3] = d;
            i += 4;
        }
        let mut t = [0u64; LANES];
        for j in 0..LANES { t[j] = s[(j + LANE_SHIFT) % LANES]; }
        s.copy_from_slice(&t);
        s[0] ^= rc[r];
    }
}

pub fn hash6144(data: &[u8], domain: &[u8]) -> Vec<u8> {
    let hid = b"HARMOS-W6144-v1";
    let mut msg: Vec<u8> = Vec::new();
    msg.extend_from_slice(hid); msg.push(0);
    msg.extend_from_slice(domain); msg.push(0);
    msg.extend_from_slice(data);
    msg.push(0x01);
    while msg.len() % RATE_BYTES != 0 { msg.push(0); }
    let last = msg.len() - 1; msg[last] |= 0x80;

    let mut s = [0u64; LANES];
    for off in (0..msg.len()).step_by(RATE_BYTES) {
        for i in 0..RATE_LANES {
            let mut w = 0u64;
            for j in (0..8).rev() { w = (w << 8) | msg[off + 8*i + j] as u64; }
            s[i] ^= w;
        }
        permute(&mut s);
    }
    let mut out = Vec::with_capacity(OUT_BYTES);
    for _ in 0..(OUT_BYTES / RATE_BYTES) {
        for i in 0..RATE_LANES {
            let mut v = s[i];
            for _ in 0..8 { out.push((v & 0xFF) as u8); v >>= 8; }
        }
        permute(&mut s);
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    const KAT_EMPTY: &str = "9d0f21134152b3d94034b0b9e39739f9320c7d65818053f2d89a5ba238810a1770e76f7a4ca65731050ab18e4d897ddcae0d7e08229f97ed8bd22663ac3125f4502f6633ef6460294b6a93296be519ae71498984212849b13f9051b7d61fe60db61aa8ac72724cb5cf5e782de0a2bb94c279aeea36945a224c678a4b10cd97fc8bdb9007ebed3932e35e4c9744e79fbf8889ad024d301d6efb0df773ebb1d8b30e773b2d1834f9abe6f1207d9e63177ab93dd2c9ea80f22a05c8a097d4c021ea48a5061f3f7c4566507ff222e38e724fdae75db186f42a07368679bfcebce524b5a455514903d5740cb61b2cf75e0cb51bcfc9fdf5c7997505d4571f9f5f4ba8952bb1b050d0756a22261a62ffda093789939ce08f5346992b5a8ba9661c022acff25ae3d8f4e5dae265bf2601c7b8dce040ee65278a47b08d79bd6a98bbc008c443c3b880931845c7deb0a4c07b84aad9d9dade8a4f88d5a015b250aab627af4835d98f7913872593f05f8c2f4a4d9821a1d74cb05bf6727fe13a4b283717fc076568d822f38bd7459320ff9f7b34bb9674796dd5fbbf2d6178f9d4914855e0c01e96715e8a19070b452e3f10b9f3ca5b8dfa69a5078c6de375262f75dc2a9e7566d1ab5947ca96c5dbbf95435678a6e0bd9cd3448fc539d7dd742d055700697bb0be11c5300057cb50383136c11a946fad333b4e44eca42ce74a0e36ff00f29c9c91b735c2b96afa1102167e5d51d18b896d27580512a74bc1bdb3a38e0723da42f5a6c3a55dca19753eccbce4012a575082a864c521857e59231fdd860dd883f0582197109948c8a6c1077b50c733d690dc2504f4fa02d6b5eb266fa35c24f7efdc246ca96429869e1adb9457bca239b698cdc896ad7be300b826caaf3656167cf52b4542a29c1c6a3f109c1b0f5b1f08b9e32be63b48ca75a2bde015c94ec3d8bad72a344f465dd9166531ea4c0b8765dabe3135308b2380c5ee7c58dbe084cf75a1264ea67f5ab4716db4607338b3be871d92ee8a33da49e1974d5239aec241b3506ff878e270fc1136cdbfe500d7142c6153fcf257b914cceab4f6bb61";
    const KAT_ABC: &str = "a8f14077d7658e742a986015bce8d14b31751c5025971241a91dce45907e407de932c72f9718788710e6158c39584ff5bb686c56b1ca230d8d0ce433abc658d595402c2c9fbaa1aa1229b1f35cd975736abbe9ab592e9518ac2c176a82fa794bdf635145acff92390857839c8c4ff1f30cc7b49aa56daf245b4fbfac52040944662382995568dd3398836816fb7c84f57b4b59b26553a97e257bf501ef28049d9f4a26bb81ac786bb56242f81dc86c78f60c7eecb2e02288dd6d9d20c23cd71761f88d886fb6791fde6439760a778814fb481942cb81ffdc56033cf625bd11123cced123d76ef2fd84ae16715c1958e476f69108821d9ef793fad52d17677f6d1e60c709458b0a36013752f57450b7582d0489011393ce79ae408372ee1115d9a583dda4fc49561e801fa6099776020ff494cc977f29b9bf2e457972923f73b71c429a59eeeda5b0f5afb77c3ac3602a9d01fb5e6cc00c04da5429b2dd532baa1916b05cc6b8efd7f48e9be6763d587e6945ed8e2055708e03f882d52e6ef9ba13eeb289a8c826f27b0d88e6a077299888ade6f961a9560644b1075849e660ac6d546f9c0a55f825a6349f7b89399ef64b92c4ff08ebc7d47b081acdc7b593fd746e073c246ffa42863128a68181296655f4074de3cec18e6cca0502b083d360265c1a6e3955e2d8f4f2cea6c56ecf56f0a90ce00efb492bcc4c68012617c8201284d3da8ee6e056cbbdbc488d09de4c64c915f5ef99d6d1ec508d5c0e15941b644e7418ee472838f666624d9c962e309723f406e5d588844dfac5abbbae8d1782c74ab320f6f157a175d89d78cbabeb7c65ed1f0bdd55847f6898ca7db860b552045ed52fe7148fcda1854ced87384e92b19f9e189497117d78051b95b93c0bbe94b9efdb35c30f8fe329e134e632f8e4abd07f1c7310a4672e3d98de12457156bfccfee8c18b28daac74cd9320117169ad9261ad44b59de7c6f8856e538bd0deb362bcdcbf590b033899c992ef4d6abdf9293aa9946885b7054b24e25011d983ba476ac24c5ad1fd06adcd91a32ee0bd7c97d10540b3c7a0b1dca0ebcb5503";
    fn hex(b: &[u8]) -> String { b.iter().map(|x| format!("{:02x}", x)).collect() }
    #[test]
    fn kat_empty_matches_python() { assert_eq!(hex(&hash6144(b"", b"kat")), KAT_EMPTY); }
    #[test]
    fn kat_abc_matches_python() { assert_eq!(hex(&hash6144(b"abc", b"kat")), KAT_ABC); }
}
