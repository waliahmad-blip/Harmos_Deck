// harmos-kun-go — the folding layer (K2 completion, E13 byte-agreement).
//
// Mirrors harmos.lib.kun.folding exactly. This is the layer where the
// r/r2 swap lived (§119.7): Python and Rust agreed on the WRONG answer
// because both carried the same error. A third implementation written
// from the spec is the only proof the spec is unambiguous.
//
// The fold (STACK-STRENGTH §6.3):
//   Az = Az1 + r*Az2
//   Bz = Bz1 + r*Bz2
//   T  = Az1∘Bz2 + Az2∘Bz1
//   Cz = Cz1 + r*T + r²*Cz2      <- coefficients attach to T and Cz2
//   x  = x1 + r*x2
package main

import "fmt"

type Instance struct {
	Az []uint32 `json:"az"`
	Bz []uint32 `json:"bz"`
	Cz []uint32 `json:"cz"`
	X  []uint32 `json:"x"`
}

type FoldedInstance struct {
	Az []uint32 `json:"az"`
	Bz []uint32 `json:"bz"`
	Cz []uint32 `json:"cz"`
	X  []uint32 `json:"x"`
	T  []uint32 `json:"t"`
}

func fromInstance(i Instance) FoldedInstance {
	return FoldedInstance{
		Az: append([]uint32{}, i.Az...),
		Bz: append([]uint32{}, i.Bz...),
		Cz: append([]uint32{}, i.Cz...),
		X:  append([]uint32{}, i.X...),
		T:  make([]uint32, len(i.Az)),
	}
}

func fold(acc FoldedInstance, i2 Instance, r uint32) (FoldedInstance, error) {
	// Design §2: same structure required.
	if len(acc.Az) != len(i2.Az) || len(acc.Bz) != len(i2.Bz) || len(acc.Cz) != len(i2.Cz) {
		return FoldedInstance{}, fmt.Errorf(
			"instances must share structure: acc=%d/%d/%d i2=%d/%d/%d",
			len(acc.Az), len(acc.Bz), len(acc.Cz),
			len(i2.Az), len(i2.Bz), len(i2.Cz))
	}
	n := len(acc.Az)
	az := make([]uint32, n)
	bz := make([]uint32, n)
	t := make([]uint32, n)
	cz := make([]uint32, n)
	r2 := uint32(uint64(r) * uint64(r) % p)
	for k := 0; k < n; k++ {
		az[k] = uint32((uint64(acc.Az[k]) + uint64(r)*uint64(i2.Az[k])) % p)
		bz[k] = uint32((uint64(acc.Bz[k]) + uint64(r)*uint64(i2.Bz[k])) % p)
		t[k] = uint32((uint64(acc.Az[k])*uint64(i2.Bz[k]) +
			uint64(i2.Az[k])*uint64(acc.Bz[k])) % p)
		// STACK-STRENGTH §6.3: Cz = Cz1 + r*T + r²*Cz2.
		// Coefficients attach to T and Cz2 respectively — NOT swapped.
		cz[k] = uint32((uint64(acc.Cz[k]) + uint64(r)*uint64(t[k]) +
			uint64(r2)*uint64(i2.Cz[k])) % p)
	}
	x := make([]uint32, len(acc.X))
	for k := 0; k < len(x); k++ {
		x[k] = uint32((uint64(acc.X[k]) + uint64(r)*uint64(i2.X[k])) % p)
	}
	return FoldedInstance{Az: az, Bz: bz, Cz: cz, X: x, T: t}, nil
}

func satisfies(inst FoldedInstance) bool {
	for k := 0; k < len(inst.Az); k++ {
		if uint32(uint64(inst.Az[k])*uint64(inst.Bz[k])%p) != inst.Cz[k] {
			return false
		}
	}
	return true
}

func foldN(instances []Instance, tr *Transcript) (FoldedInstance, error) {
	if len(instances) < 2 {
		return FoldedInstance{}, fmt.Errorf("fold_n needs >= 2 instances")
	}
	acc := fromInstance(instances[0])
	for _, inst := range instances[1:] {
		r := tr.challengeField()
		var err error
		acc, err = fold(acc, inst, r)
		if err != nil {
			return FoldedInstance{}, err
		}
	}
	return acc, nil
}
