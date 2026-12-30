(* Untrusted (V71, V72): finds the loop invariants that the proved checker (Bounds.v,
   [direct_root_given]) then checks in one pass. The steps are the checker's own (fastcore.ml is a
   copy of its code that build.sh makes, with the faster arithmetic of quick.ml), with three
   differences. A loop is proved from what is known about its own variables only (the checker puts
   the rest back afterwards, [framed]); what was proved for a loop is used again when the loop is met
   again, inside another one, with at least as much known; and [slim] tests only new facts.
   A mistake here can only make a proof fail. *)
open Tscore
open Fastcore
exception Out_of_time
let deadline = ref infinity
let fmap = List.concat_map

(* Three ways to go, tried in this order. [eager]: weaken the last invariant even when it
   does not fit the new entry; it can lose a fact that a fresh start finds. [retry]: a loop with
   something not shown gets a fresh start. [full]: every fact is tested for being implied
   by the others after each statement, as the checker does, not only the new ones; slow for large
   programs. *)
type way = { eager : bool; retry : bool; full : bool }
let quick = { eager = true; retry = false; full = false }
let careful = { eager = false; retry = true; full = false }
let thorough = { careful with full = true }

type proved = { pre : facts list; res : anr; hint : hint }      (* a loop: from [pre], this comes out *)
let last : (int list, facts list) Hashtbl.t = Hashtbl.create 97
let proofs : (int list, proved list) Hashtbl.t = Hashtbl.create 97
let count = ref 0

(* [run j]: (the states after the body, (the result, the hint)) *)
let invariant { eager; retry; _ } path flags run seed entry =
  let widen id ds = List.fold_left (fun id d -> meet flags d (seed [] d) id) id ds in
  let rec lp n id =
    incr count;
    let r = run id in
    if covers id entry && covers id (fst r) then (Hashtbl.replace last path id; snd r)
    else if n = 0 then (Hashtbl.remove last path; snd (run [[]]))
    else lp (n - 1) (widen id (entry @ fst r)) in
  let groups () = List.fold_right (ins_g flags) entry [] in
  let cold () = let en = groups () in let r0 = run en in lp 12 (List.map (seed (fst r0)) en) in
  let again r = if (fst r).a_fs = [] || not retry then r else cold () in
  match entry, Hashtbl.find_opt last path with
  | [], _ -> let r = run [] in if covers [] (fst r) then snd r else lp 0 [[]]
  | _, Some (_ :: _ as j) when covers j entry ->
    let r = run j in
    if covers j (fst r) then again (snd r)
    else if eager then again (lp 12 (widen j (fst r)))
    else lp 12 (List.map (seed (fst r)) (groups ()))
  | _, Some (_ :: _ as j) when eager -> again (lp 12 (widen j entry))
  | _ -> cold ()

(* what was proved before, if it covers this *)
let reuse way path pre make =
  let old = Option.value (Hashtbl.find_opt proofs path) ~default:[] in
  let fits p = covers p.pre pre && (way.eager || covers pre p.pre) in
  match List.find_opt fits old with
  | Some p -> (p.res, p.hint)
  | None ->
    let (res, hint) = make () in
    if res.a_fs = [] then
      Hashtbl.replace proofs path ({ pre; res; hint } :: List.filteri (fun i _ -> i < 7) old);
    (res, hint)

(* everything an expression, or a statement, reads that a fact can be about *)
let rec reads e = match e with
  | EVar x -> [AV x]
  | ELen o | EIdx (o, _) -> [AL o]
  | EAdd (a, b) | ELt (a, b) | EAnd (a, b) | EArith (_, a, b) | EWrap (_, a, b) | EQuot (_, a, b) | EFits (_, a, b)
  | EBin (_, a, b) | EBits (_, a, b) | EShift (_, _, a, b) | EFl (_, a, b) -> reads a @ reads b
  | ENot a | ELin (_, _, a) | EMod (_, _, a) -> reads a
  | EIndex (o, i) -> AL o :: reads i
  | _ -> []
let rec uses s = match s with
  | SSeq (a, b) -> uses a @ uses b
  | SIf (c, a, b) -> reads c @ uses a @ uses b
  | SWhile (c, b) -> reads c @ uses b
  | SOwner (_, _, _, b) | SInputOr (_, b) -> uses b
  | SCallF (_, args, _, _, b) -> fmap (fun x -> reads (snd x)) args @ uses b
  | SRecur (args, _) -> fmap (fun x -> reads (snd x)) args
  | SAssign (_, e) | SStore (_, e) | SPtrLoad (_, e, _) -> reads e
  | SAlloc (_, o, e) | SAddr (_, o, e) | STruncate (o, e) -> AL o :: reads e
  | SWriteIdx (o, i, e) -> AL o :: reads i @ reads e
  | _ -> []

(* the numbers that the tests of a loop, and those inside it, compare with: `while (k < 10)` *)
let limits c b =
  let rec nums e = match e with
    | EConst z -> [z] | ENot a | ELin (_, _, a) | EMod (_, _, a) -> nums a
    | EAdd (a, b) | EWrap (_, a, b) -> nums a @ nums b | _ -> [] in
  let rec tests e = match e with
    | ELt (a, b) -> nums a @ nums b | EAnd (a, b) -> tests a @ tests b | ENot a -> tests a | _ -> [] in
  let rec within s = match s with
    | SSeq (a, b) -> within a @ within b
    | SIf (c, a, b) -> tests c @ within a @ within b
    | _ -> [] in
  let all = List.sort_uniq compare (tests c @ within b) in
  if List.length all <= 8 then all else List.filteri (fun i _ -> i < 8) (List.sort_uniq compare (tests c))

(* V98: `while (i * i <= n)`: the variables squared in the tests of a loop and those inside it, what
   else those tests compare, and how far the loop steps *)
let squared c b =
  let sq = ref [] and others = ref [] and steps = ref [Zbig.one] in
  let rec strip e = match e with EMod (_, _, a) -> strip a | _ -> e in
  let rec ex e = match e with
    | EWrap (AMul, a, b) | EArith (AMul, a, b) | EBin (AMul, a, b) ->
        (match strip a, strip b with EVar x, EVar y when x = y -> sq := x :: !sq | _ -> ex a; ex b)
    | EAdd (a, b) | ELt (a, b) | EAnd (a, b) | EArith (_, a, b) | EWrap (_, a, b) | EQuot (_, a, b) | EBin (_, a, b) -> ex a; ex b
    | ENot a | ELin (_, _, a) | EMod (_, _, a) -> ex a
    | EVar x -> others := AV x :: !others
    | ELen o -> others := AL o :: !others
    | _ -> () in
  let rec st s = match s with
    | SSeq (a, b) -> st a; st b
    | SIf (c, a, b) -> ex c; st a; st b
    | SWhile (_, b) -> st b
    | SAssign (_, e) -> (match strip e with
        | EWrap (AAdd, _, EConst z) | EArith (AAdd, _, EConst z) | EBin (AAdd, _, EConst z) | EAdd (_, EConst z) when Zbig.sign z > 0 && Zbig.compare z (Zbig.of_int 1000) < 0 -> steps := z :: !steps
        | _ -> ())
    | _ -> () in
  ex c; st b;
  (List.sort_uniq compare !sq, List.sort_uniq compare !others, List.sort_uniq compare !steps)

(* V102: `k = l; i = 0; while (i < n) { a[k] = ..; k++; i++; }`: how far each variable of the loop moves, when every assignment to it
   in the body adds the same number *)
let moves b =
  let t = Hashtbl.create 17 in
  let rec strip e = match e with EMod (_, _, a) -> strip a | _ -> e in
  let step x e = match strip e with
    | EWrap (AAdd, a, EConst z) | EArith (AAdd, a, EConst z) | EBin (AAdd, a, EConst z) | EAdd (a, EConst z) when strip a = EVar x -> Some z
    | EWrap (ASub, a, EConst z) | EArith (ASub, a, EConst z) | EBin (ASub, a, EConst z) when strip a = EVar x -> Some (Zbig.neg z)
    | _ -> None in
  let rec st s = match s with
    | SSeq (a, b) | SIf (_, a, b) -> st a; st b
    | SWhile (_, b) | SOwner (_, _, _, b) | SInputOr (_, b) -> st b
    | SAssign (x, e) -> Hashtbl.replace t x (match step x e, Hashtbl.find_opt t x with
        | Some z, None -> Some z | Some z, Some (Some y) when z = y -> Some z | _ -> None)
    | _ -> () in
  st b;
  List.filter (fun x -> Hashtbl.mem t x) (mods b) |> List.sort_uniq compare
  |> List.filter_map (fun x -> match Hashtbl.find t x with Some z when Zbig.sign z <> 0 -> Some (x, z) | _ -> None)

(* What is known before the loop about such a [p], said of [p - (q - q0)] for another one [q] that moves as far and starts at [q0]
   (`k + n <= 8` becomes `k - i + n <= 8`), and of [p - (q - q0) - (r - r0)], for two that share the way of p (a merge). *)
let together d ms b =
  let mv = moves b in
  if List.length mv < 2 || List.length mv > 8 then [] else
  let start = List.filter (fun (a, _) -> match a with AV x -> List.mem_assoc x mv | _ -> false) (solves d ms ms) in
  fmap (fun (p, zp) ->
    let about = List.filter (fun (_, (_, ts)) -> List.mem_assoc (AV p) ts && List.length ts <= 6) d in
    if about = [] || List.length about > 24 then [] else
    let off = List.filter_map (fun (a, l) -> match a with
      | AV q when q <> p -> let zq = List.assoc q mv in
        if zq = zp then Some (AV q, subl (atl a) l) else if zq = Zbig.neg zp then Some (AV q, subl l (atl a)) else None
      | _ -> None) start in
    let ways = List.map (fun (a, l) -> ([a], l)) off
      @ (if List.length off > 4 then [] else fmap (fun (a, l) -> List.filter_map (fun (b, m) -> if a < b then Some ([a; b], addl l m) else None) off) off) in
    fmap (fun (e, (z, ts)) -> fmap (fun (qs, l) ->
      if List.exists (fun q -> List.mem_assoc q ts) qs then [] else [(e, subl (z, ts) (scalel (List.assoc (AV p) ts) l))]) ways) about) mv

(* what the loop [s] has to know: about the variables in it, and those that the ones it changes are compared with *)
let own_facts ops s extra d =
  let own = Hashtbl.create 97 in
  let put a = Hashtbl.replace own a () in
  List.iter put extra; List.iter put (uses s); List.iter (fun x -> put (AV x)) (mods s);
  let changed = Hashtbl.create 97 in
  List.iter (fun x -> Hashtbl.replace changed (AV x) ()) (mods s);
  List.iter (fun o -> put (AL o); Hashtbl.replace changed (AL o) ()) (lost ops s);
  (* V92: what is known about contents is not put back after the loop, so all of it is kept *)
  List.iter (fun (_, (_, ts)) -> if List.exists (fun (a, _) -> is_c a) ts then List.iter (fun (a, _) -> put a) ts) d;
  let rec inside t a = Hashtbl.mem t a || (match a with AP (b, c) -> inside t b || inside t c | _ -> false) in
  List.iter (fun (_, (_, ts)) -> if List.exists (fun (a, _) -> inside changed a) ts then List.iter (fun (a, _) -> put a) ts) d;
  (* a size that is a product, `n * cols`, is of use only with what is known about `n` and `cols` *)
  let rec factors a = match a with AP (b, c) -> factors b; factors c | a -> put a in
  let mine = Hashtbl.copy own in
  List.iter (fun (e, (_, ts)) -> if e && List.exists (fun (a, _) -> inside mine a) ts then
    List.iter (fun (a, _) -> match a with AP _ -> factors a | _ -> ()) ts) d;
  let rec keep a = Hashtbl.mem own a || (match a with AP (b, c) -> keep b && keep c | _ -> false) in
  Quick.project keep d

(* [slim], testing only the constraints that the last call at the same place did not see *)
let seen : (int list, (con, unit) Hashtbl.t) Hashtbl.t = Hashtbl.create 97
let full = ref false
let slim path f = if !full then Fastcore.slim f else if List.length f <= 24 then f else begin
  let old = match Hashtbl.find_opt seen path with Some t -> t | None -> let t = Hashtbl.create 97 in Hashtbl.replace seen path t; t in
  let rec go f don = match f with
    | [] -> don
    | c :: r ->
      if not (fst c) && List.compare_length_with (snd (snd c)) 1 > 0 && not (Hashtbl.mem old c)
         && ent1 (List.rev_append r don) (snd c) then go r don else go r (c :: don) in
  let (a, b) = List.partition (fun c -> not (flat (snd c))) f in
  let out = go (a @ b) [] in
  List.iter (fun c -> Hashtbl.replace old c ()) out; List.rev out end

(* the states, and what the checker is to leave out here: what [slim] found implied, and nothing kept *)
let leave flags path h ds =
  let ins = List.map (drops (hd0 h)) ds in
  let outs = List.map (slim path) ins in
  let kept = Hashtbl.create 97 in
  List.iter (List.iter (fun c -> Hashtbl.replace kept c ())) outs;
  (norm flags outs, List.sort_uniq compare (fmap (List.filter (fun c -> not (Hashtbl.mem kept c))) ins))

(* V92: what to keep track of inside buffers: for each place a program reads, `b[k * i + m]`, the
   largest and smallest value there, the first, and with a variable [x] as the index the same up to
   [x] and the value at [x]. With [k > 1] (structs), also how many times [k] cells there are. *)
let tracked p =
  let rec split e = match e with
    | EMod (_, _, a) -> split a
    | ELin (k, m, a) when Zbig.sign m >= 0 && Zbig.compare m k < 0 && Zbig.compare k (Zbig.of_int 1000) < 0 -> (Zbig.to_int k, Zbig.to_int m, a)
    | _ -> (1, 0, e) in
  let rec var e = match e with EMod (_, _, a) -> var a | EVar x -> Some x | _ -> None in
  let rec ex e = match e with
    | EIndex (o, i) -> let (k, m, a) = split i in ((o, k, m), var a) :: ex i
    | EAdd (a, b) | ELt (a, b) | EAnd (a, b) | EArith (_, a, b) | EWrap (_, a, b) | EQuot (_, a, b) | EFits (_, a, b)
    | EBin (_, a, b) | EBits (_, a, b) | EShift (_, _, a, b) | EFl (_, a, b) -> ex a @ ex b
    | ENot a | ELin (_, _, a) | EMod (_, _, a) -> ex a
    | _ -> [] in
  let rec st s = match s with
    | SSeq (a, b) -> st a @ st b
    | SIf (c, a, b) -> ex c @ st a @ st b
    | SWhile (c, b) -> ex c @ st b
    | SOwner (_, _, _, b) | SInputOr (_, b) -> st b
    | SCallF (_, args, _, _, b) -> fmap (fun x -> ex (snd x)) args @ st b
    | SRecur (args, _) -> fmap (fun x -> ex (snd x)) args
    | SAssign (_, e) | SStore (_, e) | SPtrLoad (_, e, _) | SAlloc (_, _, e) | SAddr (_, _, e) | STruncate (_, e) -> ex e
    | SWriteIdx (_, i, e) -> ex i @ ex e
    | _ -> [] in
  let l = List.sort_uniq compare (st p) in
  let classes = List.sort_uniq compare (List.map fst l) in
  fmap (fun (o, k, m) -> let at x = [ZP (true, o, k, m, x); ZP (false, o, k, m, x); ZC (o, k, m, x)] in
         at None @ fmap (fun (c, x) -> if c = (o, k, m) && x <> None then at x else []) l) classes
  @ List.map (fun (o, k) -> ZQ (o, k)) (List.sort_uniq compare (fmap (fun (o, k, _) -> if k > 1 then [(o, k)] else []) classes))

let rec an way flags trk pt cx ops ln ds h path s : anr * hint =
  if Sys.time () > !deadline then raise Out_of_time;
  let an' = an way flags trk pt in
  let own o a = c_own0 a = o in
  let lose x d = dropc (c_dep x) (drops [AV x] d) in
  let conds ds c = List.map (fun d -> ev trk pt ln ops d 0 c) ds in
  let taken t rs = norm flags (fmap (fun r -> r.r_c t) rs) in
  match s with
  | SSeq (a, b) ->
    let (r1, ha) = an' cx ops ln ds (h1 h) (0 :: path) a in
    let (mid, cut) = leave flags path h r1.a_outs in
    let (r2, hb) = an' cx ops r1.a_ln mid (h2 h) (1 :: path) b in
    ({ a_fs = r1.a_fs @ r2.a_fs; a_outs = r2.a_outs; a_recs = r1.a_recs @ r2.a_recs; a_ln = r2.a_ln },
     HL (None, cut, hd0 h, ha, hb))
  | SIf (c, a, b) ->
    let rs = conds ds c in
    let (r1, ha) = an' cx ops ln (taken true rs) (h1 h) (0 :: path) a in
    let (r2, hb) = an' cx ops ln (taken false rs) (h2 h) (1 :: path) b in
    let (outs, cut) = leave flags path h (r1.a_outs @ r2.a_outs) in
    ({ a_fs = fmap (fun e -> e.r_f) rs @ r1.a_fs @ r2.a_fs; a_outs = outs; a_recs = r1.a_recs @ r2.a_recs; a_ln = ln },
     HL (None, cut, hd0 h, ha, hb))
  | SWhile (c, b) ->
    let ws = if cx = None then walks ds b else [] in
    let run j =
      let rs = conds (List.map (fun d -> stepped ws (tidy d)) j) c in
      let (r, hb) = an' cx ops ln (norm flags (List.map (stepped ws) (fmap (fun r -> r.r_c true) rs))) (h1 h) (0 :: path) b in
      let (back, cut2) = leave flags (1 :: path) (h2 h) r.a_outs in
      let (outs, cut) = leave flags path (if cx = None then HN else h) (List.map (closed trk ops) (fmap (fun r -> r.r_c false) rs)) in
      (back, ({ a_fs = fmap (fun e -> e.r_f) rs @ r.a_fs; a_outs = outs; a_recs = r.a_recs; a_ln = ln },
              HL (Some j, cut, hd0 h, hb, HL (None, cut2, hd0 (h2 h), HN, HN)))) in
    let ms = List.filter (notflag flags) (List.map (fun x -> AV x) (mods b) @ List.map (fun x -> AL x) (omods b))
    and bs = List.filter (notflag flags) (eatoms c) @ lens (batoms b) in
    (* a counter may end at a limit, or one past it *)
    let one = Zbig.one and ks = limits c b in
    let (sq, others, steps) = squared c b in
    let rooty d = if sq = [] then [] else
      let tops = List.sort_uniq compare (ks @ List.filter_map (topc d) others) in
      fmap (fun z -> if Zbig.sign z < 0 then [] else
        let r = Zbig.sqrt z in fmap (fun x -> List.filter (ent d) (List.map (fun k -> ge (constl (Zbig.add r k)) (atl (AV x))) steps)) sq) tops in
    let ends d = fmap (fun x -> match x with
      | AV _ -> List.filter (ent d) (fmap (fun z -> [ge (constl z) (atl x); ge (constl (Zbig.add z one)) (atl x);
                                                     ge (atl x) (constl z); ge (atl x) (constl (Zbig.sub z one))]) ks)
      | _ -> []) ms in
    (* how what is stored compares with the variables, the lengths and the limits, and the variables with it *)
    let ys = if trk = [] then [] else List.sort_uniq compare (bs @ (if List.length ms <= 12 then ms else [])) in
    let news d = if trk = [] then [] else
      let read = List.sort_uniq compare (List.filter_map (fun a -> match a with AL o -> Some o | _ -> None) (uses b)) in
      let mine = List.filter (fun a -> memn (c_own0 a) ops && (List.mem (c_own0 a) read || List.exists (fun x -> c_dep x a) (mods b))) trk in
      List.filter (ent d) (fmap (fun a -> match a with
        | ZP (u, _, _, _, x) ->
          fmap (fun y -> let y = atl y in if u then [ge y (atl a); ge (addl y (constl (Zbig.neg one))) (atl a)] else [ge (atl a) y; ge (atl a) (addl y (constl one))]) ys
          @ fmap (fun z -> if u then [ge (constl z) (atl a); ge (constl (Zbig.sub z one)) (atl a)] else [ge (atl a) (constl z); ge (atl a) (constl (Zbig.add z one))]) (Zbig.zero :: one :: ks)
          @ (if x <> None || List.length ms > 16 then [] else
             List.filter_map (fun m -> match m with AV _ -> Some (if u then ge (atl a) (atl m) else ge (atl m) (atl a)) | _ -> None) ms)
        | _ -> []) mine) in
    let seed o d = seeds d o ms bs @ ends d @ rooty d @ news d @ List.filter (ent d) (together d ms b) in
    if cx <> None || ds = [] then invariant way path flags run seed ds else
    let pre = norm flags (List.map (own_facts ops s (reads c)) ds) in
    let (r, hint) = reuse way path pre (fun () -> invariant way path flags run seed pre) in
    ({ r with a_outs = norm flags (framed cx ops hint s ds r.a_outs); a_ln = ln }, hint)
  | SInputOr (x, b) ->
    let (r, hb) = an' cx ops ln ds (h1 h) (0 :: path) b in
    ({ r with a_outs = norm flags (List.map (lose x) ds @ r.a_outs); a_ln = ln }, HS (hd0 h, hb, h2 h))
  | SOwner (o, _, _, b) ->
    let opened d = add0 (eqc (atl (AL o)) (constl Zbig.zero)) (drops [AL o] (change trk (own o) open_how d)) in
    let (r, hb) = an' cx (o :: ops) ln (List.map opened ds) (h1 h) (0 :: path) b in
    ({ r with a_fs = (if memn o ops then [{ f_kind = 6; f_own = o; f_line = ln }] else []) @ r.a_fs;
              a_outs = List.map (fun d -> dropc (fun a -> is_c a && own o a) (drops [AL o] d)) r.a_outs }, HS (hd0 h, hb, h2 h))
  | SCallF (fr, args, res, dst, b) ->
    let es = List.map (enter trk pt ln ops args) ds in
    let ms = List.map (fun x -> AV (fst x)) args and bs = batoms b in
    (* V98: what holds of the result at every end of the body, given it of the calls inside: start
       from all of them, drop what an end does not show, and take back what every end shows after all *)
    let rec try_with n all q =
      let cx' = Some (((fr, res), b), (ops, q)) in
      let run j = let (r, hb) = an' cx' ops ln (List.map tidy j) (h1 h) (0 :: path) b in
        (r.a_recs, (r, HL (Some j, [], hd0 h, hb, HL (Some [q], [], [], HN, HN)))) in
      let (r, hint) = invariant way path flags run (fun o d -> seeds d o ms bs) (List.map snd es) in
      let shown = List.filter (fun c -> r.a_outs <> [] && List.for_all (fun d -> ent d c) r.a_outs) in
      if List.for_all (fun c -> List.mem c (shown q)) q && (n = 0 || r.a_fs = [] || List.length (shown all) = List.length q) then (q, r, hint)
      else if n = 0 then try_with 0 [] [] else if n <= 3 then try_with (n - 1) q (shown q) else try_with (n - 1) all (shown all) in
    let guesses = if not (List.mem res (mods b)) then [] else
      let x = atl (AV res) in
      let num z = constl (Zbig.of_int z) in
      let lens = List.sort_uniq compare (List.filter_map (fun a -> match a with AL o when memn o ops -> Some (atl a) | _ -> None) (uses b @ bs)) in
      [ge x (num 1); ge x (num 0); ge x (num (-1)); ge (num 1) x; ge (constl int_max32) x]
      @ fmap (fun l -> [ge (addl l (num (-1))) x; ge l x]) lens in
    let (q, r, hint) = try_with 7 guesses guesses in
    let gone d = dropc (call_gone ops fr (List.map fst args) dst b) (drops (call_drop ops fr (List.map fst args) dst b) d) in
    ({ a_fs = fmap fst es @ (if reopens ops b then [{ f_kind = 5; f_own = 0; f_line = ln }] else []) @ r.a_fs;
       a_outs = List.map (fun d -> returned res dst q (gone d)) ds; a_recs = []; a_ln = ln }, hint)
  | _ -> (Fastcore.an flags trk pt cx ops ln ds h s, h)

(* (what could not be shown, the hint for the checker); [None]: out of time *)
let search way pt (flags, trk) p until =
  full := way.full; Hashtbl.reset last; Hashtbl.reset proofs; Hashtbl.reset seen; count := 0; deadline := until;
  match an way flags trk pt None [] Zbig.zero [[]] (hints p) [] p with
  | (r, hint) -> Some (r.a_fs, hint)
  | exception Out_of_time -> None
