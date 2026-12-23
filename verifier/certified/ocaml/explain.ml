(* explain: why the Coq checker rejected a file, with the source line.

   NOT trusted, and not needed for soundness: check_file (extracted from Coq) decides.
   When it says no, this module runs the same extracted checker functions on smaller
   pieces (one function, one statement, one sub-expression) to find the first piece
   that fails, and names the rule in words. Every test below calls the Coq function
   that check_file uses, so an explanation cannot be about a rule the checker does not
   have; if no piece is found, the message says so. *)
open Tscore

(* the source line of a statement, from the parser's (@ LINE item) tags *)
let line_of : (item -> int) ref = ref (fun _ -> 0)

exception Found of int * string

let sp = Printf.sprintf
let nm x = if String.length x > 5 && String.sub x 0 5 = "this." then String.sub x 5 (String.length x - 5) else x
let tn t = cty t
(* "a long long", "an int", "an unsigned" *)
let an t = let n = tn t in (match n.[0] with 'a' | 'e' | 'i' | 'o' | 'u' -> "an " | _ -> "a ") ^ n
let numeric = function Some t -> is_num_t t | None -> false
let found l m = raise (Found (l, m))

let children = function
  | XLt (a, b) | XLe (a, b) | XGt (a, b) | XGe (a, b) | XEq (a, b) | XNe (a, b) | XAnd (a, b) | XOr (a, b)
  | XArith (_, a, b) | XDiv (_, a, b) | XFits (_, a, b) | XBit (_, a, b) -> [a; b]
  | XNot a | XLtSize (a, _) | XIndex (_, a) | XIndexF (_, a, _) | XLtSizeof (a, _) | XGet a | XCast (_, a) | XUn (_, a) -> [a]
  | XCall (_, _, args) -> args
  | XCond (_, c, a, b) -> [c; a; b]
  | _ -> []

let kind_of_tag = function
  | Some (TPtr _) -> "a pointer" | Some (TOwn (KBuffer, _)) -> "a buffer" | Some (TOwn (KRegion, _)) -> "a region"
  | Some (TStr s) -> "an object of struct " ^ s | Some (TLit _) -> "a string literal array"
  | Some TLoop -> "a loop counter" | Some (TVar t) -> "a " ^ tn t | Some (TFin _) -> "a range fact"
  | Some (TView _) -> "a string_view" | Some (TPool _) -> "a pool" | Some (TRec _) -> "a record" | Some (TText _) -> "a text value"
  | None -> "not declared here"

let null_hint p = sp "`%s` may be null here: put the use inside `if (%s != nullptr) { ... }`" (nm p) (nm p)

(* why a call cannot stay inside an expression *)
let call_msg fs gname =
  if reach2 fs gname gname then
    sp "`%s` calls itself, so it cannot be called inside an expression here. A recursive call can stay in an expression only when the functions of its recursion take values and pointers only and write nothing but their own variables (no reference parameter, no `p->f = ...`, no buffer write, no other call as a statement), so the call cannot change what the rest of the expression reads. Outside its recursion, only functions with by-value scalar parameters, a number result, no while loop, no ordinary C++ statements and no recursion can be called inside an expression. Call it as its own statement (`int x = %s(...);`)" gname gname
  else
    sp "`%s` cannot be called inside an expression: only functions with by-value scalar parameters, a number result, no while loop, no ordinary C++ statements and no recursion. Call it as its own statement (`int x = %s(...);`)" gname gname

(* the innermost sub-expression that has no type, and why *)
let rec why_expr ss fs g e =
  let ty = ty ss fs g in
  match e with
  | XCall (_, gname, _) when pure_fn ss fs gname = None ->
      call_msg fs gname
  | _ ->
  match List.find_opt (fun c -> ty c = None) (children e) with
  | Some c -> why_expr ss fs g c
  | None ->
    let txt = pc e in
    let bin a b what =
      match ty a, ty b with
      | Some ta, Some tb when not (is_num_t ta && is_num_t tb) ->
          sp "`%s`: %s needs numbers, and `%s` is %s (a bool is not a number)" txt what
            (pc (if is_num_t ta then b else a)) (an (if is_num_t ta then tb else ta))
      | Some ta, Some tb ->
          let c = common_t ta tb in
          let culprit = if not (opnd_ok ta a c) then Some (a, ta) else if not (opnd_ok tb b c) then Some (b, tb) else None in
          (match culprit with
           | Some (x, tx) when small_t tx ->
               sp "`%s`: C++ does this at type %s; `%s` (%s) is first promoted to int, and the subset asks for the conversion from that int to be written: static_cast<%s>(%s)"
                 txt (tn c) (pc x) (an tx) (tn c) (pc x)
           | Some (x, tx) ->
               sp "`%s`: C++ does this at type %s and converts `%s` (%s) to it, which can change its value%s. Write a cast, e.g. static_cast<%s>(%s), or change a type"
                 txt (tn c) (pc x) (an tx)
                 (if (c = TyU32 || c = TyU64) && not (unsig_like tx) then " (a negative value becomes a huge unsigned one)" else "")
                 (tn (if c = TyU32 || c = TyU64 then (if tx = TyInt || tx = TyChar then TyI64 else c) else c)) (pc x)
           | None -> sp "`%s` does not type" txt)
      | _ -> sp "`%s` does not type" txt in
    match e with
    | XVar x ->
        (match lookup_tag g x with
         | None -> sp "`%s` is not a variable of the TopStack code here (not declared yet, or out of scope)" (nm x)
         | t -> sp "`%s` is %s, not a value" (nm x) (kind_of_tag t))
    | XNum _ -> sp "the literal %s does not fit in an int (write it with a suffix: ll, u or ull)" txt
    | XNumT _ -> sp "the literal %s does not fit its type" txt
    | XChr _ -> "only printable characters other than ' and \\ can be char literals"
    | XLt (a, b) | XLe (a, b) | XGt (a, b) | XGe (a, b) | XEq (a, b) | XNe (a, b) -> bin a b "a comparison"
    | XArith (_, a, b) -> bin a b "arithmetic"
    | XAnd (_, b) | XOr (_, b) when sx_calls b ->
        sp "`%s`: a call on the right of && or || runs only sometimes. Call it first, into a variable, and test the variable" txt
    | XDiv (_, a, d) ->
        (match lit_val d with
         | None -> bin a d "division"      (* V67: the bounds prover decides *)
         | Some z when Zbig.equal z Zbig.zero || Zbig.equal z Zbig.minus_one -> sp "`%s`: division by 0 or -1 is not allowed" txt
         | Some _ -> bin a d "division")
    | XDeref p | XArrow (p, _) ->
        (match ptr_tag g p with
         | None -> sp "`%s` is not a pointer here (%s)" (nm p) (kind_of_tag (lookup_tag g p))
         | Some ((false, _), _) -> null_hint p
         | Some ((true, _), t) ->
             (match e with
              | XArrow (_, f) -> sp "`%s` has no scalar field `%s` (%s)" (tn t) f txt
              | _ -> sp "`*%s` points to a %s, not a value" (nm p) (tn t)))
    | XIndex (b, i) ->
        if not (numeric (ty i)) then
          (match ty i with
           | Some ti when is_flt_t ti -> sp "`%s`: the index `%s` is %s: an index must be an integer" txt (pc i) (an ti)
           | _ -> sp "`%s`: the index `%s` is not a number" txt (pc i))
        else sp "`%s` is %s, not a buffer or string literal" (nm b) (kind_of_tag (lookup_tag g b))
    | XIndexF (b, i, f) ->
        (match buf_ty g b with
         | None -> sp "`%s` is %s, not a buffer" (nm b) (kind_of_tag (lookup_tag g b))
         | Some t -> if not (numeric (ty i)) then sp "`%s`: the index `%s` is not a number" txt (pc i)
                     else sp "elements of `%s` (%s) have no scalar field `%s`" (nm b) (tn t) f)
    | XCall (_, gname, args) ->
        (match pure_fn ss fs gname with
         | None -> call_msg fs gname
         | Some (pts, _) ->
             if List.length pts <> List.length args then sp "`%s` takes %d arguments" gname (List.length pts)
             else
               (match List.find_opt (fun (pt, a) -> match ty a with Some ta -> not (conv_ok ta a pt) | None -> true) (List.combine pts args) with
                | Some (pt, a) -> why_conv ss fs g pt a (sp "this argument of `%s`" gname)
                | None -> sp "`%s` does not type" txt))
    | XFlt (_, t) -> sp "the float literal `%s`: write digits, a point and digits, with an optional exponent and f (1.5, 2.0e3, 0.5f)" t
    | XBit ((SShl | SShr), a, b) when numeric (ty a) && numeric (ty b) ->
        let w = Zbig.to_int (t_bits (prom_t (match ty a with Some t -> t | None -> TyInt))) in
        sp "`%s`: a shift count must be a literal from 0 to %d, or `(k & %d)`: C++ leaves other counts undefined" txt (w - 1) (w - 1)
    | XBit (_, a, b) ->
        let bad = if numeric (ty a) then b else a in
        sp "`%s`: bitwise operations need integers, and `%s` is %s" txt (pc bad)
          (match ty bad with Some t -> an t | None -> "not a value")
    | XUn (neg, a) -> sp "`%s`: %s needs %s, and `%s` is %s" txt (if neg then "unary minus" else "~")
                        (if neg then "a number" else "an integer") (pc a) (match ty a with Some t -> an t | None -> "not a value")
    | XCast (t, XVar x) when (match ty (XVar x) with Some ta -> is_flt_t ta | None -> false) && is_num_t t
                             && (match lookup_tag g (x ^ "%fin") with Some (TFin _) -> true | _ -> false) ->
        (match lookup_tag g (x ^ "%fin") with
         | Some (TFin (lo, hi)) ->
             sp "`%s`: the test around it lets `%s` be from %s up to %s, and %s cannot hold all of that: use bounds within its range" txt (nm x)
               (Zbig.to_string lo) (Zbig.to_string hi) (an t)
         | _ -> txt)
    | XCast (t, a) when (match ty a with Some ta -> is_flt_t ta | None -> false) && is_num_t t ->
        sp "`%s`: converting a float or double to an integer is undefined in C++ when the value does not fit. Do it on a variable, inside `if (x >= LO && x < HI) { ... }` with integer bounds that %s holds (e.g. `x >= 0 && x < 100`), and with nothing in the branch changing x" txt (an t)
    | XCast (t, a) ->
        if t = TyChar || t = TyBool then sp "`%s`: casts to char or bool are not in the subset" txt
        else sp "`%s`: only numbers can be cast, and `%s` is not one" txt (pc a)
    | XSize b | XLtSize (_, b) -> sp "`%s` is %s, not a buffer" (nm b) (kind_of_tag (lookup_tag g b))
    | XLtSizeof (_, s) | XSizeof s -> sp "`%s` is not a string literal array" (nm s)
    | XNotNull p -> sp "`%s` is not a pointer" (nm p)
    | XNotNullF (p, f) -> sp "`%s->%s` is not a pointer field of a pointer known to be non-null here" (nm p) f
    | XCond (_, _, a, b) when ty a <> ty b ->
        sp "`%s`: both values of a conditional need the same type (here %s and %s): cast one" txt
          (match ty a with Some t -> an t | None -> "not a value") (match ty b with Some t -> an t | None -> "not a value")
    | XCond _ -> sp "`%s`: a conditional (?:) may only be where its statement always evaluates it: not on the right of && or ||, and not in a loop condition (compute it into a variable first)" txt
    | _ -> sp "`%s` is not in the subset here" txt

and unsig_like t = t = TyU32 || t = TyU64

(* initializing or assigning a [t] from [e] *)
and why_conv ss fs g t e what =
  match e with
  | XSizeof _ -> sp "%s: sizeof(...) can only initialize an int" what
  | _ ->
    match ty ss fs g e with
    | None -> why_expr ss fs g e
    | Some te ->
        if t = TyBool then sp "%s is a bool and needs a condition; `%s` is a %s (write e.g. `%s != 0`)" what (pc e) (tn te) (pc e)
        else if is_flt_t te && t = TyF32 then sp "%s is a float, and `%s` is a double: write static_cast<float>(%s), or a float literal (0.5f)" what (pc e) (pc e)
        else if is_flt_t te then sp "%s is %s, and `%s` is a %s: a float becomes an integer only through a guarded static_cast (inside `if (x >= LO && x < HI)`)" what (an t) (pc e) (tn te)
        else if t = TyChar then sp "%s is a char: only char values go there (char literals, chars from strings or char buffers); `%s` is a %s" what (pc e) (tn te)
        else if not (is_arith_t te) then sp "%s is a %s, and `%s` is a bool: no implicit bool-to-number conversion" what (tn t) (pc e)
        else sp "%s is a %s, and `%s` is a %s: this conversion can change the value. Write static_cast<%s>(%s) if that is what you mean"
               what (tn t) (pc e) (tn te) (tn t) (pc e)

let narrowed g = function
  | XNotNull p -> (match ptr_tag g p with Some ((_, ro), t) -> (p, TPtr (true, ro, t)) :: g | None -> g)
  | _ -> g

(* the facts an if gives its then-branch (as chk_item in Surface.v) *)
let pos_guard g c t =
  match c with
  | XGt (XVar y, XNum z) | XAnd (XGt (XVar y, XNum z), _) when Zbig.equal z Zbig.zero ->
      if (is_int g y || (match var_ty g y with Some yt -> is_num_t yt | None -> false))
         && not (has_dot y) && not (List.exists (writes y) t) then [(y ^ "%pos", TFin (Zbig.one, Zbig.zero))]
      else []
  | _ -> []
let fin_guard g c t = pos_guard g c t @
  match c with
  | XAnd (XGe (XVar x, l), XLt (XVar x', h)) | XAnd (XAnd (XGe (XVar x, l), XLt (XVar x', h)), _) ->
      (match var_ty g x, bound_val l, bound_val h with
       | Some ft, Some lo, Some hi when x = x' && is_flt_t ft && flt_exact lo && flt_exact hi && not (has_dot x)
                                        && not (List.exists (writes x) t) -> [(x ^ "%fin", TFin (lo, hi))]
       | _ -> [])
  | _ -> []

let ptr_kind = function TyStruct s -> s ^ "*" | t -> tn t ^ "*"

let why_init ss fs g t es what =
  match t with
  | TyStruct s ->
      if not (elem_ok ss t) then sp "%s: %s cannot live in TopStack memory (only plain structs: scalar, pointer, link and plain-struct fields, no constructor or methods)" what s
      else
        let ls = lvs ss t in
        if List.length ls <> List.length es then sp "%s: %s has %d fields, and %d values are given" what s (List.length ls) (List.length es)
        else
          (match List.find_opt (fun ((_, lf), e) -> not (leaf_ok ss fs g lf e)) (List.combine ls es) with
           | Some ((f, LS ft), e) -> why_conv ss fs g ft e (sp "field `%s`" f)
           | Some ((f, LP pt), e) -> sp "field `%s` is a %s: give nullptr or a pointer of that type, not `%s`" f (ptr_kind pt) (pc e)
           | Some ((f, LL (_, _, pt)), e) -> sp "link field `%s` points to %s: give nullptr or a pointer of that type, not `%s`" f (tn pt) (pc e)
           | None -> sp "%s does not check" what)
  | _ -> (match es with [e] -> why_conv ss fs g t e what | _ -> sp "%s: one value expected" what)

let nofail_msg what = sp "%s is not allowed in a void or value function: it can return early, and these functions cannot report failure. Do it in a root or a bool helper" what

let why_args ss fs g fname ps args =
  if List.length ps <> List.length args then sp "`%s` takes %d arguments, %d given" fname (List.length ps) (List.length args)
  else
    match List.find_opt (fun (p, a) -> not (arg_ok ss fs g p a)) (List.combine ps args) with
    | Some (PVal (t, x), AExp e) -> why_conv ss fs g t e (sp "parameter `%s` of `%s`" x fname)
    | Some (PRef (t, x), _) -> sp "parameter `%s` of `%s` is a %s&: pass a variable of exactly that type" x fname (tn t)
    | Some (PPtr (t, x), AExp (XArrow (q, f))) ->
        sp "parameter `%s` of `%s` is a %s: `%s->%s` can be passed only when `%s` is known to be non-null here and `%s` is a pointer field of that type" x fname (ptr_kind t) (nm q) f (nm q) f
    | Some (PPtr (t, x), _) -> sp "parameter `%s` of `%s` is a %s: pass a pointer of that type or nullptr" x fname (ptr_kind t)
    | Some (PBuf (t, x), _) -> sp "parameter `%s` of `%s` is a GrowBuf<%s>&: pass a buffer with that element type" x fname (tn t)
    | Some (PStruct (s, x), _) -> sp "parameter `%s` of `%s` is a %s&: pass an object of that struct" x fname s
    | Some (_, _) -> sp "an argument of `%s` has the wrong form" fname
    | None -> sp "the arguments of `%s` do not check" fname

let callee_name = function CFree g -> g | CMeth (s, r, m) -> if r = "this" then m else sp "%s.%s (%s::%s)" (nm r) m s m

(* the first statement of a block that fails, recursively *)
let rec block ss fs nofail g items fin =
  match items with
  | [] -> if not (fin g) then raise Not_found
  | it :: rest ->
      let after = ref None in
      if chk_k ss fs nofail g [it] (fun g' -> after := Some g'; true) then
        block ss fs nofail (match !after with Some g' -> g' | None -> g) rest fin
      else item ss fs nofail g it

and inner ss fs nofail g items l =
  (* a nested block: its own first failing statement, with the line of the enclosing one if it has none *)
  try block ss fs nofail g items (fun _ -> true)
  with Found (0, m) -> found l m

and item ss fs nofail g it =
  let l = !line_of it in
  let ty = ty ss fs g in
  match it with
  | IVar (t, x, e) ->
      if not (is_scalar t) then found l (sp "`%s`: a struct is declared as a local object, not with an initializer" x)
      else found l (why_conv ss fs g t e (sp "`%s`" x))
  | ISet (x, e) ->
      (match var_ty g x, lookup_tag g x with
       | Some t, _ -> found l (why_conv ss fs g t e (sp "`%s`" (nm x)))
       | None, Some TLoop -> found l (sp "`%s` is a for loop's counter or bound: the loop body may not change it (use a while loop if it must change)" (nm x))
       | None, t -> found l (sp "`%s` is %s: it cannot be assigned" (nm x) (kind_of_tag t)))
  | IRead x ->
      if nofail then found l (nofail_msg "reading input")
      else found l (sp "std::cin >> %s: input is read into int, unsigned, long long, unsigned long long, float or double variables only (`%s` is %s)" (nm x) (nm x) (kind_of_tag (lookup_tag g x)))
  | IArith (_, x, a, b) ->
      if nofail then found l (nofail_msg "checked arithmetic (__builtin_*_overflow)")
      else if var_ty g x <> Some TyInt then found l (sp "__builtin_*_overflow: the result `%s` must be an int (%s)" (nm x) (kind_of_tag (lookup_tag g x)))
      else found l (sp "__builtin_*_overflow: the operands must be int or char values (`%s` is a %s)"
                      (pc (if int_like ss fs g a then b else a))
                      (match ty (if int_like ss fs g a then b else a) with Some t -> tn t | None -> "not a value"))
  | IPtrNull (t, p) -> found l (sp "`%s`: %s is not an element type of TopStack memory" p (tn t))
  | IPtrMake (t, p, o, es) ->
      if nofail then found l (nofail_msg "allocating (make/push)")
      else (match lookup_tag g o with
          | Some (TOwn (KRegion, _)) -> found l (why_init ss fs g t es (sp "`%s`" p))
          | Some (TOwn (KBuffer, bt)) when bt = t -> found l (why_init ss fs g t es (sp "`%s`" p))
          | Some (TOwn (KBuffer, bt)) -> found l (sp "`%s` holds %s, not %s" (nm o) (tn bt) (tn t))
          | tg -> found l (sp "`%s` is %s: allocate with topstack::make inside a Scope, or push into a buffer" (nm o) (kind_of_tag tg)))
  | IPush (o, es) ->
      if nofail then found l (nofail_msg "pushing into a buffer")
      else (match buf_ty g o with
          | Some t -> found l (why_init ss fs g t es (sp "the value pushed into `%s`" (nm o)))
          | None -> found l (sp "`%s` is %s, not a buffer" (nm o) (kind_of_tag (lookup_tag g o))))
  (* V15: SlotPool *)
  | IPool (t, o) ->
      if has_links ss t then found l (sp "`%s`: a SlotPool's elements may not hold TopStack links (a reused slot is assigned a temporary, which a link would not survive)" o)
      else found l (sp "`%s`: %s is not an element type of TopStack memory" o (tn t))
  | IPoolMake (t, p, o, es) ->
      if nofail then found l (nofail_msg "making a SlotPool slot")
      else (match pool_ty g o with
          | Some pt when pt = t -> found l (why_init ss fs g t es (sp "`%s`" p))
          | Some pt -> found l (sp "`%s` holds %s, not %s" (nm o) (tn pt) (tn t))
          | None -> found l (sp "`%s` is %s, not a SlotPool" (nm o) (kind_of_tag (lookup_tag g o))))
  | IFree (o, a) ->
      (match pool_ty g o, a with
       | None, _ -> found l (sp "`%s` is %s, not a SlotPool" (nm o) (kind_of_tag (lookup_tag g o)))
       | Some _, AName p ->
           (match ptr_tag g p with
            | Some ((false, _), _) -> found l (null_hint p)
            | Some ((true, _), t') -> found l (sp "`%s` is a %s, not a pointer to this pool's elements" (nm p) (ptr_kind t'))
            | None -> found l (sp "`%s.free(%s)`: free takes a pointer variable" (nm o) (nm p)))
       | Some _, AExp e -> found l (why_expr ss fs g e)
       | _ -> found l "free form")
  (* V15: RecordBuf *)
  | IRecBuf (o, ks) ->
      (match List.find_opt (fun k -> kind_fields ss k = None) ks with
       | Some k -> found l (sp "`%s`: the record kind %s has scalar fields (with initializers) and topstack::Text fields only, and no constructor, destructor or methods" o k)
       | None -> found l (sp "`%s`: list each kind once (1 to 256 kinds)" o))
  | IRecPush (o, ks, k, es) ->
      (match lookup_tag g o, kind_fields ss k with
       | Some (TRec ks'), Some flds when str_list_eqb ks ks' ->
           if List.length flds <> List.length es then found l (sp "`%s.push(%s{...})`: %s has %d fields, and %d values are given" (nm o) k k (List.length flds) (List.length es))
           else (match List.find_opt (fun (fd, e) -> not (rec_vals_ok ss fs g [fd] [e])) (List.combine flds es) with
                 | Some (FText (lt, f), XStr t) ->
                     if String.length t >= 1 lsl (match lt with TyU8 -> 8 | TyU16 -> 16 | _ -> 30)
                     then found l (sp "`%s.%s`: the text is %d characters, longer than a Text<%s> holds" k f (String.length t) (tn lt))
                     else found l (sp "`%s.%s`: a Text is pushed with printable characters, no quote or backslash" k f)
                 | Some (FText (_, f), _) -> found l (sp "`%s.%s` is a Text: push a string literal" k f)
                 | Some (FScalar (t, f, _), e) -> found l (why_conv ss fs g t e (sp "`%s.%s`" k f))
                 | _ -> found l (sp "`%s.push(%s{...})` does not check" (nm o) k))
       | Some (TRec _), _ -> found l (sp "%s is not a kind of `%s`" k (nm o))
       | tg, _ -> found l (sp "`%s` is %s, not a RecordBuf (a handler cannot push to the RecordBuf it walks)" (nm o) (kind_of_tag tg)))
  | IForEach (_, o, ks, hs, dflt) ->
      (match lookup_tag g o with
       | Some (TRec _) -> ()
       | tg -> found l (sp "`%s` is %s, not a RecordBuf (a handler cannot walk the RecordBuf it is in)" (nm o) (kind_of_tag tg)));
      let named = List.map (fun ((k, _), _) -> k) hs in
      (match List.find_opt (fun k -> not (List.mem k ks)) named with
       | Some k -> found l (sp "for_each: %s is not a kind of `%s`" k (nm o)) | None -> ());
      if dflt = None then
        (match List.find_opt (fun k -> not (List.mem k named)) ks with
         | Some k -> found l (sp "for_each: the kind %s has no handler: add one, or a catch-all [&](const auto&) {}" k)
         | None -> ());
      let hide = ("$rk", TStr "") :: ("$loop", TStr "") :: (o, TStr "") :: g in
      let bad_in b =
        let rec first = function
          | [] -> None
          | x :: r -> if handler_ok x then (match x with
                                             | IIf (_, t, f) -> (match first t with Some y -> Some y | None -> match first f with Some y -> Some y | None -> first r)
                                             | IFor (_, _, _, b) | IWhile (_, b) -> (match first b with Some y -> Some y | None -> first r)
                                             | _ -> first r)
                      else Some x in
        first b in
      let check b g' =
        (match bad_in b with
         | Some (IRecPush (o', _, _, _)) when o' = o -> found l (sp "a handler cannot push to `%s`, the RecordBuf it walks" (nm o))
         | Some (IRecPush _ | IRecBuf _ | IForEach _) -> found l "a handler cannot have RecordBufs of its own, push to one or walk one: do that outside the walk"
         | Some x -> found (!line_of x) "a for_each handler cannot fail, allocate, read input or hold its own owners: what would end the function in C++ ends only the handler there. Do that outside the walk"
         | None -> ());
        inner ss fs true g' b l in
      List.iter (fun ((k, rb), b) ->
          match kind_fields ss k with
          | Some flds -> check b (binder_tags rb flds @ hide)
          | None -> found l (sp "%s is not a record kind" k)) hs;
      (match dflt with Some b -> check b hide | None -> ());
      found l "this for_each does not check (handlers: [&](const K& r) { ... }, one per kind, or a catch-all [&](const auto&)"
  | ITextView _ | IHRet -> found l "internal form"
  | IPtrAddr (t, p, o, i) ->
      (match buf_ty g o with
       | None -> found l (sp "&%s[...]: `%s` is %s, not a buffer" (nm o) (nm o) (kind_of_tag (lookup_tag g o)))
       | Some bt when bt <> t -> found l (sp "`%s` is a %s, and `%s` holds %s" p (ptr_kind t) (nm o) (tn bt))
       | Some _ -> found l (sp "&%s[%s]: the index is not a number" (nm o) (pc i)))
  | IPtrCopy (_, p, q) | IPtrSet (_, p, q) ->
      (match ptr_tag g p, ptr_tag g q with
       | Some ((_, true), _), _ -> found l (sp "`%s` is a pointer field of a parameter or of this object: it cannot be re-pointed here" (nm p))
       | Some ((true, _), _), Some ((false, _), _) -> found l (sp "`%s` is known to be non-null, and `%s` may be null: declare `%s` as a separate pointer, or test `%s` first" (nm p) (nm q) (nm p) (nm q))
       | _, None -> found l (sp "`%s` is not a pointer here (%s)" (nm q) (kind_of_tag (lookup_tag g q)))
       | _ -> found l (sp "`%s` and `%s` point to different types" (nm p) (nm q)))
  | IPtrSetNull (_, p) -> found l (sp "`%s` cannot be set to nullptr here (a pointer field of a parameter or this, or not a pointer)" (nm p))
  | IStore (p, e) ->
      (match ptr_tag g p with
       | Some ((true, _), t) when is_scalar t -> found l (why_conv ss fs g t e (sp "`*%s`" (nm p)))
       | Some ((true, _), t) -> found l (sp "`*%s` is a whole %s: assign its fields" (nm p) (tn t))
       | Some ((false, _), _) -> found l (null_hint p)
       | None -> found l (sp "`%s` is not a pointer" (nm p)))
  | IWrite (o, i, e) ->
      (match buf_ty g o with
       | None -> found l (sp "`%s` is %s, not a buffer" (nm o) (kind_of_tag (lookup_tag g o)))
       | Some t when not (is_scalar t) -> found l (sp "elements of `%s` are %s structs: write a field, `%s[i].f = ...`" (nm o) (tn t) (nm o))
       | Some t -> if not (is_num ss fs g i) then found l (why_expr ss fs g i)
                   else found l (why_conv ss fs g t e (sp "an element of `%s`" (nm o))))
  | ITrunc (o, _) | IClear o ->
      (match buf_ty g o with
       | Some t when holds_ptrs ss t -> found l (sp "`%s` holds elements with pointers or links: it cannot be truncated or cleared (another element could still point at a removed one); it is released whole when it goes out of scope" (nm o))
       | Some _ -> found l "the new size is not a number"
       | None -> found l (sp "`%s` is not a buffer" (nm o)))
  | IIf (c, t, f) ->
      (match Tscore.ty ss fs g c with
       | Some ct when is_flt_t ct -> found l (sp "`%s` is a %s, not a condition: compare it (`%s != 0.0`)" (pc c) (tn ct) (pc c))
       | _ -> ());
      if not (is_cond ss fs g c) then found l (why_expr ss fs g c);
      inner ss fs nofail (fin_guard g c t @ narrowed g c) t l;
      inner ss fs nofail g f l;
      found l "this if statement does not check"
  | IFor (k, n, _, body) ->
      if lookup_tag g k <> None then found l (sp "the loop counter `%s` is already declared here: use a new name (only sibling loops may reuse one)" k);
      (match n with
       | XNum _ -> ()
       | XVar v -> if not (is_int g v) then found l (sp "the for bound `%s` must be an int variable (it is %s)" (nm v) (kind_of_tag (lookup_tag g v)))
       | _ -> found l (sp "the for bound `%s` must be an int variable or a literal: put it in a variable first (the loop must not change it)" (pc n)));
      (match body with
       | IIf (XLt (XVar k', s), [IContinue; IContinue], []) :: _ when k' = k ->
           (match s with
            | XNum _ -> ()
            | _ -> if not (Tscore.nonneg_start g s) then
                     found l (sp "the loop starts at `%s`, which is not known to be 0 or more: start from a literal, from an enclosing loop's counter (or counter + 1), or from a variable tested with `if (%s >= 0)` around the loop and not written inside it" (pc s) (pc s)))
       | _ -> ());
      let g' = match n with XVar v -> (v, TLoop) :: g | _ -> g in
      inner ss fs nofail (("$loop", TLoop) :: (k, TLoop) :: g') body l;
      found l "this for loop does not check (counting loops: for (int k = s; k < n; k++) with n an int variable or a literal, and s a literal, a variable known to be 0 or more, or a counter + 1)"
  | IWhile (c, body) ->
      if sx_calls c then found l "a call in a while condition runs on every test: call it in the body, into a variable";
      if not (is_cond ss fs g c) then found l (why_expr ss fs g c);
      inner ss fs nofail (("$loop", TLoop) :: narrowed g c) body l;
      found l "this while loop does not check"
  | IArrowSet (p, f, e) ->
      (match ptr_tag g p with
       | Some ((true, _), t) ->
           (match leaf_of ss t f with
            | Some (_, LL (W8, _, _)) -> found l (sp "`%s->%s` is an OptLink8: it cannot be assigned (its assignment is deleted); set it when the node is built" (nm p) f)
            | Some (_, LS ft) -> found l (why_conv ss fs g ft e (sp "`%s->%s`" (nm p) f))
            | Some (_, (LP pt | LL (_, _, pt))) -> found l (sp "`%s->%s` takes nullptr or a %s, not `%s`" (nm p) f (ptr_kind pt) (pc e))
            | None -> found l (sp "%s has no field `%s`" (tn t) f))
       | Some ((false, _), _) -> found l (null_hint p)
       | None -> found l (sp "`%s` is not a pointer" (nm p)))
  | IWriteF (o, i, f, e) ->
      (match buf_ty g o with
       | Some t ->
           if not (is_num ss fs g i) then found l (why_expr ss fs g i);
           (match leaf_of ss t f with
            | Some (_, LL (W8, _, _)) -> found l (sp "`%s[...].%s` is an OptLink8: it cannot be assigned; set it when the node is built" (nm o) f)
            | Some (_, LS ft) -> found l (why_conv ss fs g ft e (sp "`%s[...].%s`" (nm o) f))
            | Some (_, (LP pt | LL (_, _, pt))) -> found l (sp "`%s[...].%s` takes nullptr or a %s" (nm o) f (ptr_kind pt))
            | None -> found l (sp "elements of `%s` have no field `%s`" (nm o) f))
       | None -> found l (sp "`%s` is not a buffer" (nm o)))
  | IPtrField (_, q, p, f) -> found l (sp "`%s = &%s->%s`: %s" q (nm p) f
                                         (match ptr_tag g p with Some ((false, _), _) -> null_hint p | _ -> "the field or its type does not match"))
  | IPtrAddrF (_, q, o, _, f) -> found l (sp "`%s = &%s[...].%s`: the buffer, field or type does not match" q (nm o) f)
  | IPtrLoad (t, decl, q, src) ->
      if not decl && (match ptr_tag g q with Some ((_, true), _) -> true | _ -> false) then
        found l (sp "`%s` is a pointer field of a parameter or this object: it cannot be re-pointed" (nm q))
      else found l (sp "`%s = %s`: reading a pointer field gives a %s that may be null; check the source pointer is non-null and the types match" q (pc src) (ptr_kind t))
  | ILocal (s, x, args) ->
      (match find_struct ss s with
       | None -> found l (sp "`%s` is not a certified struct" s)
       | Some d ->
           if has_links ss (TyStruct s) then found l (sp "`%s`: a struct with links cannot be a local; links are built in place in TopStack memory (push or make)" x);
           (match d.sd_ctor with
            | Some c ->
                if not (args_ok ss fs g c.fn_params args) then found l (why_args ss fs g s c.fn_params args);
                if not (alias_free (ref_names c.fn_params args)) then found l (sp "`%s(...)`: the same variable is passed to two reference parameters" s)
            | None -> if args <> [] then found l (sp "`%s` has no constructor: declare `%s %s;` without arguments" s s x));
           found l (sp "the local object `%s` does not check" x))
  | ICall (_, c, d, args) ->
      (match target_of ss fs g c with
       | None -> found l (sp "`%s` is not a certified function or method here" (callee_name c))
       | Some h ->
           let n = callee_name c in
           if h.fn_kind = FRoot then found l (sp "`%s` is a root (a void function nothing certified calls): roots are called from ordinary code only. If certified code calls it, it becomes a void helper; check that it has no early return" n);
           if not (args_ok ss fs g h.fn_params args) then found l (why_args ss fs g n h.fn_params args);
           (match c, lookup_tag g "$fn" with
            | CFree f, Some (TStr f') when f' <> "" && f <> f' && in_group fs f' f ->
                (match List.find_opt (fun k -> k.fn_name = f') fs with
                 | Some cf when not (rec_args_ok2 cf.fn_params h.fn_params args) ->
                     found l (sp "`%s` and `%s` call each other: each call between them passes the caller's own references and buffers on, in order (%s)" f' f
                                (String.concat ", " (ref_params cf.fn_params)))
                 | _ -> ());
                if not (no_open_owner g) then
                  found l (sp "`%s` and `%s` call each other, and this call happens while a Scope, Scratch, GrowBuf or string literal of `%s` is open: close it first" f' f f')
            | CFree f, Some (TStr f') when f = f' ->
                if not (rec_args_ok h.fn_params args) then
                  (match List.find_opt (fun (p, a) -> match p, a with
                                        | (PRef (_, x) | PBuf (_, x)), AName y -> x <> y
                                        | PVal _, AExp _ -> false | _ -> true) (List.combine h.fn_params args) with
                   | Some ((PRef (_, x) | PBuf (_, x)), _) ->
                       found l (sp "`%s` calls itself with a different variable for its reference or buffer parameter `%s`: a recursive call passes `%s` itself on, unchanged" f x x)
                   | _ -> found l (sp "the arguments of this call of `%s` to itself do not check" f));
                if not (no_open_owner g) then begin
                  let rec opened = function
                    | [] -> "a region"
                    | (x, t) :: r -> if x = "$fn" then "a region" else
                        (match t with TOwn _ | TLit _ -> sp "`%s`" (nm x) | _ -> opened r) in
                  found l (sp "`%s` calls itself while %s (a Scope, Scratch, GrowBuf or string literal of this function) is open: every activation would keep its own open on the stack. Close it first: end its block before the recursive call" f (opened g))
                end
            | _ -> ());
           if not (alias_free ((match c with CMeth (_, r, _) -> [r] | _ -> []) @ ref_names h.fn_params args)) then
             found l (sp "`%s(...)`: one variable is passed by reference twice (or an object together with one of its fields); give each reference parameter its own variable" n);
           (match dst_ok ss nofail g h.fn_kind d with
            | Some _ -> found l (sp "the call to `%s` does not check" n)
            | None ->
                (match d, h.fn_kind with
                 | DBool, FBool -> found l (nofail_msg (sp "`if (!%s(...)) return;`" n))
                 | DBool, _ -> found l (sp "`%s` does not return bool: `if (!%s(...))` is only for bool helpers" n n)
                 | (DVar (t, _) | DPtr (t, _)), FVal t' -> found l (sp "`%s` returns a %s, stored in a %s: write a cast" n (tn t') (tn t))
                 | DSet x, FVal t' -> found l (sp "`%s` returns a %s, assigned to `%s` (%s): write a cast" n (tn t') (nm x) (kind_of_tag (lookup_tag g x)))
                 | _, FVoid -> found l (sp "`%s` returns nothing" n)
                 | _ -> found l (sp "the result of `%s` is used in a way its return type does not allow" n))))
  | IFail -> found l (nofail_msg "an early return")
  | IDivCk (_, x, a, b) ->
      if nofail then found l (nofail_msg "`if (... <= 0) return;`")
      else
        (match var_ty g x, ty a, ty (XVar b) with
         | Some tx, Some ta, Some tb when is_num_t ta && is_num_t tb ->
             let c = common_t ta tb in
             if not (opnd_ok ta a c && opnd_ok tb (XVar b) c) then found l (why_expr ss fs g (XArith (AAdd, a, XVar b)))
             else found l (sp "`%s` is a %s, and the quotient is a %s: write a cast" (nm x) (tn tx) (tn c))
         | None, _, _ -> found l (sp "`%s` is %s: it cannot be assigned" (nm x) (kind_of_tag (lookup_tag g x)))
         | _ -> found l (sp "`%s / %s`: both must be numbers" (pc a) (nm b)))
  | ILit (x, _) -> found l (sp "`%s`: string literals hold printable characters only, without \", \\ or ?" x)
  | IBreak | IContinue -> found l "break and continue only inside a loop"
  | IIsland (_, ds, os) ->
      if nofail then found l "ordinary C++ statements are allowed in roots and bool helpers only, not in void or value functions (they may throw, and those functions cannot report failure)"
      else
        (match List.find_opt (fun o -> match var_ty g o with Some (TyInt | TyU32 | TyI64 | TyU64 | TyF32 | TyF64) -> false | _ -> true) os with
         | Some o -> found l (sp "ordinary C++ code assigns `%s`, which is %s: ordinary code may only assign number variables of the TopStack code (not char, bool or the short types)" (nm o) (kind_of_tag (lookup_tag g o)))
         | None ->
             (match List.find_opt (fun d -> lookup_tag g d <> None) ds with
              | Some d -> found l (sp "ordinary C++ code declares `%s`, which already exists here" d)
              | None -> found l "these ordinary C++ statements do not check"))
  | IScope _ | IScratch _ -> found l "this region does not check"
  | IBuf (t, o) -> found l (sp "`%s`: %s cannot be a buffer element (plain structs and scalars only)" o (tn t))
  | IRet a ->
      (match lookup_tag g "$rk", a with
       | Some (TVar t), AExp e -> found l (why_conv ss fs g t e "the returned value")
       | Some (TPtr (_, _, t)), AName p ->
           found l (sp "`%s` is returned, but it is %s, not a %s*" (nm p) (kind_of_tag (lookup_tag g p)) (tn t))
       | None, _ -> found l "a root returns only to stop (a void function nothing certified calls)"
       | _ -> found l "this return does not match what the function returns")
  | IObjCopy (st, _, b) | IObjSet (st, _, b) ->
      if not (vplain (sfuel ss) ss st) then
        found l (sp "a %s is copied here, so it must copy memberwise: only scalar fields and such structs, and no destructor" st)
      else (match lookup_tag g b with
            | Some (TStr s') when s' = st -> found l "both sides must be objects of the same struct"
            | _ -> found l (sp "`%s` is %s, not a %s" (nm b) (kind_of_tag (lookup_tag g b)) st))
  | IReadOr _ | IGuard _ | IRec _ | IRecur _ -> found l "internal statement"
  (* V21/V22 *)
  | IRecMark (o, _, ks) ->
      if not (rec_fixed ss ks) then
        found l (sp "`%s.mark()`: a RecordBuf with marks holds fixed-size records: none of its kinds may have a topstack::Text field (Goose cannot drop variable-size records from the end of their array)" (nm o))
      else found l (sp "`%s.mark()`: a mark is taken once per block, and the buffer is truncated only to it" (nm o))
  | IRecTrunc (o, m, _) -> found l (sp "`%s.truncate(%s)`: truncate to a mark of the same RecordBuf taken in this block" (nm o) (nm m))
  | ICheck _ -> found l "internal check"
  | _ -> found l "this statement does not check"

(* V28: the functions as read from the parser, before desugaring renames their statements:
   used to find the line of a declaration by its name when the desugared statement has none *)
let raw_fns : fn list ref = ref []

(* the names a block declares, with their lines, in order *)
let rec decls items =
  List.concat_map (fun it ->
      let l = !line_of it in
      match it with
      | IVar (_, x, _) | IPtrNull (_, x) | IPtrMake (_, x, _, _) | IHeapNew (_, x, _, _) | IPtrAddr (_, x, _, _) | IPtrCopy (_, x, _)
      | IPtrField (_, x, _, _) | IPtrAddrF (_, x, _, _, _) | IPtrLoad (_, true, x, _) | ILocal (_, x, _)
      | IScope x | IScratch x | IBuf (_, x) | ILit (x, _) | IArr (_, x, _, _)
      | ICall (_, _, (DVar (_, x) | DPtr (_, x)), _) -> [(x, l)]
      | IIf (_, t, f) -> decls t @ decls f
      | IFor (k, _, _, b) -> (k, l) :: decls b
      | IWhile (_, b) -> decls b
      | IIsland (_, ds, _) -> List.map (fun d -> (d, l)) ds
      | _ -> []) items

(* the line where function [f] declares [x], from the parser's own statements (0 if none) *)
let name_line f x =
  match List.find_opt (fun g -> g.fn_name = f) !raw_fns with
  | Some g -> (try List.assoc x (decls g.fn_body) with Not_found -> 0)
  | None -> 0

(* the line of [it] in function [f]: its own tag, or the line that declares the name it declares *)
let line_in f it =
  match !line_of it with
  | 0 -> (match decls [it] with (x, _) :: _ -> name_line f x | [] -> 0)
  | l -> l

let rec first_dup = function
  | [] -> None
  | x :: r -> if List.mem x r then Some x else first_dup r

let explain_fn ss fs this h =
  let where = match this with Some s -> s ^ "::" ^ h.fn_name | None -> h.fn_name in
  let err l m = raise (Found (l, m)) in
  (match List.find_opt (fun p -> not (param_ok ss p)) h.fn_params with
   | Some (PStruct (s, x)) -> err 0 (sp "parameter `%s`: a struct with links (%s) cannot be a parameter" x s)
   | Some (PObjV (s, x)) -> err 0 (sp "parameter `%s`: a %s passed by value must copy memberwise: only scalar fields and such structs, and no destructor" x s)
   | Some (PVal (t, x) | PRef (t, x)) -> err 0 (sp "parameter `%s`: %s is not a scalar type" x (tn t))
   | Some (PPtr (t, x) | PBuf (t, x)) -> err 0 (sp "parameter `%s`: %s cannot live in TopStack memory" x (tn t))
   | _ -> ());
  (match h.fn_kind with
   | FRoot -> (match List.find_opt (function PVal ((TyInt | TyU32 | TyI64 | TyU64 | TyBool | TyI8 | TyU8 | TyI16 | TyU16 | TyStr), _) -> false | _ -> true) h.fn_params with
       | Some p -> err 0 (sp "`%s` is a root (called by ordinary code): its parameters must be int, unsigned, long long, unsigned long long, bool or topstack::Str values; `%s` is not" where
                           (match p with PVal (_, x) | PRef (_, x) | PPtr (_, x) | PBuf (_, x) | PStruct (_, x) | PObjV (_, x) | PFn (_, _, x) | PPool (_, x) -> x | PView x -> x | PMap (_, _, x) | PSlots (_, x) -> x))
       | None -> ())
   | FObj s when not (vplain (sfuel ss) ss s) ->
       err 0 (sp "`%s` returns a %s by value, so %s must copy memberwise: only scalar fields and such structs, and no destructor" where s s)
   | FVal t when not (is_arith_t t || t = TyBool || t = TyStr) -> err 0 (sp "`%s` returns a %s: value functions return numbers" where (tn t))
   | _ -> ());
  (match first_dup (own_names ss h) with
   | Some x ->
       let ds = List.filter (fun (n, _) -> n = x) (decls h.fn_body) in
       (match ds with
        | (_, l1) :: (_, l2) :: _ when l1 > 0 && l2 > 0 ->
            err l2 (sp "`%s` is declared again here (first at line %d): each name may be declared once per function, even in different blocks (sibling for loops may reuse a counter)" x l1)
        | _ -> err 0 (sp "`%s` is declared twice in `%s`: each name may be declared once per function (sibling for loops may reuse a counter)" x where))
   | None -> ());
  (match this with
   | Some s -> (match find_struct ss s with
       | Some d ->
           let members = List.map fd_name d.sd_fields @ List.map (fun m -> m.fn_name) d.sd_methods in
           (match List.find_opt (fun n -> List.mem n members || n = "this") (own_names ss h) with
            | Some n -> err 0 (sp "`%s` in `%s` has the name of a field or method of %s: rename it" n where s)
            | None -> ())
       | None -> ())
   | None -> ());
  let mgroup = match this with
    | Some s -> mrec_group (methods_of ss s) h.fn_name
    | None -> [] in
  if (match this with None -> recursive fs None h | Some s -> mrecursive (methods_of ss s) h) then begin
    (match List.find_opt (fun g -> not (fkind_eqb g.fn_kind h.fn_kind) || not (ref_sig_eqb g.fn_params h.fn_params))
               (if this = None then rec_group fs h.fn_name else mgroup) with
       | Some g -> err 0 (sp "`%s` and `%s` call each other, so they must return the same kind of value and take the same references and buffers, in the same order" where g.fn_name)
       | None -> ());
    (match h.fn_kind with
     | FRoot -> err 0 (sp "`%s` calls itself, and no certified function calls it, so it is a root (called by ordinary code). A root cannot be recursive: put the recursion in a helper and call that from a void root" where)
     | FObj _ -> err 0 (sp "`%s` calls itself and returns a struct: a recursive function returns void, bool, a number or a pointer" where)
     | _ -> ());
    (match List.find_opt (function PStruct _ -> true | _ -> false) h.fn_params with
     | Some (PStruct (_, x)) ->
         err 0 (sp "`%s` calls itself: a recursive function takes values, pointers, references and GrowBuf references only, and `%s` is an object" where x)
     | _ -> ());
    (* V54: pointer parameters are read only *)
    let pps = List.map snd (pptrs h.fn_params) in
    (match List.find_opt (fun it -> not (pparam_ok pps it)) h.fn_body with
     | Some it ->
         let rec first = function
           | [] -> it
           | x :: r -> if pparam_ok pps x then first r else
                         (match x with
                          | IIf (_, t, f) -> if List.for_all (pparam_ok pps) t then first f else first t
                          | _ -> x) in
         let bad = match it with IIf (_, t, f) -> first (t @ f) | _ -> it in
         err (line_in h.fn_name bad) (sp "`%s` calls itself, so its pointer parameters (%s) are read only: none is set again, tested in a while or for loop's condition, or used inside a lambda, a closure or a range loop (each is carried across a recursive call as a plain value and loaded again before each statement that names it). Copy it into a local in a block with no recursive call, or into a helper" where (String.concat ", " pps))
     | None -> ());
    (* V28: the same walk as rec_item_ok2: pointers are allowed in a block with no recursive call *)
    let ns = List.map (fun g -> g.fn_name) (if this = None then rec_group fs h.fn_name else mgroup) in
    let meth = this <> None in
    let rec bad fr = function
      | [] -> None
      | it :: r ->
          let inner = match it with
            | IIf (_, t, f) -> (match bad (fr || rec_free ns t) t with Some x -> Some x | None -> bad (fr || rec_free ns f) f)
            | IFor (_, _, _, b) | IWhile (_, b) -> bad (fr || rec_free ns b) b
            | _ -> if (fr && rec_blk_item it) || rec_item_ok it || (not fr && rec_num_item meth ns it) then None else Some it in
          (match inner with Some x -> Some x | None -> bad fr r) in
    (match bad false h.fn_body with
     | Some (ICall (_, _, (DPtr _ | DPtrSet _), _) as it) ->
         err (line_in h.fn_name it) (sp "`%s` calls itself, so a pointer of its own that a recursive call can follow is set only from null, another pointer, a pointer field or a call of `%s`'s recursion (it is carried across a recursive call as a plain value). Set it from another function's result in a block (if, for or while) that makes no recursive call, or in a helper" where where)
     | Some it when rec_blk_item it ->
         err (line_in h.fn_name it) (sp "`%s` calls itself, so a pointer made here (a new object, an address or a pool slot), a local object, a SlotPool, a record buffer or a for_each must live in a block (if, for or while) that makes no recursive call: a recursive call keeps only the plain values of the caller's frame. Move this into such a block, or into a helper that `%s` calls" where where)
     | Some it -> err (line_in h.fn_name it) (sp "`%s` calls itself, so its own body holds no local objects, SlotPools, record buffers or for_each outside a block that makes no recursive call (each activation's frame is plain values). Move this into a helper that `%s` calls" where where)
     | None -> ());
    (* V57: its own pointers that a recursive call can follow *)
    let xs = List.map snd (fn_nptrs ns h) in
    (match List.find_opt (fun it -> not (nptr_ok meth ns xs it)) h.fn_body with
     | Some it ->
         let rec first = function
           | [] -> it
           | x :: r -> if nptr_ok meth ns xs x then first r else
                         (match x with
                          | IIf (_, t, f) -> if List.for_all (nptr_ok meth ns xs) t then first f else first t
                          | IFor (_, n, _, b) when not (List.exists (fun y -> List.mem y xs) (sx_names n)) -> first b
                          | IWhile (c, b) when not (List.exists (fun y -> List.mem y xs) (sx_names c)) -> first b
                          | _ -> x) in
         let bad = match it with IIf (_, t, f) -> first (t @ f) | _ -> it in
         err (line_in h.fn_name bad) (sp "`%s` calls itself, so its pointers that a recursive call can follow (%s) are each carried across the call as a plain value and loaded again before each statement that names it. So one is set only from null, another pointer, a pointer field or a call of `%s`'s recursion, is not tested in a while or for loop's condition, and is not used inside a lambda, a closure, a range loop or a handler. Copy it into a local in a block with no recursive call, or into a helper" where (String.concat ", " xs) where)
     | None -> ())
  end;
  let nofail = fkind_nofail h.fn_kind in
  try block ss fs nofail (fn_env ss this h @ (if any_div fs then [("%direct", TLoop)] else [])) h.fn_body (ret_ok ss fs h)
  with Not_found ->
    (match h.fn_kind, h.fn_ret with
     | FVal t, AExp e ->
         let g = ref [] in
         ignore (chk_k ss fs nofail (fn_env ss this h @ (if any_div fs then [("%direct", TLoop)] else [])) h.fn_body (fun g' -> g := g'; true));
         err 0 (why_conv ss fs !g t e "the return value")
     | FPtrT t, _ -> err 0 (sp "the returned pointer must be a %s or nullptr" (ptr_kind t))
     | _ -> err 0 "the end of the function does not check")

let field_rule = function
  | FScalar (t, f, _) -> sp "field `%s`: a %s field needs a literal initializer of its type (`%s %s = %s;`%s)" f (tn t) (tn t) f
                           (if t = TyF64 then "0.0" else if t = TyF32 then "0.0f" else "0")
                           (if t = TyBool then ", or false" else if t = TyChar then ", or 'a'" else "")
  | FPtr (t, f) -> sp "field `%s`: pointer fields point to scalars or plain structs (%s is not)" f (tn t)
  | FSlots (t, f) -> sp "field `%s`: SlotArray<%s> needs a scalar, or a struct whose fields are all scalars with literal initial values" f (tn t)
  | FBuf (t, f) -> sp "field `%s`: GrowBuf<%s> needs an element type of TopStack memory" f (tn t)
  | FArr (t, f, n, _) -> sp "field `%s`: a fixed array field is `T %s[N] = {...};` of a scalar type, with 1 to 4096 elements and literal values of its type (%s[%d] is not)" f f (tn t) n
  | FText (_, f) | FArrF (_, _, f) -> sp "field `%s`: Text and Array fields are allowed only in a RecordBuf record kind" f
  | FFn (_, _, f, _) -> sp "field `%s`: a function pointer field is initialized to &g, g a function of the file with the same signature" f
  | FStruct (s, f) -> sp "field `%s`: a member struct (%s) must be declared earlier, have no links, and have a constructor without parameters, if any" f s
  | FBase b -> sp "base `%s`: a base struct is declared earlier; the derived struct's fields have names of their own; the base's constructor takes no parameters and does not return early, and its destructor only does scalar work on the object" b
  | FLink (_, opt, t, f, slf) ->
      if slf && opt then sp "field `%s`: only a non-null link (Ref, Ref16, Link8) defaults to {this}" f
      else if slf then sp "field `%s`: a link defaults to {this} only when it links to its own struct (%s)" f (tn t)
      else sp "field `%s`: links are allowed in plain structs only (no constructor, destructor or methods), not as the first field, and point to scalars or plain structs (%s)" f (tn t)

let explain_struct ss fs earlier d =
  let s = d.sd_name in
  if List.length d.sd_fields = 0 then raise (Found (0, sp "struct %s has no fields" s));
  (match first_dup (List.map fd_name d.sd_fields @ List.map (fun m -> m.fn_name) d.sd_methods) with
   | Some n -> raise (Found (0, sp "`%s` is used twice as a field or method name of %s" n s))
   | None -> ());
  (match d.sd_ctor with
   | Some c -> if not (chk_fn ss fs (Some s) c) then explain_fn ss fs (Some s) c
               else if List.exists (function PStruct _ -> true | _ -> false) c.fn_params then
                 raise (Found (0, sp "the constructor of %s cannot take struct parameters" s))
   | None -> ());
  (match d.sd_dtor with
   | Some b ->
       if List.exists (function FPtr _ | FLink _ -> true | _ -> false) d.sd_fields then
         raise (Found (0, sp "%s has a destructor and pointer fields: C++ destroys later locals first, so a destructor must not reach memory through pointers" s));
       let dt = { fn_name = "~" ^ s; fn_kind = FVoid; fn_params = []; fn_body = b; fn_ret = ANull } in
       if not (chk_fn ss fs (Some s) dt) then explain_fn ss fs (Some s) dt
   | None -> ());
  List.iter (fun m -> if not (chk_fn ss fs (Some s) m) then explain_fn ss fs (Some s) m) d.sd_methods;
  List.iter (fun fd ->
      if not (sdecl_ok ss fs earlier { d with sd_fields = [fd]; sd_ctor = None; sd_dtor = None; sd_methods = [] }) then
        raise (Found (0, field_rule fd))) d.sd_fields;
  raise (Found (0, sp "struct %s does not check (field order, a link as the first field, or a link in a struct that is not plain)" s))

(* TopStack's stack rules, on the elaborated program of a root (wf in Core.v) *)
let explain_wf f rt =
  let ns = names f rt in
  let name o = let n = try List.nth ns o with _ -> "?" in
    match String.rindex_opt n '/' with Some i -> String.sub n (i + 1) (String.length n - i - 1) | None -> n in
  let rec go g s = match s with
    | SSeq (a, b) | SIf (_, a, b) -> go g a; go g b
    | SWhile (_, b) | SInputOr (_, b) -> go g b
    | SOwner (o, k, ps, body) ->
        if lookup g o <> None then raise (Found (0, sp "`%s` is opened twice" (name o)));
        if not (phys_free_for g k ps) then
          raise (Found (0, sp "`%s`: a GrowBuf needs its TopStack stack to itself while it is open, and %s is already open on it" (name o)
                          (match List.find_opt (fun ((_, _), q) -> q = ps) g with Some ((o2, _), _) -> sp "`%s`" (name o2) | None -> "something")));
        go (g @ [((o, k), ps)]) body
    | SAlloc (_, o, _) ->
        if not (innermost_on g o) then
          raise (Found (0, sp "an allocation into `%s` while a newer Scope or Scratch is open on the same stack: TopStack would put the object inside the newer region, which frees it first. Allocate into the innermost region, or close the newer one first" (name o)))
    | _ -> () in
  go [] (elab_root f rt);
  raise (Found (0, sp "`%s`: a TopStack stack rule fails" rt.fn_name))

(* (owner, line, message) for the first rejection found; line 0 means the owner's line *)
let explain (f : file) : (string * int * string) list =
  let ss = f.fl_structs and fs = f.fl_fns in
  let one owner thunk = try thunk (); [] with Found (l, m) -> [(owner, l, m)] | Not_found -> [] in
  let file_level =
    (match first_dup (List.map (fun d -> d.sd_name) ss) with Some n -> [("", 0, sp "struct %s is declared twice" n)] | None -> [])
    @ (match first_dup (List.map (fun h -> h.fn_name) fs) with Some n -> [("", 0, sp "%s is defined twice (no overloads)" n)] | None -> []) in
  let rec structs earlier = function
    | [] -> []
    | d :: r ->
        (if sdecl_ok ss fs earlier d then [] else one d.sd_name (fun () -> explain_struct ss fs earlier d))
        @ structs (earlier @ [d.sd_name]) r in
  let fns = List.concat_map (fun h -> if chk_fn ss fs None h then [] else one h.fn_name (fun () -> explain_fn ss fs None h)) fs in
  let roots = List.concat_map (fun h ->
      if h.fn_kind <> FRoot || root_ok f h then []
      else if inline_root f h = None then
        [(h.fn_name, 0, "the calls from here cannot be inlined: a circle of calls through a method (a method may call itself on this; free functions may call each other)")]
      else one h.fn_name (fun () -> explain_wf f h)) fs in
  let all = file_level @ structs [] ss @ fns @ (if fns = [] then roots else []) in
  if all = [] then [("", 0, "the checker rejected the file, and no single function or statement explains it")] else all
