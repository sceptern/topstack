// The same in safe Rust: a Box per node, and the usual fast way, one Vec of nodes per tree with indexes for links.
#![forbid(unsafe_code)]
use rayon::prelude::*;
use std::time::Instant;
const D: u32 = 11; const N: usize = 2000;
struct Node { v: i64, l: Option<Box<Node>>, r: Option<Box<Node>> }
fn build(d: u32, v: i64) -> Box<Node> { let (l, r) = if d > 0 { (Some(build(d - 1, v * 2)), Some(build(d - 1, v * 2 + 1))) } else { (None, None) }; Box::new(Node { v, l, r }) }
fn sum(n: &Node) -> i64 { n.v + n.l.as_ref().map_or(0, |x| sum(x)) + n.r.as_ref().map_or(0, |x| sum(x)) }
struct Small { v: i32, l: u32, r: u32 }
fn flat(a: &mut Vec<Small>, d: u32, v: i64) -> u32 { let i = a.len() as u32; a.push(Small { v: v as i32, l: 0, r: 0 }); if d > 0 { let l = flat(a, d - 1, v * 2); let r = flat(a, d - 1, v * 2 + 1); a[i as usize].l = l; a[i as usize].r = r; } i }
fn sumf(a: &[Small], i: u32) -> i64 { let n = &a[i as usize]; n.v as i64 + if n.l != 0 { sumf(a, n.l) + sumf(a, n.r) } else { 0 } }
fn show<T: Send + Sync>(name: &str, t: usize, make: impl Fn(usize) -> T + Sync, read: impl Fn(&T) -> i64 + Sync) {
    let mut r: Vec<[f64; 3]> = vec![]; let mut s = 0;
    for _ in 0..7 { let t0 = Instant::now(); let a: Vec<T> = (0..N).into_par_iter().map(&make).collect(); let t1 = Instant::now(); s = a.par_iter().map(&read).sum(); let t2 = Instant::now(); a.into_par_iter().for_each(drop); let t3 = Instant::now();
        r.push([(t1 - t0).as_secs_f64() * 1e3, (t2 - t1).as_secs_f64() * 1e3, (t3 - t2).as_secs_f64() * 1e3]); }
    let m: Vec<f64> = (0..3).map(|i| { let mut x: Vec<f64> = r.iter().map(|t| t[i]).collect(); x.sort_by(f64::total_cmp); x[3] }).collect();
    println!("{t:2} threads  {name:46} build {:5.0} ms   read {:4.0} ms   free {:5.1} ms   all {:5.0} ms   ({s})", m[0], m[1], m[2], m[0] + m[1] + m[2]);
}
fn main() {
    let most: usize = std::env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(2); let mut t = 1;
    loop { rayon::ThreadPoolBuilder::new().num_threads(t).build().unwrap().install(|| {
            show("Rust: Box", t, |i| build(D, (i % 7 + 1) as i64), |n| sum(n));
            show("Rust: one Vec per tree, links are indexes", t, |i| { let mut a = Vec::with_capacity(4095); flat(&mut a, D, (i % 7 + 1) as i64); a }, |a| sumf(a, 0)); });
        if t == most { break; } t = most.min(t * 2); }
}
