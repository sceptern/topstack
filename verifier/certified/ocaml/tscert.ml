(* tscert: driver around the code extracted from Coq (tscore.ml).

   tscert emit FILE.sexp OUTDIR      check the file; print each struct and function
                                     as canonical C++ (OUTDIR/struct_S.cpp, fn_F.cpp)
                                     and the Goose mirror (OUTDIR/mirror.goose)
   tscert run FILE.sexp ROOT FUEL I1 I2 ...
                                     run TopStack and Goose-model semantics of a root

   This reader is NOT trusted: whatever it builds is printed back with the
   Coq-extracted printers and must equal the user's C++ token for token.

   File format:
     (file (structs (struct P (scalar int x (num 0)) (ptr int p) (buf char b) (struct Q q)) ...
                    (struct S (fields FIELD...) (ctor FN) (dtor (ITEMS...)) (methods FN...)) ...)
           (fns FN ...))
     FN = (fn NAME KIND (params (val int a) (ref int r) (ptr P p) (buf int b) (struct S s))
              (ITEMS...) [(ret ARG)])
     KIND = root | helper (bool) | void | int | char | (val T) | (ptr T)
     T = int | char | u32 | i64 | u64 | bool | f32 | f64 | a struct name
   A single root in the V6 format, (root NAME (params...) (items...)), is also read. *)
open Tscore

type sexp = Atom of string | List of sexp list

let tokenize s =
  let toks = ref [] and buf = Buffer.create 16 in
  let flush () = if Buffer.length buf > 0 then
      (toks := String.map (fun c -> if c = '~' then ' ' else c) (Buffer.contents buf) :: !toks; Buffer.clear buf) in
  String.iter (fun c ->
    match c with
    | '(' | ')' -> flush (); toks := String.make 1 c :: !toks
    | ' ' | '\n' | '\t' | '\r' -> flush ()
    | c -> Buffer.add_char buf c) s;
  flush (); List.rev !toks

let parse s =
  let rec one = function
    | "(" :: rest ->
        let rec many acc = function
          | ")" :: rest -> (List (List.rev acc), rest)
          | toks -> let (x, rest) = one toks in many (x :: acc) rest in
        many [] rest
    | ")" :: _ -> failwith "unexpected )"
    | a :: rest -> (Atom a, rest)
    | [] -> failwith "unexpected end" in
  match one (tokenize s) with (x, []) -> x | _ -> failwith "trailing input"

let atom = function Atom a -> a | _ -> failwith "expected atom"
let ety = function
  | Atom "int" -> TyInt | Atom "char" -> TyChar | Atom "u32" -> TyU32 | Atom "i64" -> TyI64
  | Atom "u64" -> TyU64 | Atom "bool" -> TyBool | Atom "f32" -> TyF32 | Atom "f64" -> TyF64
  | Atom "i8" -> TyI8 | Atom "u8" -> TyU8 | Atom "i16" -> TyI16 | Atom "u16" -> TyU16
  | Atom "str" -> TyStr                                                                               (* V69 *)
  | Atom s -> TyStruct s | _ -> failwith "bad type"
let zz = Zbig.of_string

let rec expr = function
  | List [Atom "num"; Atom n] -> XNum (zz n)
  | List [Atom "numt"; t; Atom n] -> XNumT (ety t, zz n)
  | List [Atom "true"] -> XBool true
  | List [Atom "false"] -> XBool false
  | List [Atom "cast"; t; a] -> XCast (ety t, expr a)
  | List [Atom "cond"; t; c; a; b] -> XCond (ety t, expr c, expr a, expr b)
  | List [Atom "size"; Atom b] -> XSize b
  | List [Atom "indexof"; Atom o; Atom p] -> XIdxOf (o, p)
  | List [Atom "sderef"; Atom s] -> XSDeref s
  | List [Atom "alive"; Atom s] -> XAlive s
  | List [Atom "empty"; Atom o] -> XEmpty o
  | List [Atom "pat"; Atom tr; Atom o; i] -> XPAt (tr = "star", o, expr i)
  | List (Atom "str" :: codes) -> XStr (String.concat "" (List.map (fun c -> String.make 1 (Char.chr (int_of_string (atom c)))) codes))
  | List [Atom "chr"; Atom n] -> XChr (zz n)
  | List [Atom "var"; Atom x] -> XVar x
  | List [Atom "or"; a; b] -> XOr (expr a, expr b)
  | List (Atom "xcall" :: Atom site :: Atom g :: args) -> XCall (int_of_string site, g, List.map expr args)
  | List [Atom op; a; b] when List.mem op ["lt"; "le"; "gt"; "ge"; "eq"; "ne"; "and"; "add"; "sub"; "mul"] ->
      let a = expr a and b = expr b in
      (match op with "lt" -> XLt (a, b) | "le" -> XLe (a, b) | "gt" -> XGt (a, b) | "ge" -> XGe (a, b)
                   | "eq" -> XEq (a, b) | "ne" -> XNe (a, b) | "and" -> XAnd (a, b)
                   | "add" -> XArith (AAdd, a, b) | "sub" -> XArith (ASub, a, b) | _ -> XArith (AMul, a, b))
  | List [Atom "not"; a] -> XNot (expr a)
  | List [Atom "ltsize"; a; Atom b] -> XLtSize (expr a, b)
  | List [Atom "deref"; Atom p] -> XDeref p
  | List [Atom "index"; Atom b; i] -> XIndex (b, expr i)
  | List [Atom "arrow"; Atom p; Atom f] -> XArrow (p, f)
  | List [Atom "indexf"; Atom b; i; Atom f] -> XIndexF (b, expr i, f)
  | List [Atom "notnull"; Atom p] -> XNotNull p
  | List [Atom "notnullf"; Atom p; Atom f] -> XNotNullF (p, f)
  | List [Atom "ptreq"; Atom ne; Atom p; Atom q] -> XPtrEq (ne = "ne", p, q)   (* V64 *)
  | List [Atom "div"; a; b] -> XDiv (false, expr a, expr b)
  | List [Atom "rem"; a; b] -> XDiv (true, expr a, expr b)
  | List [Atom "ptrof"; Atom p] -> XPtrOf p
  | List [Atom "nullv"] -> XNull
  | List [Atom "sizeof"; Atom x] -> XSizeof x
  | List [Atom "ltsizeof"; a; Atom x] -> XLtSizeof (expr a, x)
  | List [Atom "get"; a] -> XGet (expr a)
  | List [Atom "flt"; Atom w; Atom t] -> XFlt (w = "32", t)
  | List [Atom "band"; a; b] -> XBit (SAnd, expr a, expr b)
  | List [Atom "bor"; a; b] -> XBit (SOr, expr a, expr b)
  | List [Atom "bxor"; a; b] -> XBit (SXor, expr a, expr b)
  | List [Atom "shl"; a; b] -> XBit (SShl, expr a, expr b)
  | List [Atom "shr"; a; b] -> XBit (SShr, expr a, expr b)
  | List [Atom "neg"; a] -> XUn (true, expr a)
  | List [Atom "compl"; a] -> XUn (false, expr a)
  | _ -> failwith "bad expression"

let aop = function Atom "add" -> AAdd | Atom "sub" -> ASub | Atom "mul" -> AMul | _ -> failwith "bad op"

let arg = function
  | List [Atom "exp"; e] -> AExp (expr e)
  | List [Atom "name"; Atom x] -> AName x
  | List [Atom "null"] -> ANull
  | _ -> failwith "bad argument"

let callee = function
  | List [Atom "free"; Atom g] -> CFree g
  | List [Atom "meth"; Atom st; Atom r; Atom m] -> CMeth (st, r, m)
  | Atom g -> CFree g
  | _ -> failwith "bad callee"

let dst = function
  | Atom "bool" -> DBool
  | Atom "none" -> DNone
  | List [Atom "int"; Atom x] -> DVar (TyInt, x)
  | List [Atom "char"; Atom x] -> DVar (TyChar, x)
  | List [Atom "var"; t; Atom x] -> DVar (ety t, x)
  | List [Atom "set"; Atom x] -> DSet x
  | List [Atom "ptr"; t; Atom p] -> DPtr (ety t, p)
  | List [Atom "ptrset"; t; Atom p] -> DPtrSet (ety t, p)
  | List [Atom "obj"; Atom st; Atom x] -> DObj (st, x)
  | List [Atom "objset"; Atom st; Atom x] -> DObjSet (st, x)
  | _ -> failwith "bad call destination"

let text codes = String.concat "" (List.map (fun c -> String.make 1 (Char.chr (int_of_string (atom c)))) codes)

(* (@ LINE item): the source line of a statement, kept for explanations only *)
let lines : (item * int) list ref = ref []

(* [fails]: before each statement, an assignment that carries its source line. Only the bounds
   prover's messages read it (Bounds.v, [mark]); the certified program never has it. *)
let marking = ref false
let mark_line l = ISet ("$line", XNumT (TyI64, Zbig.add (Zbig.of_string "7000000000000") (Zbig.of_int l)))

let rec items b = List.concat_map (function
  | List [Atom "@"; Atom l; it] when !marking && l <> "0" -> [mark_line (int_of_string l); item it]
  | x -> [item x]) b
and item = function
  | List [Atom "@"; Atom l; it] -> let v = item it in lines := (v, int_of_string l) :: !lines; v
  | List [Atom "scope"; Atom o] -> IScope o
  | List [Atom "scratch"; Atom o] -> IScratch o
  | List [Atom "buf"; Atom o] -> IBuf (TyInt, o)
  | List [Atom "buf"; t; Atom o] -> IBuf (ety t, o)
  | List [Atom "int"; Atom x; e] -> IVar (TyInt, x, expr e)
  | List [Atom "char"; Atom x; e] -> IVar (TyChar, x, expr e)
  | List [Atom "var"; t; Atom x; e] -> IVar (ety t, x, expr e)
  | List [Atom "set"; Atom x; e] -> ISet (x, expr e)
  | List [Atom "read"; Atom x] -> IRead x
  | List [Atom "arith"; op; Atom x; a; b] -> IArith (aop op, x, expr a, expr b)
  | List [Atom "ptrnull"; Atom p] -> IPtrNull (TyInt, p)
  | List [Atom "ptrnull"; t; Atom p] -> IPtrNull (ety t, p)
  | List [Atom "ptrmake"; Atom p; Atom o; e] -> IPtrMake (TyInt, p, o, [expr e])
  | List (Atom "ptrmake" :: t :: Atom p :: Atom o :: es) -> IPtrMake (ety t, p, o, List.map expr es)
  | List (Atom "push" :: Atom o :: es) -> IPush (o, List.map expr es)
  | List [Atom "pool"; t; Atom o] -> IPool (ety t, o)
  | List [Atom "tpool"; t; Atom o] -> IPoolT (ety t, o)
  | List [Atom "ptrlocal"; t; Atom p; Atom x] -> IPtrLocal (ety t, p, x)
  | List [Atom "ptrre"; Atom p; Atom x] -> IPtrRe (p, x)        (* V38 *)
  | List (Atom "heapnew" :: t :: Atom p :: Atom o :: es) -> IHeapNew (ety t, p, o, List.map expr es)   (* V27 *)
  | List [Atom "heapdel"; Atom p] -> IHeapDel p                                                       (* V30 *)
  | List (Atom "escnew" :: t :: Atom p :: Atom o :: es) -> IEscNew (ety t, p, o, List.map expr es)    (* V49 *)
  | List [Atom "map"; k; v; Atom o] -> IMap (ety k, ety v, o)                                         (* V65 *)
  | List [Atom "mapput"; Atom n; Atom o; k; v] -> IMapPut (int_of_string n, o, expr k, expr v)
  | List [Atom "mapget"; Atom n; t; Atom x; Atom o; k; d] -> IMapGet (int_of_string n, ety t, x, o, expr k, expr d)
  | List [Atom "maphas"; Atom n; Atom x; Atom o; k] -> IMapHas (int_of_string n, x, o, expr k)
  | List [Atom "mapdel"; Atom n; Atom o; k] -> IMapDel (int_of_string n, o, expr k)
  | List [Atom "slots"; t; Atom o] -> ISlots (ety t, o)                                              (* V68 *)
  | List (Atom "slotop" :: Atom n :: op :: Atom o :: es) ->
      let op = (match op with
        | Atom "resize" -> SoResize | Atom "trunc" -> SoTrunc | Atom "clear" -> SoClear | Atom "emplace" -> SoEmplace
        | Atom "erase" -> SoErase | Atom "mark" -> SoMark | Atom "set" -> SoSet
        | List [Atom "setf"; Atom f] -> SoSetF f | _ -> failwith "bad SlotArray operation") in
      ISlotOp (int_of_string n, op, o, List.map expr es)
  | List (Atom "strop" :: Atom op :: Atom x :: es) -> IStr (op, x, List.map expr es)                  (* V69 *)
  | List (Atom "poolidx" :: t :: Atom x :: Atom o :: es) -> IPoolIdx (ety t, x, o, List.map expr es)
  | List [Atom "safe"; t; Atom s; Atom o; i] -> ISafe (ety t, s, o, expr i)
  | List [Atom "sstore"; Atom s; e] -> ISafeStore (s, expr e)
  | List [Atom "pwrite"; Atom tr; Atom o; i; e] -> IPWrite (tr = "star", o, expr i, expr e)
  | List (Atom "poolmake" :: t :: Atom p :: Atom o :: es) -> IPoolMake (ety t, p, o, List.map expr es)
  | List [Atom "free"; Atom o; List [Atom "name"; Atom p]] -> IFree (o, AName p)
  | List [Atom "free"; Atom o; List [Atom "exp"; e]] -> IFree (o, AExp (expr e))
  | List (Atom "recbuf" :: Atom o :: ks) -> IRecBuf (o, List.map atom ks)
  | List (Atom "recpush" :: Atom o :: List ks :: Atom k :: es) -> IRecPush (o, List.map atom ks, k, List.map expr es)
  | List [Atom "foreach"; Atom site; Atom o; List ks; List hs; d] ->
      IForEach (int_of_string site, o, List.map atom ks,
                List.map (function List [Atom k; Atom r; List b] -> ((k, if r = "@" then "" else r), items b) | _ -> failwith "bad handler") hs,
                (match d with List [Atom "dflt"; List b] -> Some (items b) | _ -> None))
  | List [Atom "readat"; Atom site; Atom o; Atom at; List ks; List hs; d] ->             (* V26 *)
      IRecReadAt (int_of_string site, o, at, List.map atom ks,
                List.map (function List [Atom k; Atom r; List b] -> ((k, if r = "@" then "" else r), items b) | _ -> failwith "bad handler") hs,
                (match d with List [Atom "dflt"; List b] -> Some (items b) | _ -> None))
  | List [Atom "ptraddr"; Atom p; Atom o; i] -> IPtrAddr (TyInt, p, o, expr i)
  | List [Atom "ptraddr"; t; Atom p; Atom o; i] -> IPtrAddr (ety t, p, o, expr i)
  | List [Atom "ptrcopy"; Atom p; Atom q] -> IPtrCopy (TyInt, p, q)
  | List [Atom "ptrcopy"; t; Atom p; Atom q] -> IPtrCopy (ety t, p, q)
  | List [Atom "ptrset"; Atom p; Atom q] -> IPtrSet (TyInt, p, q)
  | List [Atom "ptrset"; t; Atom p; Atom q] -> IPtrSet (ety t, p, q)
  | List [Atom "ptrsetnull"; Atom p] -> IPtrSetNull (TyInt, p)
  | List [Atom "ptrsetnull"; t; Atom p] -> IPtrSetNull (ety t, p)
  | List [Atom "store"; Atom p; e] -> IStore (p, expr e)
  | List [Atom "write"; Atom o; i; e] -> IWrite (o, expr i, expr e)
  | List [Atom "trunc"; Atom o; e] -> ITrunc (o, expr e)
  | List [Atom "clear"; Atom o] -> IClear o
  | List [Atom "if"; c; List t; List f] -> IIf (expr c, items t, items f)
  | List [Atom "for"; Atom k; n; Atom post; List b] -> IFor (k, expr n, post = "post", items b)
  | List [Atom "while"; c; List b] -> IWhile (expr c, items b)
  | List [Atom "arrowset"; Atom p; Atom f; e] -> IArrowSet (p, f, expr e)
  | List [Atom "writef"; Atom o; i; Atom f; e] -> IWriteF (o, expr i, f, expr e)
  | List [Atom "ptrfield"; t; Atom q; Atom p; Atom f] -> IPtrField (ety t, q, p, f)
  | List [Atom "ptraddrf"; t; Atom q; Atom o; i; Atom f] -> IPtrAddrF (ety t, q, o, expr i, f)
  | List (Atom "local" :: Atom s :: Atom x :: args) -> ILocal (s, x, List.map arg args)
  | List (Atom "call" :: Atom site :: c :: (Atom ("bool" | "none") | List _ as d) :: args)
    when (match c with List _ -> true | _ -> false) -> ICall (int_of_string site, callee c, dst d, List.map arg args)
  | List (Atom "call" :: Atom site :: Atom g :: args) -> ICall (int_of_string site, CFree g, DBool, List.map arg args)
  | List [Atom "fail"] -> IFail
  | List [Atom "throw"; Atom site; t; e] ->                                       (* V36: topstack::fail<E>(e); *)
      ICall (int_of_string site, CFree (ft_fail_nm (ety t)), DNone, [AExp (expr e)])
  | List (Atom "catch" :: Atom site :: t :: Atom x :: Atom g :: args) ->         (* V36: auto x = catch_from<E>(g, ...); *)
      ICall (int_of_string site, CFree (ft_catch_nm (ety t)), DAuto x, AName g :: List.map arg args)
  | List [Atom "ret"; a] -> IRet (arg a)
  | List [Atom "objcopy"; Atom st; Atom a; Atom b] -> IObjCopy (st, a, b)
  | List [Atom "objset"; Atom st; Atom a; Atom b] -> IObjSet (st, a, b)
  | List [Atom "divck"; Atom m; Atom x; a; Atom b] -> IDivCk (m = "rem", x, expr a, b)
  | List (Atom "lit" :: Atom x :: codes) -> ILit (x, text codes)
  | List (Atom "view" :: Atom x :: codes) -> IView (x, text codes)          (* V43 *)
  | List (Atom "arr" :: t :: Atom x :: Atom n :: es) -> IArr (ety t, x, int_of_string n, List.map expr es)
  | List [Atom "ptrload"; t; Atom d; Atom q; e] -> IPtrLoad (ety t, d = "decl", q, expr e)
  | List [Atom "break"] -> IBreak
  | List [Atom "continue"] -> IContinue
  | List [Atom "island"; Atom k; List (Atom "decls" :: ds); List (Atom "outs" :: os)] ->
      IIsland (int_of_string k, List.map atom ds, List.map atom os)
  (* V21 *)
  | List [Atom "range"; t; Atom m; Atom x; Atom o; List b] -> IRange (ety t, m = "cref", x, o, items b)
  | List [Atom "move"; t; Atom d; Atom src] -> IMove (ety t, d, src)
  | List [Atom "alias"; Atom c; t; Atom x; Atom y] -> IAlias (c = "const", ety t, x, y)
  | List [Atom "lam"; Atom f; Atom dflt; List (Atom "caps" :: caps); List (Atom "params" :: ps); k; List b] ->
      ILam (f, int_of_string dflt,
            List.map (function List [p; Atom e] -> (param p, e = "explicit") | _ -> failwith "bad capture") caps,
            List.map param ps, fkind k, items b)
  | List (Atom "clos" :: Atom x :: Atom g :: es) -> IClos (x, g, List.map expr es)
  | List [Atom "fnptr"; Atom c; Atom f; k; List (Atom "pts" :: pts); List (Atom "cands" :: cs); i] ->
      IFnPtr (c = "const", f, fkind k, List.map ety pts, List.map atom cs, fpinit i)
  | List [Atom "fnset"; Atom f; i] -> IFnSet (f, fpinit i)
  | List [Atom "recedit"; Atom site; Atom o; List ks; List hs] ->
      IRecEdit (int_of_string site, o, List.map atom ks,
                List.map (function List [Atom k; Atom r; List b] -> ((k, if r = "@" then "" else r), items b) | _ -> failwith "bad handler") hs)
  | List [Atom "recmark"; Atom o; Atom m; List ks] -> IRecMark (o, m, List.map atom ks)
  | List [Atom "rectrunc"; Atom o; Atom m; List ks] -> IRecTrunc (o, m, List.map atom ks)
  | List [Atom "recclear"; Atom o; List ks] -> IRecClear (o, List.map atom ks)
  | _ -> failwith "bad item"

and fpinit = function
  | List [Atom "fpname"; Atom g] -> FPName g
  | List [Atom "fpcond"; c; Atom g1; Atom g2] -> FPCond (expr c, g1, g2)
  | _ -> failwith "bad function pointer value"

and param = function
  | List [Atom "val"; t; Atom x] -> PVal (ety t, x)
  | List [Atom "ref"; t; Atom x] -> PRef (ety t, x)
  | List [Atom "ptr"; t; Atom x] -> PPtr (ety t, x)
  | List [Atom "buf"; t; Atom x] -> PBuf (ety t, x)
  | List [Atom "pool"; t; Atom x] -> PPool (ety t, x)
  | List [Atom "view"; Atom x] -> PView x                                   (* V43 *)
  | List [Atom "map"; k; v; Atom x] -> PMap (ety k, ety v, x)                (* V65 *)
  | List [Atom "slots"; t; Atom x] -> PSlots (ety t, x)                      (* V68 *)
  | List [Atom "struct"; Atom s; Atom x] -> PStruct (s, x)
  | List [Atom "objv"; Atom s; Atom x] -> PObjV (s, x)
  | List [Atom "fnp"; rk; List (Atom "pts" :: ts); Atom x] -> PFn (fkind rk, List.map ety ts, x)   (* V23 *)
  | _ -> failwith "bad parameter"

and fkind = function
  | Atom "root" -> FRoot | Atom ("helper" | "bool") -> FBool | Atom "void" -> FVoid
  | Atom "int" -> FVal TyInt | Atom "char" -> FVal TyChar | List [Atom "val"; t] -> FVal (ety t)
  | List [Atom "ptr"; t] -> FPtrT (ety t)
  | List [Atom "obj"; Atom s] -> FObj s
  | Atom "clos" -> FClos
  | _ -> failwith "bad function kind"

let fdecl = function
  | List [Atom "scalar"; t; Atom f; e] -> FScalar (ety t, f, expr e)
  | List [Atom "ptr"; t; Atom f] -> FPtr (ety t, f)
  | List [Atom "buf"; t; Atom f] -> FBuf (ety t, f)
  | List [Atom "slots"; t; Atom f] -> FSlots (ety t, f)                      (* V68 *)
  | List [Atom "text"; t; Atom f] -> FText (ety t, f)
  | List [Atom "arrf"; t; lt; Atom f] -> FArrF (ety t, ety lt, f)
  | List (Atom "arrfield" :: t :: Atom f :: Atom n :: es) -> FArr (ety t, f, int_of_string n, List.map expr es)   (* V34 *)
  | List [Atom "fnfield"; rk; List (Atom "pts" :: ts); Atom f; Atom g] -> FFn (fkind rk, List.map ety ts, f, g)   (* V23 *)
  | List [Atom "struct"; Atom st; Atom f] -> FStruct (st, f)
  | List [Atom "base"; Atom b] -> FBase b                       (* V26 *)
  | List (Atom "link" :: Atom w :: Atom o :: t :: Atom f :: slf) ->
      let w = match w with "32" -> W32 | "16" -> W16 | "8" -> W8 | _ -> failwith "bad link width" in
      let o = match o with "opt" -> true | "req" -> false | _ -> failwith "bad link kind" in
      let slf = match slf with [] -> false | [Atom "self"] -> true | _ -> failwith "bad link default" in   (* V26 *)
      FLink (w, o, ety t, f, slf)
  | _ -> failwith "bad field"

let fn_ = function
  | List (Atom "fn" :: Atom name :: kind :: List (Atom "params" :: ps) :: List body :: rest) ->
      let rl, ret = match rest with
        | [] -> [], ANull
        | [List [Atom "ret"; List [Atom "@"; Atom l; a]]] -> (if !marking && l <> "0" then [mark_line (int_of_string l)] else []), arg a
        | [List [Atom "ret"; a]] -> [], arg a | _ -> failwith "bad return" in
      { fn_name = name; fn_kind = fkind kind; fn_params = List.map param ps; fn_body = items body @ rl; fn_ret = ret }
  | _ -> failwith "bad function"

let sdecl = function
  | List (Atom "struct" :: Atom s :: (List (Atom "fields" :: fields) :: parts)) ->
      let d = ref { sd_name = s; sd_fields = List.map fdecl fields; sd_ctor = None; sd_dtor = None; sd_methods = [] } in
      List.iter (function
        | List [Atom "ctor"; f] -> d := { !d with sd_ctor = Some (fn_ f) }
        | List [Atom "dtor"; List b] -> d := { !d with sd_dtor = Some (items b) }
        | List (Atom "methods" :: ms) -> d := { !d with sd_methods = List.map fn_ ms }
        | _ -> failwith "bad struct part") parts;
      !d
  | List (Atom "struct" :: Atom s :: fields) ->
      { sd_name = s; sd_fields = List.map fdecl fields; sd_ctor = None; sd_dtor = None; sd_methods = [] }
  | _ -> failwith "bad struct"

let targ = function
  | List [Atom "type"; t] -> TAType (ety t)
  | List [Atom "val"; Atom z] -> TAVal (zz z)
  | List [Atom "lam"; Atom h] -> TALam h
  | _ -> failwith "bad template argument"
let tmpl = function
  | List [Atom "tmpl"; List (Atom "tparams" :: ps); f; List (Atom "insts" :: is)] ->
      { tm_params = List.map (function List [Atom "type"; Atom n] -> (n, None)
                                     | List [Atom "val"; t; Atom n] -> (n, Some (ety t))
                                     | _ -> failwith "bad template parameter") ps;
        tm_fn = fn_ f;
        tm_insts = List.map (function List a -> List.map targ a | _ -> failwith "bad instantiation") is }
  | _ -> failwith "bad template"
let stmpl = function
  | List [Atom "stmpl"; List (Atom "tparams" :: ps); d; List (Atom "insts" :: is)] ->
      { stm_params = List.map (function List [Atom "type"; Atom n] -> (n, None)
                                      | List [Atom "val"; t; Atom n] -> (n, Some (ety t))
                                      | _ -> failwith "bad template parameter") ps;
        stm_decl = sdecl d;
        stm_insts = List.map (function List a -> List.map targ a | _ -> failwith "bad instantiation") is }
  | _ -> failwith "bad struct template"
let gdecl = function
  | List [Atom "global"; Atom sp; Atom c; t; Atom x; e] ->
      { gl_spell = int_of_string sp; gl_const = (c = "const"); gl_t = ety t; gl_name = x; gl_init = expr e }
  | _ -> failwith "bad global"

let file = function
  | List (Atom "file" :: List (Atom "structs" :: ss) :: List (Atom "fns" :: fs) :: extra) ->
      let tms = List.concat_map (function List (Atom "tmpls" :: l) -> List.map tmpl l | _ -> []) extra
      and gls = List.concat_map (function List (Atom "globals" :: l) -> List.map gdecl l | _ -> []) extra
      and sts = List.concat_map (function List (Atom "stmpls" :: l) -> List.map stmpl l | _ -> []) extra in
      { fl_structs = List.map sdecl ss; fl_fns = List.map fn_ fs; fl_tmpls = tms; fl_globals = gls; fl_stmpls = sts }
  | List [Atom "root"; Atom name; List params; List body] ->
      { fl_structs = [];
        fl_fns = [ { fn_name = name; fn_kind = FRoot;
                     fn_params = List.map (fun p -> PVal (TyInt, atom p)) params;
                     fn_body = items body; fn_ret = ANull } ];
        fl_tmpls = []; fl_globals = []; fl_stmpls = [] }
  | _ -> failwith "bad file"

let read_file f = let ic = open_in_bin f in let s = really_input_string ic (in_channel_length ic) in close_in ic; s
let write_file f s = let oc = open_out_bin f in output_string oc s; close_out oc

let outcome_name = function Normal _ -> "normal" | OFault -> "fault" | OAbort -> "abort" | OOF -> "fuel"

(* does the pointer check have anything to do? *)
let rec ptr_expr e = match e with
  | EDeref _ | EIdx _ -> true
  | EAdd (a, b) | ELt (a, b) | EAnd (a, b) | EArith (_, a, b) | EWrap (_, a, b) | EQuot (_, a, b) | EFits (_, a, b)
  | EBin (_, a, b) | EBits (_, a, b) | EShift (_, _, a, b) | EFl (_, a, b) -> ptr_expr a || ptr_expr b
  | ENot a | ELin (_, _, a) | EMod (_, _, a) | EIndex (_, a) -> ptr_expr a
  | _ -> false
let rec follows_pointers s = match s with
  | SStore _ | SPtrLoad _ | SLinkStore _ -> true
  | SSeq (a, b) -> follows_pointers a || follows_pointers b
  | SIf (c, a, b) -> ptr_expr c || follows_pointers a || follows_pointers b
  | SWhile (c, b) -> ptr_expr c || follows_pointers b
  | SOwner (_, _, _, b) | SInputOr (_, b) -> follows_pointers b
  | SCallF (_, args, _, _, b) -> List.exists (fun x -> ptr_expr (snd x)) args || follows_pointers b
  | SRecur (args, _) -> List.exists (fun x -> ptr_expr (snd x)) args
  | SAssign (_, e) | SAlloc (_, _, e) | SAddr (_, _, e) | STruncate (_, e) -> ptr_expr e
  | SWriteIdx (_, a, b) -> ptr_expr a || ptr_expr b
  | _ -> false
(* what the verifier waits for a file's direct proof, in seconds of processor time (certify.py) *)
let budget = match Sys.getenv_opt "TOPSTACK_PROOF_SECONDS" with
  | Some x -> (try float_of_string x with _ -> 300.) | None -> 300.

(* V94, untrusted: the first condition of [dl_ok] that a file with a heap_delete misses *)
let dl_why found f =
  let ds = List.sort_uniq compare (List.concat_map (fun h -> List.map (pt_of (fn_ptrs h)) (List.concat_map dl_names h.fn_body)) (all_fns f)) in
  let nm t = match t with TyStruct s -> s | _ -> "the type" in
  let scopes b = List.length (List.filter (fun it -> match it with IScope _ -> true | _ -> false) b) in
  if List.mem None ds then if not found then None else Some "each pointer that is deleted to have one type: two pointers of one name have different types in a function"
  else
    let ds = List.filter_map Fun.id ds in
    let bad_t = List.find_opt (fun t -> match dl_fields f.fl_structs t with Some (_ :: _) -> false | _ -> true) ds in
    let root_ptr h = h.fn_kind = FRoot && List.exists (fun q -> match q with PPtr _ | PStruct _ | PObjV _ | PBuf (TyStruct _, _) | PSlots _ | PPool _ -> true | _ -> false) h.fn_params in
    match bad_t with
    | Some (TyStruct _ as t) when found -> Some (Printf.sprintf "`%s` to be a plain struct of numbers, Str and pointers: no methods, constructor, destructor, buffers or nested structs" (nm t))
    | Some _ -> None
    | None ->
        match List.find_opt root_ptr (all_fns f) with
        | Some h -> Some (Printf.sprintf "the root `%s` to take no pointers, objects or buffers of structs: they come from outside, and what they point to may not be heap_new's" h.fn_name)
        | None ->
          match List.find_opt (fun h -> let root = h.fn_kind = FRoot in
              (root && scopes h.fn_body > 1) || List.exists (dl_bad ds root) (List.filter (fun it -> not (root && scopes [it] > 0)) h.fn_body)) (all_fns f) with
          | Some h -> Some (Printf.sprintf "every `%s` to come from topstack::heap_new under the root's one topstack::Scope: no local, buffer element, Escape or make, no Scope inside a loop or block of the root, and no lambda or handler (see `%s`)" (String.concat "`, `" (List.map nm ds)) h.fn_name)
          | None -> if dl_ok f ds && dl_cd f ds then Some "no constructor or destructor that deletes or makes such an object, itself or in a function it calls" else if dl_ok f ds then Some "no topstack::heap_new of such an object, nor a call that makes one, under a Scope that a function opens for itself, and each pointer given to heap_new to be a variable or nullptr" else Some "no templates and no Ref or Link8 fields in the file"

(* untrusted, for messages: what the careful search cannot show; [None]: it did not end. V92: with
   what is stored in the buffers, what is left is often less. *)
let left_open pt fl p =
  match Search.search Search.careful pt fl p (Sys.time () +. budget *. 0.5) with
  | None -> None
  | Some ([], _) -> Some []
  | Some (l, _) ->
    let l = List.sort_uniq compare l in
    (match Search.search Search.careful pt (fst fl, Search.tracked p) p (Sys.time () +. budget *. 0.2) with
     | Some (l', _) -> let l' = List.sort_uniq compare l' in Some (if List.length l' < List.length l then l' else l)
     | None -> Some l)

let () =
  match Array.to_list Sys.argv with
  | _ :: "debug" :: prog :: [] ->
      (* untrusted: which root fails to inline, or fails wf *)
      let f0 = file (parse (read_file prog)) in
      let f = match desugar_file f0 with Some f' -> f' | None -> (print_endline "desugar failed"; f0) in
      Printf.printf "sites_ok=%b\n" (sites_ok f);
      List.iter (fun rt -> if rt.fn_kind = FRoot then begin
          let n = names f rt in
          let pre a b = String.length a <= String.length b && String.sub b 0 (String.length a) = a in
          let kk = kinds_list [] (root_body f rt) in
          let miss = List.filter (fun x -> (match nk_of kk x with NText _ -> false | _ -> true) && not (List.exists (fun m -> m = x || pre (x ^ ".") m || pre (x ^ "->") m) n))
                       (List.concat_map item_names (root_body f rt)) in
          Printf.printf "names_closed %s: missing [%s]\n" rt.fn_name (String.concat ", " (List.sort_uniq compare miss)) end) f.fl_fns;
      List.iter (fun h -> if h.fn_kind = FRoot then
        Printf.printf "%s inline=%b wf=%b\n" h.fn_name (inline_root f h <> None) (wf [] (elab_root f h))) f.fl_fns;
      List.iter (fun h -> Printf.printf "fn %s chk=%b\n" h.fn_name (chk_fn f.fl_structs f.fl_fns None h)) f.fl_fns
  | _ :: "elab" :: prog :: rname :: [] ->
      (* untrusted: the elaborated statement of a root, roughly (debugging) *)
      let f0 = file (parse (read_file prog)) in
      let f = match desugar_file f0, lazy (desugar_file (with_any_div f0)) with
        | Some f', _ when check_file f0 -> f' | _, lazy (Some f') -> f' | Some f', _ -> f' | _ -> failwith "desugar failed" in
      let rt = List.find (fun h -> h.fn_name = rname) f.fl_fns in
      let ns = names f rt in
      let nm v = try List.nth ns v with _ -> "?" ^ string_of_int v in
      let op = function AAdd -> "+" | ASub -> "-" | AMul -> "*" in
      let rec ex = function
        | EConst z -> Zbig.to_string z | EVar x -> nm x
        | EAdd (a, b) -> "(" ^ ex a ^ " + " ^ ex b ^ ")" | ELt (a, b) -> "(" ^ ex a ^ " < " ^ ex b ^ ")"
        | ENot a -> "!" ^ ex a | EAnd (a, b) -> "(" ^ ex a ^ " && " ^ ex b ^ ")"
        | ELen o -> "len(" ^ nm o ^ ")" | EIndex (o, i) -> nm o ^ "[" ^ ex i ^ "]"
        | EDeref p -> "*" ^ nm p | ENotNull p -> nm p ^ "!=null" | EPtrVal p -> "id(" ^ nm p ^ ")"
        | EWrap (o, a, b) -> "wrap32(" ^ ex a ^ " " ^ op o ^ " " ^ ex b ^ ")"
        | EArith (o, a, b) -> "checked(" ^ ex a ^ " " ^ op o ^ " " ^ ex b ^ ")"
        | EFits (o, a, b) -> "fits32(" ^ ex a ^ " " ^ op o ^ " " ^ ex b ^ ")"
        | EMod (lo, m, a) -> "mod[" ^ Zbig.to_string lo ^ "," ^ Zbig.to_string m ^ "](" ^ ex a ^ ")"
        | EBin (o, a, b) -> "(" ^ ex a ^ " " ^ op o ^ ". " ^ ex b ^ ")"
        | ELin (k, m, a) -> "(" ^ Zbig.to_string k ^ "*" ^ ex a ^ " + " ^ Zbig.to_string m ^ ")"
        | EQuot (r, a, b) -> "(" ^ ex a ^ (if r then " % " else " / ") ^ ex b ^ ")"
        | EBits (_, a, b) -> "bits(" ^ ex a ^ ", " ^ ex b ^ ")" | EShift (l, _, a, b) -> "(" ^ ex a ^ (if l then " << " else " >> ") ^ ex b ^ ")"
        | EFl (_, a, b) -> "fl(" ^ ex a ^ ", " ^ ex b ^ ")" | EIdx (o, p) -> "idx(" ^ nm o ^ ", " ^ nm p ^ ")" in
      let rec st ind s = let p = String.make ind ' ' in match s with
        | SSkip -> ()
        | SSeq (a, b) -> st ind a; st ind b
        | SIf (c, a, b) -> Printf.printf "%sif %s\n" p (ex c); st (ind + 2) a; if b <> SSkip then (Printf.printf "%selse\n" p; st (ind + 2) b)
        | SWhile (c, b) -> Printf.printf "%swhile %s\n" p (ex c); st (ind + 2) b
        | SAssign (x, e) -> Printf.printf "%s%s := %s\n" p (nm x) (ex e)
        | SInput x -> Printf.printf "%sinput %s\n" p (nm x)
        | SInputOr (x, b) -> Printf.printf "%sinput %s or\n" p (nm x); st (ind + 2) b
        | SCallF (fr, args, res, dst, b) ->
            Printf.printf "%scallf frame=[%s] args=[%s] res=%s dst=%s\n" p (String.concat "," (List.map nm fr))
              (String.concat "; " (List.map (fun (x, e) -> nm x ^ "=" ^ ex e) args)) (nm res) (nm dst); st (ind + 4) b
        | SRecur (args, dst) -> Printf.printf "%srecur args=[%s] dst=%s\n" p (String.concat "; " (List.map (fun (x, e) -> nm x ^ "=" ^ ex e) args)) (nm dst)
        | SOwner (o, k, ps, b) -> Printf.printf "%sowner %s %s phys%d\n" p (nm o) (match k with KRegion -> "region" | KBuffer -> "buffer") ps; st (ind + 2) b
        | SAlloc (q, o, e) -> Printf.printf "%s%s := push %s %s\n" p (nm q) (nm o) (ex e)
        | SAddr (q, o, e) -> Printf.printf "%s%s := &%s[%s]\n" p (nm q) (nm o) (ex e)
        | SWriteIdx (o, i, e) -> Printf.printf "%s%s[%s] = %s\n" p (nm o) (ex i) (ex e)
        | STruncate (o, e) -> Printf.printf "%struncate %s %s\n" p (nm o) (ex e)
        | SStop -> Printf.printf "%sstop\n" p | SIsland _ -> Printf.printf "%sisland\n" p
        | SCopy (a, b) -> Printf.printf "%s%s := ptr %s\n" p (nm a) (nm b) | SNull a -> Printf.printf "%s%s := null\n" p (nm a)
        | SStore (a, e) -> Printf.printf "%s*%s = %s\n" p (nm a) (ex e)
        | SPtrLoad (a, e, _) -> Printf.printf "%s%s := cell %s\n" p (nm a) (ex e)
        | SLinkStore (a, b) -> Printf.printf "%s*%s = link %s\n" p (nm a) (nm b) in
      st 0 (elab_root f rt)
  | _ :: "dsdebug" :: prog :: [] ->
      (* untrusted: which step of the V21 rewriting fails *)
      let f = file (parse (read_file prog)) in
      let ss = f.fl_structs in
      Printf.printf "tmpls_ok=%b\n" (List.for_all (tmpl_ok ss) f.fl_tmpls);
      List.iter (fun tm -> List.iter (fun a -> Printf.printf "inst %s %b\n" tm.tm_fn.fn_name (instantiate f.fl_fns tm a <> None)) tm.tm_insts) f.fl_tmpls;
      let insts = List.concat_map (fun tm -> List.filter_map (fun a -> Option.map fst (instantiate f.fl_fns tm a)) tm.tm_insts) f.fl_tmpls in
      let fs1 = f.fl_fns @ insts in
      let gm = List.map (fun g -> g.gl_name) (List.filter (fun g -> not g.gl_const) f.fl_globals) in
      let ad = fp_addrs ss fs1 and fsg = fp_fields ss in
      List.iter (fun h -> Printf.printf "ds_fn %s %b\n" h.fn_name (is_factory h || ds_fn ss fs1 ad fsg gm h.fn_name [] h <> None)) fs1;
      List.iter (fun h -> Printf.printf "ds_factory %s %b\n" h.fn_name (ds_factory ss fs1 ad fsg gm h <> None)) fs1;
      List.iter (fun g -> Printf.printf "global %s const_val=%b\n" g.gl_name (const_val g <> None)) f.fl_globals
  | _ :: "emit" :: prog :: outdir :: [] ->
      let f0 = file (parse (read_file prog)) in
      List.iter (fun d -> write_file (Filename.concat outdir ("struct_" ^ d.sd_name ^ ".cpp")) (print_cpp_struct f0.fl_structs d)) f0.fl_structs;
      List.iter (fun h -> write_file (Filename.concat outdir ("fn_" ^ h.fn_name ^ ".cpp")) (print_cpp_fn f0 h)) f0.fl_fns;
      List.iter (fun t -> write_file (Filename.concat outdir ("tmpl_" ^ t.tm_fn.fn_name ^ ".cpp")) (print_cpp_tmpl f0 t)) f0.fl_tmpls;
      List.iter (fun t -> write_file (Filename.concat outdir ("stmpl_" ^ t.stm_decl.sd_name ^ ".cpp")) (print_cpp_stmpl f0.fl_structs t)) f0.fl_stmpls;
      List.iter (fun g -> write_file (Filename.concat outdir ("global_" ^ g.gl_name ^ ".cpp")) (print_cpp_global g)) f0.fl_globals;
      let ds = desugar_file f0 in
      let strict = check_file f0 in
      let dds0 = if strict then ds else desugar_file (with_any_div f0) in
      let f = match ds, dds0 with Some f', _ | None, Some f' -> f' | None, None -> f0 in
      write_file (Filename.concat outdir "mirror.goose") (print_goose f);
      (* V74: the same without [checkfree]: Goose then vouches for the pointers only *)
      (match split_file f0 with
       | Some fs -> write_file (Filename.concat outdir "mirror_idx.goose") (idx_mirror fs) | None -> ());
      (* V67: a divisor the static rule does not cover: then only the direct proof counts *)
      let ok = strict || check_file_div f0 in
      print_endline (if strict then "CHECK_OK" else if ok then "CHECK_DIRECT" else "CHECK_FAIL");
      let dds = dds0 in
      if not ok && dds = None then begin
        (* untrusted: which function's rewriting fails *)
        let ss = f0.fl_structs in
        let insts = List.concat_map (fun tm -> List.filter_map (fun a -> Option.map fst (instantiate f0.fl_fns tm a)) tm.tm_insts) f0.fl_tmpls in
        let fs1 = f0.fl_fns @ insts in
        let gm = List.map (fun g -> g.gl_name) (List.filter (fun g -> not g.gl_const) f0.fl_globals) in
        let ad = fp_addrs ss fs1 and fsg = fp_fields ss in
        let bad = List.filter (fun h -> not (is_factory h) && ds_fn ss fs1 ad fsg gm h.fn_name [] h = None) fs1
                  @ List.filter (fun h -> ds_factory ss fs1 ad fsg gm h = None) fs1 in
        let v36why = "topstack::fail or catch_from is used in a way the verifier cannot rewrite: fail may be called \
only in a free function that is not the root and is not a template or method; such a function, and any that \
calls it, must return void or a plain value (not a struct) and be reached from the root only through \
catch_from; every fail and catch_from in a file must use one error type, an integer or bool; a call of such a \
function must be a statement of its own or `x = f(...)` / `T x = f(...)`, not part of a larger expression; and \
such a function may not hold a SlotPool, scratch area, record buffer, text view, lambda or a value whose type \
has a destructor, since fail skips destructors" in
        let has_sub t u = let n = String.length t and m = String.length u in
          let rec go i = i + m <= n && (String.sub t i m = u || go (i + 1)) in go 0 in
        let v38why = "a pointer to a local is re-pointed (`p = &y;`) in a way the verifier cannot rewrite: \
it must point to locals of a number or bool type, not structs; every local it points to must be declared before the \
pointer, in the same block or an outer one; and the pointer may only be read (`*p`) or written (`*p = e;`), not \
copied, passed on, compared or returned" in
        let v39bad = List.exists (fun st -> List.exists (fun args ->
            List.length args = List.length st.stm_params &&
            List.exists2 (fun (p, k) a -> k = None && (match a with TAType t -> is_scalar t | _ -> false)
                            && List.exists (function FStruct (s, _) -> s = p | _ -> false) st.stm_decl.sd_fields)
              st.stm_params args) st.stm_insts) f0.fl_stmpls in
        let v39why = "a struct template's field `T f;` (no initializer) is filled with a number type: it would be left unset. Fill T with a struct, or write the field as `T f{};` (zero for a number)" in
        let slot_ty = List.find_map (fun st -> List.find_map (function
            | FSlots (t, _) when sl_flds f0.fl_structs t = None -> Some t | _ -> None) st.sd_fields) f0.fl_structs in
        let rec slot_it b = List.find_map (function
            | ISlots (t, _) when sl_flds f0.fl_structs t = None -> Some t
            | IIf (_, t, f) -> (match slot_it t with None -> slot_it f | x -> x)
            | IFor (_, _, _, b) | IWhile (_, b) -> slot_it b | _ -> None) b in
        let slot_bad = match slot_ty with Some t -> Some t | None -> List.find_map (fun h -> slot_it h.fn_body) f0.fl_fns in
        let why = if ft_file f0 = None then v36why
                  else if slot_bad <> None then
                    "SlotArray<" ^ (match slot_bad with Some (TyStruct s) -> s | _ -> "T") ^ ">: its items must be numbers, bools or chars, \
or a struct whose fields are all of those, each with a literal initial value, and that has no constructor or destructor"
                  else if v39bad then v39why
                  else if has_sub (read_file prog) "(ptrre " then v38why else "a form could not be rewritten: a conditional (?:) on the right of && or ||, or in a loop's \
condition (compute it into a variable first); a range for whose body grows, shrinks, moves or passes on its buffer; \
a moved-from buffer named again, or one not declared earlier in the same block; a lambda with a value result \
whose body does not end with return; a function pointer set to a function of another kind; or a call of the \
function's own recursive group inside an expression that also reads one of its references; \
a SafePtr dereferenced only sometimes (the right operand of && or ||) or in a loop's condition; a pool of Tracked \
values passed to a call; a make_index result assigned again or passed by reference; or a SafePtr made from a slot \
not named by a make_index result; or a RecordBuf both marked and edited" in
        (* V23: the file-level conditions first *)
        let badg = List.filter (fun g -> not (gl_kind_ok ss g)) f0.fl_globals in
        let fsg2 = fp_fields ss in
        let clash = List.filter (fun (f, (rk, pts)) -> List.exists (fun (f', (rk', pts')) ->
                      f = f' && sig_name rk pts <> sig_name rk' pts') fsg2) fsg2 in
        (* V24: a lambda a template instance cannot take *)
        let badl = List.concat_map (fun tm -> List.filter_map (fun a ->
                       if List.exists (function TALam _ -> true | _ -> false) a && instantiate f0.fl_fns tm a = None
                       then Some (tm.tm_fn.fn_name, List.filter_map (function TALam h -> Some h | _ -> None) a) else None) tm.tm_insts) f0.fl_tmpls in
        (match badl with
         | (g, h :: _) :: _ ->
             let v = match String.index_opt h '$' with Some i -> String.sub h (i + 1) (String.length h - i - 1) | None -> h in
             Printf.printf "DIAG\t\t0\tthe template `%s` cannot take the lambda `%s`: a lambda passed to a template is declared once in the calling function, and a mutable lambda is passed by reference (`F&`), since a copy would have its own state\n" g v
         | _ -> ());
        (* V25: a declaration without an initializer that some path reads first *)
        let rec uninit_bad (b : item list) : string option =
          match b with
          | [] -> None
          | IVar (_, x, XVar u) :: r when u = "$uninit" && not (uninit_ok x r) -> Some x
          | it :: r ->
              let inner = match it with
                | IIf (_, t, f) -> (match uninit_bad t with Some x -> Some x | None -> uninit_bad f)
                | IFor (_, _, _, b) | IWhile (_, b) -> uninit_bad b
                | _ -> None in
              (match inner with Some x -> Some x | None -> uninit_bad r) in
        let ub = List.filter_map (fun h -> Option.map (fun x -> (h.fn_name, x)) (uninit_bad h.fn_body)) bad in
        (match ub with
         | (g, x) :: _ -> Printf.printf "DIAG\t%s\t0\t`%s` is declared without an initializer, and not every path assigns it before it is read: the first statement after the declaration that names it must assign it (or be an if that assigns it in both branches). Initialize it, or assign it right away\n" g x
         | [] ->
        (* V26: a derived struct that cannot be flattened *)
        let badi = if inherit_structs f0.fl_structs [] = None then
                     List.find_opt (fun d -> match d.sd_fields with FBase _ :: _ -> true | _ -> false) f0.fl_structs
                   else None in
        (* V26: a RecordBuf offset used other than as read_at allows *)
        let badr = if rd_file f0 = None then
                     List.find_opt (fun h -> rd_fn h = None) (f0.fl_fns @ List.concat_map (fun d -> d.sd_methods) f0.fl_structs)
                   else None in
        (* V29, V30: topstack::make in a function or lambda that cannot report failure (hn_file refuses it) *)
        let badmk = List.find_opt mk_fn_bad (all_fns f0) in
        (match badmk with
         | Some h ->
           (* the line of the first such make in it (untrusted, a report) *)
           let rec first nf = function
             | [] -> None
             | (IPtrMake _ as it) :: r -> if nf then Some it else first nf r
             | it :: r ->
               let inner = match it with
                 | IIf (_, t, f) -> (match first nf t with Some x -> Some x | None -> first nf f)
                 | IFor (_, _, _, b) | IWhile (_, b) | IGuard (_, b) | IReadOr (_, b) | IRec (_, _, _, _, _, b)
                 | IRange (_, _, _, _, b) -> first nf b
                 | ILam (_, _, _, _, rk, b) -> first (fkind_nofail rk) b
                 | IForEach (_, _, _, hs, d) | IRecReadAt (_, _, _, _, hs, d) ->
                   List.fold_left (fun acc ((_, _), b) -> match acc with Some _ -> acc | None -> first nf b)
                     (match d with Some b -> first nf b | None -> None) hs
                 | IRecEdit (_, _, _, hs) ->
                   List.fold_left (fun acc ((_, _), b) -> match acc with Some _ -> acc | None -> first nf b) None hs
                 | _ -> None in
               (match inner with Some x -> Some x | None -> first nf r) in
           let ln = match first (fkind_nofail h.fn_kind) h.fn_body with Some it -> (try List.assq it !lines with Not_found -> 0) | None -> 0 in
           Printf.printf "DIAG\t%s\t%d\tallocating with topstack::make is not allowed in a void or value function (or such a lambda): it can return early, and these functions cannot report failure. Do it in a root or a bool helper, or use topstack::heap_new, which never fails\n" h.fn_name ln
         | None ->
        (* V27, V30: topstack::heap_new or heap_delete outside what hn_file allows *)
        if hn_file f0 = None then begin
          let pats = List.map (fun tm -> (tparams tm.tm_params, tm.tm_fn)) f0.fl_tmpls
                     @ List.concat_map (fun st -> List.map (fun h -> (tparams st.stm_params, h)) (sd_fns st.stm_decl)) f0.fl_stmpls in
          let plainf = List.map (fun h -> ([], h)) (f0.fl_fns @ List.concat_map sd_fns f0.fl_structs) in
          (* V50: which heap_delete fails, and which part of hd_blk's rule (untrusted, a report;
             it walks the blocks as hd_blk does and tests the same conditions in the same order) *)
          let hd_why ss tps body =
            let ln it = try List.assq it !lines with Not_found -> 0 in
            let ( |? ) a b = match a with Some _ -> a | None -> Lazy.force b in
            let rec made p b = List.exists (fun it -> match it with
              | IHeapNew (_, q, _, _) | IEscNew (_, q, _, _) -> q = p
              | IIf (_, t, f) -> made p t || made p f
              | IFor (_, _, _, bb) | IWhile (_, bb) | IGuard (_, bb) | IReadOr (_, bb) | IRec (_, _, _, _, _, bb)
              | IRange (_, _, _, _, bb) | ILam (_, _, _, _, _, bb) -> made p bb
              | IForEach (_, _, _, hs, d) | IRecReadAt (_, _, _, _, hs, d) ->
                List.exists (fun ((_, _), bb) -> made p bb) hs || (match d with Some bb -> made p bb | None -> false)
              | IRecEdit (_, _, _, hs) -> List.exists (fun ((_, _), bb) -> made p bb) hs
              | _ -> false) b in
            let rec blk pre b = match b with
              | [] -> None
              | (IHeapDel p as it) :: r ->
                (match hd_find p pre [] with
                 | None when made p body -> Some (it, Printf.sprintf "`%s` was made by topstack::heap_new in an enclosing block, not in this one. heap_delete frees only a pointer made earlier in its own block; leave the delete out and the Scope frees the object" p)
                 | None -> Some (it, Printf.sprintf "`%s` was not made by topstack::heap_new (or declared as a topstack::Escape<T>) in this function: heap_delete frees only such a pointer, not a parameter, another pointer or a variable's address" p)
                 | Some (t, mid) ->
                   if not (hd_ty ss tps t) then
                     Some (it, Printf.sprintf "`%s` points to a struct that is not plain (it has a destructor); such an object is freed when its Scope ends, so leave out the delete" p)
                   else if List.exists is_scope_it mid then
                     Some (it, Printf.sprintf "a topstack::Scope opens between `%s`'s heap_new and this delete, so the object is no longer in the innermost Scope" p)
                   else match List.find_opt (fun x -> mentions p [ploc p "$hd" x]) mid with
                   | Some x -> Some (it, Printf.sprintf "`%s` is copied, reassigned, passed to a call or captured at line %d, before the delete; until the delete it may be used only as *%s, %s->f or a null test, so that nothing else still points to the object" p (ln x) p p)
                   | None ->
                     match List.find_opt (fun x -> mentions p [x]) r with
                     | Some (IHeapDel q as x) when q = p -> Some (it, Printf.sprintf "`%s` is deleted again at line %d (a double delete)" p (ln x))
                     | Some x -> Some (it, Printf.sprintf "`%s` is used again at line %d, after it was deleted (use after free)" p (ln x))
                     | None -> blk (it :: pre) r)
              | it :: r -> sub it |? lazy (blk (it :: pre) r)
            and sub it = match it with
              | IIf (_, t, f) -> blk [] t |? lazy (blk [] f)
              | IFor (_, _, _, b) | IWhile (_, b) | IGuard (_, b) | IReadOr (_, b) | IRec (_, _, _, _, _, b)
              | IRange (_, _, _, _, b) | ILam (_, _, _, _, _, b) -> blk [] b
              | IForEach (_, _, _, hs, d) | IRecReadAt (_, _, _, _, hs, d) ->
                List.fold_left (fun acc ((_, _), b) -> acc |? lazy (blk [] b)) (match d with Some b -> blk [] b | None -> None) hs
              | IRecEdit (_, _, _, hs) -> List.fold_left (fun acc ((_, _), b) -> acc |? lazy (blk [] b)) None hs
              | _ -> None in
            ignore ln; blk [] body in
          match List.find_opt (fun (tps, h) -> not (hd_body f0.fl_structs tps h.fn_body)) (plainf @ pats) with
          | Some (tps, h) ->
            let ln, why = match hd_why f0.fl_structs tps h.fn_body with
              | Some (it, w) -> ((try List.assq it !lines with Not_found -> 0), w)
              | None -> (0, "it does not meet heap_delete's rule") in
            (* V94: deleting a node from anywhere: which part of dl_ok fails (untrusted, a report) *)
            let found = (try ignore (Str.search_forward (Str.regexp_string "was not made by") why 0); true with Not_found -> false) in
            let why = match dl_why found f0 with Some w -> why ^ ". A node that was found, not made just before in the same block, can be deleted too, but that needs " ^ w | None -> why in
            Printf.printf "DIAG\t%s\t%d\ttopstack::heap_delete is refused here: %s\n" h.fn_name ln why
          | None ->
            (* the first heap_new that stands where hn_scope refuses it (untrusted, a report) *)
            let ( |? ) a b = match a with Some _ -> a | None -> Lazy.force b in
            let rec any = function
              | [] -> None
              | (IHeapNew _ as it) :: _ -> Some it
              | it :: r -> sub_any it |? lazy (any r)
            and sub_any it = match it with
              | IIf (_, t, f) -> any t |? lazy (any f)
              | IFor (_, _, _, b) | IWhile (_, b) | IGuard (_, b) | IReadOr (_, b) | IRec (_, _, _, _, _, b)
              | IRange (_, _, _, _, b) | ILam (_, _, _, _, _, b) -> any b
              | IForEach (_, _, _, hs, d) | IRecReadAt (_, _, _, _, hs, d) ->
                List.fold_left (fun acc ((_, _), b) -> acc |? lazy (any b)) (match d with Some b -> any b | None -> None) hs
              | IRecEdit (_, _, _, hs) -> List.fold_left (fun acc ((_, _), b) -> acc |? lazy (any b)) None hs
              | _ -> None in
            let rec bad cur = function
              | [] -> None
              | IScope o :: r -> bad (o :: cur) r
              | (IHeapNew (_, _, o, _) as it) :: r -> if (match cur with c :: _ -> c = o | [] -> false) then bad cur r else Some it
              | (IEscNew (_, _, o, _) as it) :: r -> if (match cur with _ :: c :: _ -> c = o | _ -> false) then bad cur r else Some it   (* V49 *)
              | IIf (_, t, f) :: r -> bad cur t |? lazy (bad cur f) |? lazy (bad cur r)
              | (IFor (_, _, _, b) | IWhile (_, b) | IRange (_, _, _, _, b)) :: r -> bad cur b |? lazy (bad cur r)
              | ILam (_, _, _, _, _, b) :: r -> bad [] b |? lazy (bad cur r)
              | (IForEach (_, _, _, hs, d) | IRecReadAt (_, _, _, _, hs, d)) :: r ->
                List.fold_left (fun acc ((_, _), b) -> acc |? lazy (bad [] b)) (match d with Some b -> bad [] b | None -> None) hs
                |? lazy (bad cur r)
              | IRecEdit (_, _, _, hs) :: r -> List.fold_left (fun acc ((_, _), b) -> acc |? lazy (bad [] b)) None hs |? lazy (bad cur r)
              | it :: r -> sub_any it |? lazy (bad cur r) in
            let hit = List.find_map (fun (_, h) -> Option.map (fun it -> (h, it)) (bad [] h.fn_body)) (plainf @ pats) in
            let fname, ln = match hit with
              | Some (h, it) -> h.fn_name, (try List.assq it !lines with Not_found -> 0)
              | None -> "", 0 in
            (match hit with
             | Some (_, IEscNew _) ->
            Printf.printf "DIAG\t%s\t%d\ttopstack::Escape<T> x(...) is allowed only directly under two topstack::Scopes open in the same function (or lambda or handler), the inner one still the innermost where it stands: the object belongs to the outer one, so it can outlive the inner Scope but not the outer one. With only one Scope open in the function (V59), the function must return it, made right after that Scope (`topstack::Scope s; topstack::Escape<T> e(T{...}); ...; return e;`, its arguments read only the parameters), call no other function, and be called only as a statement `T* p = f(...);` or `f(...);` under a Scope of the caller, whose object it then is. It is also refused in a file whose structs hold TopStack links (Ref, Ref16, Link8)\n" fname ln
             | _ ->
            Printf.printf "DIAG\t%s\t%d\ttopstack::heap_new is allowed only directly under an open topstack::Scope that is still the innermost one where it is called (in a lambda or a for_each, edit or read_at handler, under a Scope opened inside it; not in a guard or a record loop), and only in a file whose structs hold no TopStack links (Ref, Ref16, Link8): a link cannot point into HeapPool memory\n" fname ln)
        end
        else
        (match badr with
         | Some h -> Printf.printf "DIAG\t%s\t0\tan offset from bytes() is declared as `unsigned long long ofs = o.bytes();` right before `o.push(...)`, and in the rest of its block it is used only by `o.read_at(ofs, ...)`; that block does not truncate or clear `o`, or pass it to a call or a lambda (the offset would no longer start a record)\n" h.fn_name
         | None ->
        (match badi with
         | Some d -> Printf.printf "DIAG\t%s\t0\tthe struct `%s` cannot inherit: it has one base, a certified struct declared earlier; its fields' names differ from its base's (C++ would keep both, one hidden); the base's constructor takes no parameters and does not return early; and if the base has a destructor, it only does scalar work on the object and the derived destructor does not return early\n" d.sd_name d.sd_name
         | None ->
        (match badg, clash, bad with
         | g :: _, _, _ -> Printf.printf "DIAG\t%s\t0\tthe global `%s` cannot be certified: a global is a scalar, a GrowBuf of scalars or of structs of scalars, or an object of a struct with only scalar and GrowBuf fields; its constructor (without parameters) and destructor, which run outside main, may only do scalar work on the object: assignments, arithmetic without division, ifs and loops (each root starts from any state earlier calls can leave)\n" g.gl_name g.gl_name
         | [], (f, _) :: _, _ -> Printf.printf "DIAG\t\t0\ttwo structs have a function pointer field `%s` of different signatures: a call through a field is dispatched by the field's name, so rename one\n" f
         | [], [], [] -> Printf.printf "DIAG\t\t0\t%s (or a template instantiation or global that does not fit)\n" why
         | [], [], h :: _ -> Printf.printf "DIAG\t%s\t0\t%s\n" h.fn_name why)))))
      end;
      (match ds with Some f' when not (sites_ok f') -> print_endline "DIAG\t\t0\ttwo calls share a call site number (a parser error)" | _ -> ());
      if not ok then begin
        Explain.line_of := (fun it -> try List.assq it !lines with Not_found -> (try List.assoc it !lines with Not_found -> 0));
        Explain.raw_fns := f0.fl_fns @ List.concat_map (fun d -> d.sd_methods) f0.fl_structs;
        (* V24: a call that passes a lambda and, by reference, a variable the lambda reads
           by value at each call *)
        (match ds with
         | Some f' -> List.iter (fun h -> if List.mem "$alias" (List.concat_map item_names h.fn_body) then
               Printf.printf "DIAG\t%s\t0\ta call passes a lambda that reads a variable it captured by reference (without writing it), and also passes that variable by reference: the lambda would see a stale value, so pass the variable by value or let the lambda write it\n" h.fn_name) f'.fl_fns
         | None -> ());
        if dds <> None then
          (* with the marker: divisors, null pointers and lifetimes are the direct provers' business, not a reason for this refusal *)
          let f = match dds with Some f' -> f' | None -> f in
          List.iter (fun (owner, l, m) -> if owner <> any_div_name then Printf.printf "DIAG\t%s\t%d\t%s\n" owner l m) (Explain.explain f)
      end;
      (* V23: roots whose rewritten program also passes the reflected check need no Goose
         assumption (certified_sound_direct) *)
      (match dds with
       | Some f' when ok -> List.iter (fun h -> if h.fn_kind = FRoot then
           Printf.printf "DIRECT\t%s\t%d\n" h.fn_name (if direct_check None (elab_root f' h) then 1 else 0)) f'.fl_fns
       | _ -> ());
      (* V94: a leftover pointer used after its heap_delete, where that is plain to see: safe, and most likely a mistake *)
      let pars h = List.map (fun q -> match q with PPtr (_, x) -> x | _ -> "") h.fn_params in
      (* the functions that delete a parameter in their outermost block, themselves or through a call: name, place *)
      let args_del ds c args = match c with
        | CFree g -> List.concat (List.mapi (fun i a -> match a with AName x when List.mem (g, i) ds -> [x] | _ -> []) args) | _ -> [] in
      let more ds = List.concat_map (fun h -> let ps = pars h in
        List.concat_map (fun it -> let xs = match it with IHeapDel x -> [x] | ICall (_, c, _, args) -> args_del ds c args | _ -> [] in
          List.concat (List.mapi (fun i x -> if x <> "" && List.mem x xs then [(h.fn_name, i)] else []) ps)) h.fn_body) f0.fl_fns in
      let rec fix ds = let n = List.sort_uniq compare (ds @ more ds) in if n = ds then ds else fix n in
      let ds = if ok then fix [] else [] in
      if ok then List.iter (fun h ->
        let ln it = try List.assq it !lines with Not_found -> 0 in
        let again p it = match it with
          | IPtrSet (_, x, y) -> x = p && y <> p | IPtrSetNull (_, x) -> x = p
          | IPtrLoad (_, false, x, src) -> x = p && not (mentions p [ISet ("$", src)])
          | ICall (_, _, DPtrSet (_, x), args) -> x = p && not (List.exists (fun a -> a = AName p) args)
          | _ -> false in
        let rec blk b = match b with
          | [] -> ()
          | (ICall (_, c, dst, args) as d) :: r when args_del ds c args <> [] ->
            List.iter (fun p -> if dst <> DPtrSet ((match dst with DPtrSet (t, _) -> t | _ -> TyInt), p) then
              match List.find_opt (fun it -> again p it || mentions p [it]) r with
              | Some it when not (again p it) -> Printf.printf "STALE\t%s\t%d\t%s\t%d\n" h.fn_name (ln it) p (ln d)
              | _ -> ()) (args_del ds c args); blk r
          | (IHeapDel p as d) :: r ->
            (match List.find_opt (fun it -> again p it || mentions p [it]) r with
             | Some it when not (again p it) -> Printf.printf "STALE\t%s\t%d\t%s\t%d\n" h.fn_name (ln it) p (ln d)
             | _ -> ()); blk r
          | IIf (_, x, y) :: r -> blk x; blk y; blk r
          | (IFor (_, _, _, x) | IWhile (_, x)) :: r -> blk x; blk r
          | _ :: r -> blk r in
        blk h.fn_body) (all_fns f0);
      if uses_wrap f then print_endline "USES_WRAP"
      ;if uses_rec f then print_endline "USES_REC"
  | _ :: "direct" :: prog :: [] ->
      (* the reflected checks of a file the checker accepted: the bounds prover too (V67) *)
      let f0 = file (parse (read_file prog)) in
      (* V71: the loop invariants are found by search.ml (untrusted), and the proved check
         [direct_root_given] tests them; failing that, the checker searches by itself, as before *)
      let shown f' h =
        let p = elab_root f' h in
        direct_check None p ||
        (let pt = follows_pointers p && arena_root f' h and fl = flags_of p in
         let shows ?(fl = fl) way time = match Search.search way pt fl p (Sys.time () +. time) with
           | Some ([], hint) -> direct_root_given pt fl hint f' h
           | _ -> false in
         (* V92: failing that, the same with what is stored in the buffers *)
         let fl' = (fst fl, Search.tracked p) in
         shows Search.quick (budget *. 0.15) || shows Search.careful (budget *. 0.4)
         || (snd fl' <> [] && shows ~fl:fl' Search.careful (budget *. 0.3))
         || shows Search.thorough (budget *. 0.1) || direct_root_check f' h) in
      let roots f = match desugar_file f with
        | Some f' -> List.filter_map (fun h -> if h.fn_kind = FRoot then Some (h.fn_name, shown f' h) else None) f'.fl_fns
        | None -> [] in
      (* V68: as [check_file] sees it, and else as [check_file_div] does (certified_sound_direct
         and certified_sound_div; each root's proof is about its file's own rewriting) *)
      let r1 = if check_file f0 then roots f0 else [] in
      let r = if r1 <> [] && List.for_all snd r1 then r1
              else if check_file_div f0 then (match roots (with_any_div f0) with
                | r2 when List.for_all snd r2 -> r2 | r2 -> if r1 = [] then r2 else r1)
              else r1 in
      List.iter (fun (n, ok) -> Printf.printf "DIRECT\t%s\t%d\n%!" n (if ok then 1 else 0)) r
  | _ :: "split" :: prog :: [] ->
      (* V74 (certified_sound_split): Goose has accepted the mirror without [checkfree]; the indexes,
         with the pointers taken for granted. Only for a file [split_file] accepts. *)
      let f0 = file (parse (read_file prog)) in
      (match split_file f0 with
       | Some f' -> List.iter (fun h -> if h.fn_kind = FRoot then begin
           let p = elab_root f' h in let fl = flags_of p in
           let shows ?(fl = fl) way time = match Search.search way true fl p (Sys.time () +. time) with
             | Some ([], hint) -> split_root_given fl hint f' h
             | _ -> false in
           let fl' = (fst fl, Search.tracked p) in
           let ok = shows Search.quick (budget *. 0.15) || shows Search.careful (budget *. 0.4) || (snd fl' <> [] && shows ~fl:fl' Search.careful (budget *. 0.3)) || shows Search.thorough (budget *. 0.1) in
           Printf.printf "DIRECT\t%s\t%d\n%!" h.fn_name (if ok then 1 else 0) end) f'.fl_fns
       | None -> ())
  | _ :: "openidx" :: prog :: [] ->
      (* untrusted: the indexes the bounds prover could not show in a file whose pointers Goose vouches for *)
      let sx = parse (read_file prog) in
      let f0 = file sx in
      let with_mark = if check_file f0 then Some (fun f -> f) else if check_file (with_any_null f0) then Some with_any_null else None in
      marking := true;
      (match (match with_mark with Some w -> desugar_file (w (file sx)) | None -> None) with
       | Some f' -> List.iter (fun h -> if h.fn_kind = FRoot then begin
           let ns = Array.of_list (names f' h) and p = elab_root f' h in
           let l = match left_open true (flags_of p) p with
             | Some l -> l | None -> bounds_fails_pt p in
           List.iter (fun x -> Printf.printf "OPEN\t%s\t%s\t%d\t%s\n%!" h.fn_name (Zbig.to_string x.f_line) x.f_kind
               (if x.f_own < Array.length ns then ns.(x.f_own) else "")) (List.sort_uniq compare l) end) f'.fl_fns
       | None -> ())
  | _ :: "fails" :: prog :: [] ->
      (* untrusted: what the bounds prover could not show, with source lines *)
      marking := true;
      let f0 = file (parse (read_file prog)) in
      (match desugar_file (if check_file f0 then f0 else with_any_div f0) with
       | Some f' ->
         (* V68: the lines the pointer check cannot follow: every line is cut (the program stops
            there), then they are put back one by one, in order; one that makes the check fail is
            reported, and stays cut *)
         List.iter (fun h -> if h.fn_kind = FRoot && follows_pointers (elab_root f' h) && not (arena_root f' h) then begin
             let p = elab_root f' h and hs = arena_hints f' h in
             let mk = Zbig.of_string "7000000000000" in
             let line z = int_of_string (Zbig.to_string (Zbig.sub z mk)) in
             let is_mark z = Zbig.compare z mk >= 0 in
             let rec lns s = match s with
               | SAssign (_, EConst z) when is_mark z -> [line z]
               | SSeq (a, b) | SIf (_, a, b) -> lns a @ lns b
               | SWhile (_, b) | SOwner (_, _, _, b) | SInputOr (_, b) | SCallF (_, _, _, _, b) -> lns b
               | _ -> [] in
             let rec cut ls s = match s with
               | SSeq (SAssign (_, EConst z), _) when is_mark z && List.mem (line z) ls -> SStop
               | SSeq (a, b) -> SSeq (cut ls a, cut ls b)
               | SIf (c, a, b) -> SIf (c, cut ls a, cut ls b)
               | SWhile (c, b) -> SWhile (c, cut ls b)
               | SOwner (o, k, q, b) -> SOwner (o, k, q, cut ls b)
               | SInputOr (x, b) -> SInputOr (x, cut ls b)
               | SCallF (fr, args, r, d, b) -> SCallF (fr, args, r, d, cut ls b)
               | s -> s in
             let hs = infer_ot (infer_tv hs p) p in
             let rec dx e = match e with
               | EDeref _ -> true | EIndex (_, a) | ENot a | ELin (_, _, a) | EMod (_, _, a) -> dx a
               | EAdd (a, b) | ELt (a, b) | EAnd (a, b) | EWrap (_, a, b) | EQuot (_, a, b) -> dx a || dx b
               | _ -> false in
             (* the lines that follow a pointer *)
             let here = ref 0 and der = ref [] in
             let add b = if b then der := !here :: !der in
             let rec scan s = match s with
               | SAssign (_, EConst z) when is_mark z -> here := line z
               | SSeq (a, b) -> scan a; scan b
               | SIf (c, a, b) -> add (dx c); scan a; scan b
               | SWhile (c, b) -> add (dx c); scan b
               | SOwner (_, _, _, b) | SInputOr (_, b) -> scan b
               | SCallF (_, ar, _, _, b) -> add (List.exists (fun (_, e) -> dx e) ar); scan b
               | SRecur (ar, _) -> add (List.exists (fun (_, e) -> dx e) ar)
               | SAssign (_, e) | SAlloc (_, _, e) | SWriteIdx (_, _, e) | SPtrLoad (_, e, _) -> add (dx e)
               | SStore _ | SLinkStore _ -> add true
               | _ -> () in
             scan p;
             let ok ls = arena_check hs (cut ls p) in
             (* in the order the program reaches them: a call before the lines of the function called *)
             let all = List.rev (List.fold_left (fun a l -> if List.mem l a then a else l :: a) [] (lns p)) in
             (* the lines that follow no pointer first *)
             let all = let d, o = List.partition (fun l -> List.mem l !der) all in o @ d in
             if ok all then ignore (List.fold_left (fun cuts l ->
                 let c = List.filter ((<>) l) cuts in
                 if ok c then c else (Printf.printf "PTR\t%s\t%d\n%!" h.fn_name l; cuts)) all all)
           end) f'.fl_fns;
         (* V68: where the pointer check covers the root, only the indexes and divisions are left *)
         (* V71: what the careful search could not show; the checker's own search if that did not end *)
         let open_of h p =
           let pt = follows_pointers p && arena_root f' h and fl = flags_of p in
           match left_open pt fl p with
           | Some l -> l
           | None -> List.sort_uniq compare ((if pt then bounds_fails_pt else bounds_fails) p) in
         let roots = List.filter (fun h -> h.fn_kind = FRoot) f'.fl_fns in
         let all = List.map (fun h ->
           let ns = Array.of_list (names f' h) in
           let p = elab_root f' h in
           let o = open_of h p in
           List.iter (fun x -> Printf.printf "OPEN\t%s\t%s\t%d\t%s\n%!" h.fn_name (Zbig.to_string x.f_line) x.f_kind
               (if x.f_own < Array.length ns then ns.(x.f_own) else "")) o;
           (h, ns, p, o)) roots in
         (* would a range test on the values that come from outside settle them? Each such value is
            read by SInput and then brought into its type; try the test right after that. *)
         List.iter (fun (h, ns, p, o) ->
           let name x = if x < Array.length ns then ns.(x) else "" in
           let rec ins s = match s with
             | SSeq (SInput x, r) when (let n = name x in n <> "" && not (String.contains n '$')) -> x :: ins r
             | SSeq (a, b) | SIf (_, a, b) -> ins a @ ins b
             | SInputOr (x, b) -> (if name x <> "" && not (String.contains (name x) '$') then [x] else []) @ ins b
             | SInput x -> let n = name x in if n <> "" && not (String.contains n '$') then [x] else []
             | SWhile (_, b) | SOwner (_, _, _, b) | SCallF (_, _, _, _, b) -> ins b
             | _ -> [] in
           let xs = List.sort_uniq compare (ins p) in
           if o <> [] && xs <> [] then begin
             let z = Zbig.of_int in
             let rec guard xs lo hi s = let g = guard xs lo hi in match s with
               | SAssign (x, EMod (_, _, EVar y)) when x = y && List.mem x xs ->
                 SSeq (s, SIf (EAnd (ENot (ELt (EVar x, EConst (z lo))), ENot (ELt (EConst (z hi), EVar x))), SSkip, SStop))
               | SSeq (a, b) -> SSeq (g a, g b) | SIf (c, a, b) -> SIf (c, g a, g b)
               | SWhile (c, b) -> SWhile (c, g b) | SOwner (o, k, q, b) -> SOwner (o, k, q, g b)
               | SInputOr (x, b) -> SInputOr (x, g b) | s -> s in
             let count xs lo hi = List.length (open_of h (guard xs lo hi p)) in
             let n0 = List.length o in
             let best = List.fold_left (fun (b, r) (lo, hi) -> if b = 0 then (b, r) else
               let n = count xs lo hi in if n < b then (n, Some (lo, hi)) else (b, r)) (n0, None)
               [(0, 1000000); (1, 1000000); (2, 1000000); (1, 10000)] in
             match best with
             | n, Some (lo, hi) ->
               let keep = List.fold_left (fun keep x -> let k = List.filter ((<>) x) keep in
                 if k <> [] && count k lo hi = n then k else keep) xs xs in
               Printf.printf "HINT\t%s\t%d\t%d\t%d\t%d\t%s\n%!" h.fn_name lo hi n0 n (String.concat " " (List.map name keep))
             | _ -> () end) all
       | None -> ())
  | _ :: "run" :: prog :: rname :: fuel :: inputs ->
      let f0 = file (parse (read_file prog)) in
      let f = match desugar_file f0, lazy (desugar_file (with_any_div f0)) with
        | Some f', _ when check_file f0 -> f' | _, lazy (Some f') -> f' | Some f', _ -> f' | _ -> failwith "desugar failed" in
      let rt = List.find (fun h -> h.fn_name = rname) f.fl_fns in
      let inp = List.map zz inputs and fuel = int_of_string fuel in
      let s = elab_root f rt and ns = names f rt in
      let shown = List.filter (fun n -> not (String.contains n '>') && not (String.contains n '$') && not (String.contains n '#')) ns in
      let vals get = String.concat " " (List.map (fun n -> n ^ "=" ^ Zbig.to_string (get (index_of ns n))) shown) in
      (match cexec fuel s (cinitf Fsem.fsem inp []) with
       | Normal c -> Printf.printf "topstack normal %s\n" (vals c.c_vars)
       | o -> Printf.printf "topstack %s\n" (outcome_name o));
      List.iter (fun (m, nm) ->
        match aexec m fuel s (ainitf Fsem.fsem inp []) with
        | Normal a -> Printf.printf "%s normal %s\n" nm (vals a.a_vars)
        | o -> Printf.printf "%s %s\n" nm (outcome_name o)) [(Strict, "goose_strict"); (Lifetime, "goose_lifetime")]
  | _ -> prerr_endline "usage: tscert emit FILE OUTDIR | tscert run FILE ROOT FUEL INPUTS..."; exit 2
