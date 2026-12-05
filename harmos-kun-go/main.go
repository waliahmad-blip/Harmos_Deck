// harmos-kun-go — the K2 second implementation (E13 byte-agreement).
//
// Mirrors harmos.lib.kun.{blake3_reference,poseidon2_hb,transcript} exactly.
// The differential test proves byte-identical output against Python. Two
// implementations can share a bug; three cannot.
package main

import (
	"bufio"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math/bits"
	"os"
	"strconv"
	"strings"
)

// ---------- BLAKE3 ----------
var iv = [8]uint32{
	0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
	0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
}

var msgPerm = [16]int{2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8}

const (
	chunkStart = 1
	chunkEnd   = 2
	parent     = 4
	root       = 8
	keyed      = 16
	deriveKeyContext  = 32
	deriveKeyMaterial = 64
	chunkSize  = 1024
)

// Poseidon2 over KoalaBear — the in-circuit hash (ruling C).
const (
	p        = 2130706433
	t        = 8
	rfExt    = 8
	rpInt    = 22
	sboxExp  = 7
	domainLo = 0x4B3A1
	domainHi = 0x5C2B9
)

var diag = [8]uint32{2, 3, 5, 7, 11, 13, 17, 19}

func rotr(x uint32, n int) uint32 { return bits.RotateLeft32(x, -n) }

func g(s *[16]uint32, a, b, c, d int, mx, my uint32) {
	s[a] = s[a] + s[b] + mx
	s[d] = rotr(s[d]^s[a], 16)
	s[c] = s[c] + s[d]
	s[b] = rotr(s[b]^s[c], 12)
	s[a] = s[a] + s[b] + my
	s[d] = rotr(s[d]^s[a], 8)
	s[c] = s[c] + s[d]
	s[b] = rotr(s[b]^s[c], 7)
}

func compress(cv [8]uint32, block [16]uint32, counter uint64, blockLen uint32, flags uint32) [16]uint32 {
	var s [16]uint32
	copy(s[:8], cv[:])
	copy(s[8:12], iv[:4])
	s[12] = uint32(counter)
	s[13] = uint32(counter >> 32)
	s[14] = blockLen
	s[15] = flags
	m := block
	for r := 0; r < 7; r++ {
		g(&s, 0, 4, 8, 12, m[0], m[1])
		g(&s, 1, 5, 9, 13, m[2], m[3])
		g(&s, 2, 6, 10, 14, m[4], m[5])
		g(&s, 3, 7, 11, 15, m[6], m[7])
		g(&s, 0, 5, 10, 15, m[8], m[9])
		g(&s, 1, 6, 11, 12, m[10], m[11])
		g(&s, 2, 7, 8, 13, m[12], m[13])
		g(&s, 3, 4, 9, 14, m[14], m[15])
		if r < 6 {
			var perm [16]uint32
			for i := 0; i < 16; i++ {
				perm[i] = m[msgPerm[i]]
			}
			m = perm
		}
	}
	for i := 0; i < 8; i++ {
		s[i] ^= s[i+8]
		s[i+8] ^= cv[i]
	}
	return s
}

func words(blk []byte) [16]uint32 {
	var w [16]uint32
	n := (len(blk) + 3) / 4
	for j := 0; j < n; j++ {
		start := j * 4
		end := start + 4
		if end > len(blk) {
			end = len(blk)
		}
		var buf [4]byte
		copy(buf[:], blk[start:end])
		w[j] = binary.LittleEndian.Uint32(buf[:])
	}
	return w
}

func chunkCV(initCV [8]uint32, chunk []byte, counter uint64, isRoot bool,
	extra uint32) [8]uint32 {
	cv := initCV
	nb := (len(chunk) + 63) / 64
	if nb < 1 {
		nb = 1
	}
	for i := 0; i < nb; i++ {
		start := i * 64
		end := start + 64
		if end > len(chunk) {
			end = len(chunk)
		}
		blk := chunk[start:end]
		flags := extra
		if i == 0 {
			flags |= chunkStart
		}
		if i == nb-1 {
			flags |= chunkEnd
			if isRoot {
				flags |= root
			}
		}
		out := compress(cv, words(blk), counter, uint32(len(blk)), flags)
		copy(cv[:], out[:8])
	}
	return cv
}

// PARENT-CV SEMANTICS (the latent bug, fixed 2026-12-05): parent
// compressions take the TREE KEY as the input chaining value — IV for
// unkeyed, the key for keyed_hash, the context CV for derive_key.
func build(cvs [][8]uint32, lo, hi int, isRoot bool, extra uint32,
	parentKey [8]uint32) [8]uint32 {
	n := hi - lo
	if n == 1 {
		return cvs[lo]
	}
	k := 1 << (bits.Len(uint(n-1)) - 1)
	l := build(cvs, lo, lo+k, false, extra, parentKey)
	r := build(cvs, lo+k, hi, false, extra, parentKey)
	var block [16]uint32
	copy(block[:8], l[:])
	copy(block[8:], r[:])
	flags := uint32(parent) | extra
	if isRoot {
		flags |= root
	}
	out := compress(parentKey, block, 0, 64, flags)
	var cv [8]uint32
	copy(cv[:], out[:8])
	return cv
}

func tree(data []byte, chunkInit [8]uint32, extra uint32,
	parentKey [8]uint32) [8]uint32 {
	n := len(data)
	if n == 0 {
		out := compress(chunkInit, [16]uint32{}, 0, 0,
			chunkStart|chunkEnd|root|extra)
		var cv [8]uint32
		copy(cv[:], out[:8])
		return cv
	}
	if n <= chunkSize {
		return chunkCV(chunkInit, data, 0, true, extra)
	}
	var chunks [][]byte
	for i := 0; i < n; i += chunkSize {
		e := i + chunkSize
		if e > n {
			e = n
		}
		chunks = append(chunks, data[i:e])
	}
	cvs := make([][8]uint32, len(chunks))
	for i, ch := range chunks {
		cvs[i] = chunkCV(chunkInit, ch, uint64(i), false, extra)
	}
	return build(cvs, 0, len(cvs), true, extra, parentKey)
}

func pack(cv [8]uint32) [32]byte {
	var out [32]byte
	for i := 0; i < 8; i++ {
		binary.LittleEndian.PutUint32(out[i*4:], cv[i])
	}
	return out
}

func blake3(data []byte) [32]byte {
	return pack(tree(data, iv, 0, iv))
}

func mac(key []byte, data []byte) [32]byte {
	if len(key) != 32 {
		panic("key must be 32 bytes")
	}
	var padded [64]byte
	copy(padded[:], key)
	w := words(padded[:])
	var keyCV [8]uint32
	copy(keyCV[:], w[:8])
	return pack(tree(data, keyCV, keyed, keyCV))
}

func deriveKey(context, material []byte) [32]byte {
	if len(context) < 1 || len(context) > 64 {
		panic("context must be 1..64 bytes")
	}
	var padded [64]byte
	copy(padded[:], context)
	w := words(padded[:])
	out := compress(iv, w, 0, uint32(len(context)),
		deriveKeyContext|chunkStart|chunkEnd|root)
	var ctxKey [8]uint32
	copy(ctxKey[:], out[:8])
	return pack(tree(material, ctxKey, deriveKeyMaterial, ctxKey))
}

func variant() []byte {
	return []byte(fmt.Sprintf("t%d-rf%d-rp%d-x%d", t, rfExt, rpInt, sboxExp))
}

func rc(r, i uint32) uint32 {
	input := append([]byte("HARMOS-P2HB-"), variant()...)
	var rb [4]byte
	binary.BigEndian.PutUint32(rb[:], r)
	input = append(input, rb[:]...)
	binary.BigEndian.PutUint32(rb[:], i)
	input = append(input, rb[:]...)
	h := blake3(input)
	return binary.LittleEndian.Uint32(h[:4]) % p
}

func sbox(a uint32) uint32 {
	x := uint64(a)
	x2 := x * x % p
	x4 := x2 * x2 % p
	return uint32(x4 * x2 % p * x % p)
}

func ext(v [8]uint32) [8]uint32 {
	var s uint64
	for _, x := range v {
		s += uint64(x)
	}
	s %= p
	var out [8]uint32
	for i := 0; i < 8; i++ {
		out[i] = uint32((s + uint64(v[i])) % p)
	}
	return out
}

func intLayer(v [8]uint32) [8]uint32 {
	var s uint64
	for _, x := range v {
		s += uint64(x)
	}
	s %= p
	var out [8]uint32
	for i := 0; i < 8; i++ {
		out[i] = uint32((uint64(diag[i])*uint64(v[i])%p + s + p - uint64(v[i])) % p)
	}
	return out
}

func permute(state [8]uint32) [8]uint32 {
	v := state
	for r := 0; r < rfExt/2; r++ {
		for i := 0; i < 8; i++ {
			v[i] = sbox(uint32((uint64(v[i]) + uint64(rc(uint32(r), uint32(i)))) % p))
		}
		v = ext(v)
	}
	for r := 0; r < rpInt; r++ {
		lane := r % 8
		v[lane] = sbox(uint32((uint64(v[lane]) + uint64(rc(uint32(rfExt/2+r), uint32(lane)))) % p))
		v = intLayer(v)
	}
	for r := 0; r < rfExt/2; r++ {
		rr := uint32(rfExt/2 + rpInt + r)
		for i := 0; i < 8; i++ {
			v[i] = sbox(uint32((uint64(v[i]) + uint64(rc(rr, uint32(i)))) % p))
		}
		v = ext(v)
	}
	return v
}

func hashPair(a, b uint32) uint32 {
	return permute([8]uint32{a, b, 0, 0, domainLo, domainHi, 0, t})[0]
}

func hashElems(elems []uint32) uint32 {
	if len(elems) == 0 {
		panic("hash_elems needs >= 1 element")
	}
	rate := t - 2
	state := [8]uint32{domainLo, domainHi, 0, 0, 0, 0, 0, 0}
	stream := make([]uint32, 0, len(elems)+1)
	for _, e := range elems {
		stream = append(stream, e%p)
	}
	stream = append(stream, 1)
	for len(stream)%rate != 0 {
		stream = append(stream, 0)
	}
	for i := 0; i < len(stream); i += rate {
		copy(state[2:], stream[i:i+rate])
		state = permute(state)
	}
	return state[0]
}

// ---------- Transcript ----------
type Transcript struct {
	s      [32]byte
	domain []byte
}

func newTranscript(domain []byte) *Transcript {
	input := append([]byte("HARMOS-TRANSCRIPT-V1\x00"), domain...)
	return &Transcript{s: blake3(input), domain: domain}
}

func (tr *Transcript) absorb(label, msg []byte) {
	var buf []byte
	buf = append(buf, []byte("T.A")...)
	var lb [4]byte
	binary.BigEndian.PutUint32(lb[:], uint32(len(label)))
	buf = append(buf, lb[:]...)
	buf = append(buf, label...)
	var mb [8]byte
	binary.BigEndian.PutUint64(mb[:], uint64(len(msg)))
	buf = append(buf, mb[:]...)
	buf = append(buf, msg...)
	buf = append(buf, tr.s[:]...)
	tr.s = blake3(buf)
}

func (tr *Transcript) challenge(n int) []byte {
	var buf []byte
	buf = append(buf, []byte("T.C")...)
	buf = append(buf, tr.s[:]...)
	var nb [4]byte
	binary.BigEndian.PutUint32(nb[:], uint32(n))
	buf = append(buf, nb[:]...)
	nxt := blake3(buf)
	var sb []byte
	sb = append(sb, []byte("T.S")...)
	sb = append(sb, tr.s[:]...)
	sb = append(sb, nxt[:]...)
	tr.s = blake3(sb)
	return nxt[:n]
}

func (tr *Transcript) challengeField() uint32 {
	lim := uint64(1<<32) - (uint64(1<<32) % p)
	for {
		c := tr.challenge(4)
		v := uint64(binary.BigEndian.Uint32(c))
		if v < lim {
			return uint32(v % p)
		}
	}
}

// ---------- CLI ----------
func main() {
	scanner := bufio.NewScanner(os.Stdin)
	scanner.Buffer(make([]byte, 1024*1024), 1024*1024)
	if !scanner.Scan() {
		fmt.Fprintln(os.Stderr, "no input")
		os.Exit(1)
	}
	input := strings.TrimSpace(scanner.Text())
	switch {
	case strings.HasPrefix(input, "blake3:"):
		data, err := hex.DecodeString(strings.TrimPrefix(input, "blake3:"))
		if err != nil {
			fmt.Fprintln(os.Stderr, "bad hex")
			os.Exit(1)
		}
		h := blake3(data)
		fmt.Println(hex.EncodeToString(h[:]))
	case strings.HasPrefix(input, "blake3_keyed:"):
		rest := strings.TrimPrefix(input, "blake3_keyed:")
		parts := strings.SplitN(rest, ":", 2)
		key, err := hex.DecodeString(parts[0])
		if err != nil || len(key) != 32 {
			fmt.Fprintln(os.Stderr, "bad key hex")
			os.Exit(1)
		}
		data, err := hex.DecodeString(parts[1])
		if err != nil {
			fmt.Fprintln(os.Stderr, "bad data hex")
			os.Exit(1)
		}
		h := mac(key, data)
		fmt.Println(hex.EncodeToString(h[:]))
	case strings.HasPrefix(input, "blake3_derive:"):
		rest := strings.TrimPrefix(input, "blake3_derive:")
		parts := strings.SplitN(rest, ":", 2)
		ctx, err := hex.DecodeString(parts[0])
		if err != nil {
			fmt.Fprintln(os.Stderr, "bad context hex")
			os.Exit(1)
		}
		data, err := hex.DecodeString(parts[1])
		if err != nil {
			fmt.Fprintln(os.Stderr, "bad data hex")
			os.Exit(1)
		}
		h := deriveKey(ctx, data)
		fmt.Println(hex.EncodeToString(h[:]))
	case strings.HasPrefix(input, "poseidon2:"):
		parts := strings.Split(strings.TrimPrefix(input, "poseidon2:"), ",")
		a, _ := strconv.ParseUint(parts[0], 10, 32)
		b, _ := strconv.ParseUint(parts[1], 10, 32)
		fmt.Printf("%08x\n", hashPair(uint32(a), uint32(b)))
	case strings.HasPrefix(input, "poseidon2_elems:"):
		parts := strings.Split(strings.TrimPrefix(input, "poseidon2_elems:"), ",")
		elems := make([]uint32, len(parts))
		for i, s := range parts {
			v, _ := strconv.ParseUint(s, 10, 32)
			elems[i] = uint32(v)
		}
		fmt.Printf("%08x\n", hashElems(elems))
	case strings.HasPrefix(input, "transcript:"):
		parts := strings.Split(strings.TrimPrefix(input, "transcript:"), ":")
		domain, _ := hex.DecodeString(parts[0])
		label, _ := hex.DecodeString(parts[1])
		msg, _ := hex.DecodeString(parts[2])
		n, _ := strconv.Atoi(parts[3])
		tr := newTranscript(domain)
		tr.absorb(label, msg)
		fmt.Println(hex.EncodeToString(tr.challenge(n)))
	case strings.HasPrefix(input, "fold:"):
		var payload struct {
			I1 Instance `json:"i1"`
			I2 Instance `json:"i2"`
			R  uint32   `json:"r"`
		}
		if err := json.Unmarshal([]byte(strings.TrimPrefix(input, "fold:")), &payload); err != nil {
			fmt.Fprintln(os.Stderr, "bad json:", err)
			os.Exit(1)
		}
		acc := fromInstance(payload.I1)
		folded, err := fold(acc, payload.I2, payload.R)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		out := map[string]interface{}{
			"az": folded.Az, "bz": folded.Bz, "cz": folded.Cz,
			"x": folded.X, "t": folded.T, "satisfies": satisfies(folded),
		}
		b, _ := json.Marshal(out)
		fmt.Println(string(b))
	default:
		fmt.Fprintln(os.Stderr, "unknown command")
		os.Exit(1)
	}
}
