(* Untrusted: a faster version of the proved [refute] of Bounds.v, for the search (search.ml) only.
   Fourier-Motzkin elimination over the integers; constraints are found by their terms. *)
module Z = Zbig
let ids : (Tscore.atom, int) Hashtbl.t = Hashtbl.create 997
let names : (int, Tscore.atom) Hashtbl.t = Hashtbl.create 997
let id a = match Hashtbl.find_opt ids a with Some i -> i | None -> let i = Hashtbl.length ids in Hashtbl.add ids a i; Hashtbl.add names i a; i
exception Refuted
let rec merge ka kb a b = match a, b with       (* ka * a + kb * b *)
  | [], _ -> if Z.equal kb Z.one then b else List.map (fun (x, c) -> (x, Z.mul kb c)) b
  | _, [] -> if Z.equal ka Z.one then a else List.map (fun (x, c) -> (x, Z.mul ka c)) a
  | (x, c) :: a', (y, d) :: b' ->
    if x < y then (x, Z.mul ka c) :: merge ka kb a' b
    else if (y : int) < x then (y, Z.mul kb d) :: merge ka kb a b'
    else let e = Z.add (Z.mul ka c) (Z.mul kb d) in
      if Z.sign e = 0 then merge ka kb a' b' else (x, e) :: merge ka kb a' b'
let neg = List.map (fun (x, c) -> (x, Z.neg c))
let limit = 400
type st = { mutable eqs : ((int * Z.t) list * Z.t) list; tab : ((int * Z.t) list, Z.t) Hashtbl.t }
let gcd ts = List.fold_left (fun g (_, c) -> Z.gcd g c) Z.zero ts
let div g ts = if Z.equal g Z.one then ts else List.map (fun (x, c) -> (x, Z.div c g)) ts
let add_eq st ts k = match ts with
  | [] -> if Z.sign k <> 0 then raise Refuted
  | _ -> let g = gcd ts in
    if Z.sign (Z.rem k g) <> 0 then raise Refuted;
    st.eqs <- (div g ts, Z.div k g) :: st.eqs
let add_ge st ts k = match ts with                (* 0 <= k + ts *)
  | [] -> if Z.sign k < 0 then raise Refuted
  | _ -> let g = gcd ts in
    let ts = div g ts and k = if Z.equal g Z.one then k else Z.fdiv k g in
    let better = match Hashtbl.find_opt st.tab ts with Some k0 -> Z.lt k k0 | None -> true in
    if better then
      match Hashtbl.find_opt st.tab (neg ts) with
      | Some k1 when Z.sign (Z.add k k1) < 0 -> raise Refuted
      | Some k1 when Z.sign (Z.add k k1) = 0 -> Hashtbl.remove st.tab ts; Hashtbl.remove st.tab (neg ts); st.eqs <- (ts, k) :: st.eqs
      | _ -> Hashtbl.replace st.tab ts k
let conv ts = List.sort (fun (a, _) (b, _) -> compare (a : int) b) (List.map (fun (a, c) -> (id a, c)) ts)
let refute_conv rounds f =
  let st = { eqs = []; tab = Hashtbl.create 97 } in
  let rec go n =
    if n = 0 then false else
    match st.eqs with
    | (ts, k) :: rest ->
      st.eqs <- rest;
      let (x, c) = match List.find_opt (fun (_, c) -> Z.equal (Z.abs c) Z.one) ts with Some p -> p | None -> List.hd ts in
      let sub ts' k' put = match List.assoc_opt x ts' with None -> put ts' k' | Some d ->
        let m = Z.abs c and q = if Z.sign c > 0 then Z.neg d else d in
        put (merge m q ts' ts) (Z.add (Z.mul m k') (Z.mul q k)) in
      let es = st.eqs in st.eqs <- [];
      List.iter (fun (t, k) -> sub t k (add_eq st)) es;
      let hit = Hashtbl.fold (fun t k l -> if List.mem_assoc x t then (t, k) :: l else l) st.tab [] in
      List.iter (fun (t, _) -> Hashtbl.remove st.tab t) hit;
      List.iter (fun (t, k) -> sub t k (add_ge st)) hit;
      go (n - 1)
    | [] ->
      if Hashtbl.length st.tab = 0 then false else begin
        let cnt : (int, int ref * int ref) Hashtbl.t = Hashtbl.create 97 in
        Hashtbl.iter (fun ts _ -> List.iter (fun (x, c) ->
          let (p, m) = match Hashtbl.find_opt cnt x with Some v -> v | None -> let v = (ref 0, ref 0) in Hashtbl.add cnt x v; v in
          if Z.sign c > 0 then incr p else incr m) ts) st.tab;
        let free = ref [] and best = ref (-1) and bc = ref max_int in
        Hashtbl.iter (fun x (p, m) -> let c = !p * !m - !p - !m in
          if !p = 0 || !m = 0 then free := x :: !free else if c < !bc || (c = !bc && x < !best) then (best := x; bc := c)) cnt;
        if !free <> [] then begin
          let l = !free in
          let hit = Hashtbl.fold (fun t _ a -> if List.exists (fun (x, _) -> List.mem x l) t then t :: a else a) st.tab [] in
          List.iter (Hashtbl.remove st.tab) hit; go (n - 1)
        end else begin
          let x = !best in
          let ps, ns = Hashtbl.fold (fun t k (p, m) -> match List.assoc_opt x t with
            | None -> (p, m) | Some c -> if Z.sign c > 0 then ((t, k, c) :: p, m) else (p, (t, k, Z.neg c) :: m)) st.tab ([], []) in
          List.iter (fun (t, _, _) -> Hashtbl.remove st.tab t) ps; List.iter (fun (t, _, _) -> Hashtbl.remove st.tab t) ns;
          begin
            List.iter (fun (t1, k1, c1) -> List.iter (fun (t2, k2, c2) -> if Hashtbl.length st.tab < limit then
              let g = Z.gcd c1 c2 in let a = Z.div c2 g and b = Z.div c1 g in
              add_ge st (merge a b t1 t2) (Z.add (Z.mul a k1) (Z.mul b k2))) ns) ps;
            go (n - 1) end end end in
  try
    List.iter (fun (e, ts, k) -> if e then add_eq st ts k else add_ge st ts k) f;
    go rounds
  with Refuted -> true
let refute rounds (f : Tscore.facts) = refute_conv rounds (List.map (fun (e, (k, ts)) -> (e, conv ts, k)) f)

(* [ent1], with the facts of the last few lists kept in tables *)
type idx = { src : Tscore.facts; cons : (bool * (int * Z.t) list * Z.t) array; low : ((int * Z.t) list, Z.t) Hashtbl.t;
             at : (int, int list) Hashtbl.t; memo : ((int * Z.t) list * Z.t, bool) Hashtbl.t }
let ring : idx option array = Array.make 8 None
let next = ref 0
let index f =
  let rec look i = if i = 8 then None else match ring.(i) with Some x when x.src == f -> Some x | _ -> look (i + 1) in
  match look 0 with Some x -> x | None ->
    let cons = Array.of_list (List.map (fun (e, (k, ts)) -> (e, conv ts, k)) f) in
    let low = Hashtbl.create 509 and at = Hashtbl.create 251 in
    let put ts k = match Hashtbl.find_opt low ts with Some k0 when Z.leq k0 k -> () | _ -> Hashtbl.replace low ts k in
    Array.iteri (fun i (e, ts, k) -> put ts k; if e then put (neg ts) (Z.neg k);
      List.iter (fun (x, _) -> Hashtbl.replace at x (i :: (try Hashtbl.find at x with Not_found -> []))) ts) cons;
    let x = { src = f; cons; low; at; memo = Hashtbl.create 64 } in
    ring.(!next) <- Some x; next := (!next + 1) land 7; x
let ent_idx ?(but = -1) x ts k =
  let got = Array.make (Array.length x.cons) false and seen = Hashtbl.create 97 and out = ref [] in
  if but >= 0 then got.(but) <- true;
  let rec visit = function [] -> () | a :: r ->
    if Hashtbl.mem seen a then visit r else begin
      Hashtbl.add seen a ();
      visit (List.fold_left (fun l i -> if got.(i) then l else begin got.(i) <- true; let (_, t, _) as c = x.cons.(i) in out := c :: !out;
               List.fold_left (fun l (y, _) -> if Hashtbl.mem seen y then l else y :: l) l t end) r (try Hashtbl.find x.at a with Not_found -> [])) end in
  visit (List.map fst ts);
  refute_conv 60 ((false, neg ts, Z.sub (Z.neg k) Z.one) :: !out)
let ent1 (f : Tscore.facts) ((k, ts) : Tscore.lexp) =
  if ts = [] then Z.sign k >= 0 else
  let x = index f in let ts = conv ts in
  match Hashtbl.find_opt x.low ts with Some k0 when Z.leq k0 k -> true | _ ->
  match Hashtbl.find_opt x.memo (ts, k) with Some b -> b | None ->
    let b = ent_idx x ts k in Hashtbl.replace x.memo (ts, k) b; b

(* what [f] says about the atoms that [keep] holds for: equalities are used up first, then the atom
   that costs least; one that would make many new facts is given up, and its facts are lost *)
let project keep (f : Tscore.facts) : Tscore.facts =
  let k = Hashtbl.create 97 in
  let keep x = match Hashtbl.find_opt k x with Some b -> b | None -> let b = keep (Hashtbl.find names x) in Hashtbl.replace k x b; b in
  let st = { eqs = []; tab = Hashtbl.create 97 } and out = ref [] in
  let rec eqs () = match st.eqs with
    | [] -> ()
    | (ts, c0) :: rest ->
      st.eqs <- rest;
      let gone = List.filter (fun (x, _) -> not (keep x)) ts in
      (match (match List.find_opt (fun (_, c) -> Z.equal (Z.abs c) Z.one) gone with Some p -> Some p | None -> (match gone with p :: _ -> Some p | [] -> None)) with
       | None -> out := (ts, c0) :: !out
       | Some (x, c) ->
         let sub ts' k' put = match List.assoc_opt x ts' with None -> put ts' k' | Some d ->
           let m = Z.abs c and q = if Z.sign c > 0 then Z.neg d else d in
           put (merge m q ts' ts) (Z.add (Z.mul m k') (Z.mul q c0)) in
         let es = st.eqs @ !out in st.eqs <- []; out := [];
         List.iter (fun (t, k) -> sub t k (add_eq st)) es;
         let hit = Hashtbl.fold (fun t k l -> if List.mem_assoc x t then (t, k) :: l else l) st.tab [] in
         List.iter (fun (t, _) -> Hashtbl.remove st.tab t) hit;
         List.iter (fun (t, k) -> sub t k (add_ge st)) hit);
      eqs () in
  let rec ineqs () =
    eqs ();
    let cnt = Hashtbl.create 97 in
    Hashtbl.iter (fun ts _ -> List.iter (fun (x, c) -> if not (keep x) then begin
      let (p, m) = try Hashtbl.find cnt x with Not_found -> (0, 0) in
      Hashtbl.replace cnt x (if Z.sign c > 0 then (p + 1, m) else (p, m + 1)) end) ts) st.tab;
    let best = Hashtbl.fold (fun x (p, m) b -> let c = p * m - p - m in match b with Some (c0, y, _) when c0 < c || (c0 = c && y < x) -> b | _ -> Some (c, x, p * m)) cnt None in
    match best with None -> () | Some (_, x, made) ->
      let ps, ns = Hashtbl.fold (fun t k (p, m) -> match List.assoc_opt x t with
        | None -> (p, m) | Some c -> if Z.sign c > 0 then ((t, k, c) :: p, m) else (p, (t, k, Z.neg c) :: m)) st.tab ([], []) in
      List.iter (fun (t, _, _) -> Hashtbl.remove st.tab t) (ps @ ns);
      if made <= 12 then
        List.iter (fun (t1, k1, c1) -> List.iter (fun (t2, k2, c2) ->
          let g = Z.gcd c1 c2 in let a = Z.div c2 g and b = Z.div c1 g in
          let t = merge a b t1 t2 in if List.length t <= 4 then add_ge st t (Z.add (Z.mul a k1) (Z.mul b k2))) ns) ps;
      ineqs () in
  let back ts = List.sort (fun (a, _) (b, _) -> compare (a : Tscore.atom) b) (List.map (fun (x, c) -> (Hashtbl.find names x, c)) ts) in     (* the checker's order *)
  try
    List.iter (fun (e, (k, ts)) -> if e then add_eq st (conv ts) k else add_ge st (conv ts) k) f;
    ineqs ();
    List.map (fun (t, k) -> (true, (k, back t))) !out @ Hashtbl.fold (fun t k l -> (false, (k, back t)) :: l) st.tab []
  with Refuted -> f
