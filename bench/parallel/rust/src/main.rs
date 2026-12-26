// The store benchmark in ordinary safe Rust: a Mutex or RwLock per item, and the two rounds with Rayon.
#![forbid(unsafe_code)]
use rayon::prelude::*;
use std::sync::{Mutex, RwLock};
use std::time::Instant;
const N: u64 = 16_000_000;
const K: u64 = 1 << 20;
#[inline(always)]
fn mix(x: u64) -> u64 {
    let mut x = x.wrapping_add(0x9e3779b97f4a7c15);
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d049bb133111eb);
    x ^ (x >> 31)
}
#[inline(always)]
fn item(k: u64, hot: u64) -> usize { (if (k >> 20) % 100 < hot { (k & 15) * 65521 % K } else { (k >> 32) & (K - 1) }) as usize }
#[inline(always)]
fn is_write(k: u64, wr: u64) -> bool { (k >> 8) % 100 < wr }
#[repr(align(64))]
struct Locked(Mutex<[u64; 4]>);
#[repr(align(64))]
struct RwLocked(RwLock<[u64; 4]>);
#[repr(align(64))]
#[derive(Clone, Copy)]
struct Item([u64; 4]);
fn median(mut f: impl FnMut() -> f64) -> f64 { let mut v: Vec<f64> = (0..5).map(|_| f()).collect(); v.sort_by(f64::total_cmp); v[2] }
fn main() {
    let t: usize = std::env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(2);
    rayon::ThreadPoolBuilder::new().num_threads(t).build_global().unwrap();
    for hot in [0u64, 50, 90] { for wr in [10u64, 50] {
        let want = (0..N).into_par_iter().filter(|&i| is_write(mix(i), wr)).count() as u64;
        let ms = median(|| {
            let a: Vec<Locked> = (0..K).map(|_| Locked(Mutex::new([0; 4]))).collect();
            let t0 = Instant::now();
            let s: u64 = std::thread::scope(|sc| { let a = &a; let hs: Vec<_> = (0..t as u64).map(|w| sc.spawn(move || { let mut s = 0u64;
                for i in N * w / t as u64..N * (w + 1) / t as u64 { let k = mix(i); let mut g = a[item(k, hot)].0.lock().unwrap();
                    if is_write(k, wr) { for y in g.iter_mut() { *y += 1; } } else { s = s.wrapping_add(g[0] + g[3]); } } s })).collect();
                hs.into_iter().fold(0u64, |x, h| x.wrapping_add(h.join().unwrap())) });
            let ms = t0.elapsed().as_secs_f64() * 1e3; std::hint::black_box(s);
            assert_eq!(a.iter().map(|x| x.0.lock().unwrap()[0]).sum::<u64>(), want); ms });
        println!("ROW Rust|Mutex per item|{hot}|{wr}|{ms:.1}");
        let ms = median(|| {
            let a: Vec<RwLocked> = (0..K).map(|_| RwLocked(RwLock::new([0; 4]))).collect();
            let t0 = Instant::now();
            let s: u64 = std::thread::scope(|sc| { let a = &a; let hs: Vec<_> = (0..t as u64).map(|w| sc.spawn(move || { let mut s = 0u64;
                for i in N * w / t as u64..N * (w + 1) / t as u64 { let k = mix(i); let x = &a[item(k, hot)].0;
                    if is_write(k, wr) { for y in x.write().unwrap().iter_mut() { *y += 1; } } else { let g = x.read().unwrap(); s = s.wrapping_add(g[0] + g[3]); } } s })).collect();
                hs.into_iter().fold(0u64, |x, h| x.wrapping_add(h.join().unwrap())) });
            let ms = t0.elapsed().as_secs_f64() * 1e3; std::hint::black_box(s);
            assert_eq!(a.iter().map(|x| x.0.read().unwrap()[0]).sum::<u64>(), want); ms });
        println!("ROW Rust|RwLock per item|{hot}|{wr}|{ms:.1}");
        for (each, name) in [(1u64 << 16, "two rounds (Rayon)"), (1024, "two rounds (Rayon), batches of 1024")] {
            let ms = median(|| {
                let mut a = vec![Item([0; 4]); K as usize]; let piece = (K as usize).div_ceil(t);
                let mut notes: Vec<Vec<Vec<u32>>> = (0..t).map(|_| (0..t).map(|_| Vec::with_capacity(each as usize)).collect()).collect();
                let t0 = Instant::now(); let mut total = 0u64; let mut from = 0u64;
                while from < N {
                    let to = N.min(from + each * t as u64); let old = &a;
                    total = total.wrapping_add(notes.par_iter_mut().enumerate().with_max_len(1).map(|(w, out)| { for o in out.iter_mut() { o.clear(); } let mut s = 0u64;
                        for i in (from + each * w as u64).min(to)..(from + each * (w as u64 + 1)).min(to) { let k = mix(i); let j = item(k, hot);
                            if is_write(k, wr) { out[j / piece].push(j as u32); } else { s = s.wrapping_add(old[j].0[0] + old[j].0[3]); } } s }).reduce(|| 0, u64::wrapping_add));
                    let notes = &notes;
                    a.par_chunks_mut(piece).enumerate().with_max_len(1).for_each(|(p, mine)| for from in notes { for &j in &from[p] { for y in mine[j as usize - p * piece].0.iter_mut() { *y += 1; } } });
                    from = to;
                }
                let ms = t0.elapsed().as_secs_f64() * 1e3; std::hint::black_box(total);
                assert_eq!(a.iter().map(|x| x.0[0]).sum::<u64>(), want); ms });
            println!("ROW Rust|{name}|{hot}|{wr}|{ms:.1}");
        }
    } }
}
