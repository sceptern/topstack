// Many tasks, each building its own trees: Box, and bumpalo, the arena library real Rust code uses.
#![forbid(unsafe_code)]
use bumpalo::Bump;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::time::Instant;
const D: u32 = 11;
const JOBS: usize = 6000;
struct Boxed { v: i64, l: Option<Box<Boxed>>, r: Option<Box<Boxed>> }
fn build_box(d: u32, v: i64) -> Box<Boxed> { Box::new(if d > 0 { Boxed { v, l: Some(build_box(d - 1, v * 2)), r: Some(build_box(d - 1, v * 2 + 1)) } } else { Boxed { v, l: None, r: None } }) }
fn sum_box(n: &Option<Box<Boxed>>) -> i64 { match n { Some(n) => n.v + sum_box(&n.l) + sum_box(&n.r), None => 0 } }
struct Node<'a> { v: i64, l: Option<&'a Node<'a>>, r: Option<&'a Node<'a>> }
fn build<'a>(b: &'a Bump, d: u32, v: i64) -> &'a Node<'a> { let (l, r) = if d > 0 { (Some(build(b, d - 1, v * 2)), Some(build(b, d - 1, v * 2 + 1))) } else { (None, None) }; b.alloc(Node { v, l, r }) }
fn sum(n: Option<&Node>) -> i64 { match n { Some(n) => n.v + sum(n.l) + sum(n.r), None => 0 } }
fn run<S>(t: usize, name: &str, start: impl Fn() -> S + Sync, job: impl Fn(&mut S, usize) -> i64 + Sync) {
    let mut ms = vec![]; let mut total = 0;
    for _ in 0..5 {
        let next = AtomicUsize::new(0); let t0 = Instant::now();
        total = std::thread::scope(|sc| { let hs: Vec<_> = (0..t).map(|_| sc.spawn(|| { let mut st = start(); let mut s = 0; loop { let i = next.fetch_add(1, Relaxed); if i >= JOBS { break s; } s += job(&mut st, i); } })).collect(); hs.into_iter().map(|h| h.join().unwrap()).sum::<i64>() });
        ms.push(t0.elapsed().as_secs_f64() * 1e3);
    }
    ms.sort_by(f64::total_cmp);
    println!("{t:2} threads  {name:44} {:7.0} ms   (check {total})", ms[2]);
}
fn main() {
    let most: usize = std::env::args().nth(1).and_then(|s| s.parse().ok()).unwrap_or(2);
    let mut t = 1;
    loop {
        run(t, "Rust: Box", || (), |_, i| sum_box(&Some(build_box(D, i as i64 % 7 + 1))));
        run(t, "Rust: bumpalo, a new arena per task", || (), |_, i| { let b = Bump::new(); sum(Some(build(&b, D, i as i64 % 7 + 1))) });
        run(t, "Rust: bumpalo, one arena per thread, reset", Bump::new, |b, i| { b.reset(); sum(Some(build(b, D, i as i64 % 7 + 1))) });
        if t == most { break; }
        t = most.min(t * 2);
    }
}
