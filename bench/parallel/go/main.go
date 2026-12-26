// The store benchmark in ordinary Go: a sync.Mutex per item, and the two rounds with goroutines and a WaitGroup.
package main

import ("fmt"; "os"; "runtime"; "sort"; "strconv"; "sync"; "time")

const N, K = uint64(16000000), uint64(1 << 20)

func mix(x uint64) uint64 { x += 0x9e3779b97f4a7c15; x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9; x = (x ^ (x >> 27)) * 0x94d049bb133111eb; return x ^ (x >> 31) }
func item(k, hot uint64) uint64 { if (k>>20)%100 < hot { return (k & 15) * 65521 % K }; return (k >> 32) & (K - 1) }
func isWrite(k, wr uint64) bool { return (k>>8)%100 < wr }

type Locked struct { mu sync.Mutex; w [4]uint64; _ [24]byte }
type Item struct { w [4]uint64; _ [32]byte }

var sink uint64

func median(f func() float64) float64 { v := make([]float64, 5); for i := range v { runtime.GC(); v[i] = f() }; sort.Float64s(v); return v[2] }
func check(got, want uint64) { if got != want { panic("wrong total") } }

func main() {
	T := uint64(2); if len(os.Args) > 1 { t, _ := strconv.Atoi(os.Args[1]); T = uint64(t) }
	runtime.GOMAXPROCS(int(T))
	for _, hot := range []uint64{0, 50, 90} { for _, wr := range []uint64{10, 50} {
		want := uint64(0); for i := uint64(0); i < N; i++ { if isWrite(mix(i), wr) { want++ } }
		sums := make([][8]uint64, T); defer func() { for _, s := range sums { sink += s[0] } }()
		ms := median(func() float64 {
			a := make([]Locked, K); var wg sync.WaitGroup; t0 := time.Now()
			for t := uint64(0); t < T; t++ { wg.Add(1); go func(t uint64) { defer wg.Done(); s := uint64(0)
				for i := N * t / T; i < N*(t+1)/T; i++ { k := mix(i); x := &a[item(k, hot)]; x.mu.Lock()
					if isWrite(k, wr) { for j := range x.w { x.w[j]++ } } else { s += x.w[0] + x.w[3] }; x.mu.Unlock() }
				sums[t][0] += s }(t) }
			wg.Wait(); d := time.Since(t0); g := uint64(0); for i := range a { g += a[i].w[0] }; check(g, want); return float64(d.Microseconds()) / 1000 })
		fmt.Printf("ROW Go|Mutex per item|%d|%d|%.1f\n", hot, wr, ms)
		for _, each := range []uint64{1 << 16, 1024} {
			ms = median(func() float64 {
				a := make([]Item, K); piece := (K + T - 1) / T; notes := make([][][]uint32, T)
				for i := range notes { notes[i] = make([][]uint32, T); for j := range notes[i] { notes[i][j] = make([]uint32, 0, each) } }
				var wg sync.WaitGroup; t0 := time.Now()
				for from := uint64(0); from < N; from += each * T {
					for t := uint64(0); t < T; t++ { wg.Add(1); go func(t uint64) { defer wg.Done(); s := uint64(0); out := notes[t]; for j := range out { out[j] = out[j][:0] }
						for i := min(N, from+each*t); i < min(N, from+each*(t+1)); i++ { k := mix(i); j := item(k, hot)
							if isWrite(k, wr) { p := j / piece; out[p] = append(out[p], uint32(j)) } else { s += a[j].w[0] + a[j].w[3] } }
						sums[t][0] += s }(t) }
					wg.Wait()
					for t := uint64(0); t < T; t++ { wg.Add(1); go func(t uint64) { defer wg.Done(); for _, n := range notes { for _, j := range n[t] { x := &a[j]; for q := range x.w { x.w[q]++ } } } }(t) }
					wg.Wait() }
				d := time.Since(t0); g := uint64(0); for i := range a { g += a[i].w[0] }; check(g, want); return float64(d.Microseconds()) / 1000 })
			name := "two rounds"; if each == 1024 { name += ", batches of 1024" }
			fmt.Printf("ROW Go|%s|%d|%d|%.1f\n", name, hot, wr, ms) }
	} }
}
