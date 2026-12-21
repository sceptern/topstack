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

let rec item = function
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
                List.map (function List [Atom k; Atom r; List b] -> ((k, if r = "@" then "" else r), List.map item b) | _ -> failwith "bad handler") hs,
                (match d with List [Atom "dflt"; List b] -> Some (List.map item b) | _ -> None))
  | List [Atom "readat"; Atom site; Atom o; Atom at; List ks; List hs; d] ->             (* V26 *)
      IRecReadAt (int_of_string site, o, at, List.map atom ks,
                List.map (function List [Atom k; Atom r; List b] -> ((k, if r = "@" then "" else r), List.map item b) | _ -> failwith "bad handler") hs,
                (match d with List [Atom "dflt"; List b] -> Some (List.map item b) | _ -> None))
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
  | List [Atom "if"; c; List t; List f] -> IIf (expr c, List.map item t, List.map item f)
  | List [Atom "for"; Atom k; n; Atom post; List b] -> IFor (k, expr n, post = "post", List.map item b)
  | List [Atom "while"; c; List b] -> IWhile (expr c, List.map item b)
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
  | List [Atom "range"; t; Atom m; Atom x; Atom o; List b] -> IRange (ety t, m = "cref", x, o, List.map item b)
  | List [Atom "move"; t; Atom d; Atom src] -> IMove (ety t, d, src)
  | List [Atom "alias"; Atom c; t; Atom x; Atom y] -> IAlias (c = "const", ety t, x, y)
  | List [Atom "lam"; Atom f; Atom dflt; List (Atom "caps" :: caps); List (Atom "params" :: ps); k; List b] ->
      ILam (f, int_of_string dflt,
            List.map (function List [p; Atom e] -> (param p, e = "explicit") | _ -> failwith "bad capture") caps,
            List.map param ps, fkind k, List.map item b)
  | List (Atom "clos" :: Atom x :: Atom g :: es) -> IClos (x, g, List.map expr es)
  | List [Atom "fnptr"; Atom c; Atom f; k; List (Atom "pts" :: pts); List (Atom "cands" :: cs); i] ->
      IFnPtr (c = "const", f, fkind k, List.map ety pts, List.map atom cs, fpinit i)
  | List [Atom "fnset"; Atom f; i] -> IFnSet (f, fpinit i)
  | List [Atom "recedit"; Atom site; Atom o; List ks; List hs] ->
      IRecEdit (int_of_string site, o, List.map atom ks,
                List.map (function List [Atom k; Atom r; List b] -> ((k, if r = "@" then "" else r), List.map item b) | _ -> failwith "bad handler") hs)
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
      let ret = match rest with [] -> ANull | [List [Atom "ret"; a]] -> arg a | _ -> failwith "bad return" in
      { fn_name = name; fn_kind = fkind kind; fn_params = List.map param ps; fn_body = List.map item body; fn_ret = ret }
  | _ -> failwith "bad function"

let sdecl = function
  | List (Atom "struct" :: Atom s :: (List (Atom "fields" :: fields) :: parts)) ->
      let d = ref { sd_name = s; sd_fields = List.map fdecl fields; sd_ctor = None; sd_dtor = None; sd_methods = [] } in
      List.iter (function
        | List [Atom "ctor"; f] -> d := { !d with sd_ctor = Some (fn_ f) }
        | List [Atom "dtor"; List b] -> d := { !d with sd_dtor = Some (List.map item b) }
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
                     fn_body = List.map item body; fn_ret = ANull } ];
        fl_tmpls = []; fl_globals = []; fl_stmpls = [] }
  | _ -> failwith "bad file"

let read_file f = let ic = open_in_bin f in let s = really_input_string ic (in_channel_length ic) in close_in ic; s
let write_file f s = let oc = open_out_bin f in output_string oc s; close_out oc

let outcome_name = function Normal _ -> "normal" | OFault -> "fault" | OAbort -> "abort" | OOF -> "fuel"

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
      let f = match desugar_file f0 with Some f' -> f' | None -> failwith "desugar failed" in
      let rt = List.find (fun h -> h.fn_name = rname) f.fl_fns in
      let ns = names f rt in
      let nm v = try List.nth ns v with _ -> "?" ^ string_of_int v in
      let rec ex = function
        | EConst z -> Zbig.to_string z | EVar x -> nm x
        | EAdd (a, b) -> "(" ^ ex a ^ "+" ^ ex b ^ ")" | ELt (a, b) -> "(" ^ ex a ^ "<" ^ ex b ^ ")"
        | ENot a -> "!" ^ ex a | EAnd (a, b) -> "(" ^ ex a ^ "&&" ^ ex b ^ ")"
        | EWrap (_, a, b) -> "(" ^ ex a ^ " w " ^ ex b ^ ")" | EMod (_, _, a) -> "mod(" ^ ex a ^ ")"
        | EBin (_, a, b) -> "(" ^ ex a ^ " b " ^ ex b ^ ")"
        | _ -> "e" in
      let rec st ind s = let p = String.make ind ' ' in match s with
        | SSkip -> ()
        | SSeq (a, b) -> st ind a; st ind b
        | SIf (c, a, b) -> Printf.printf "%sif %s\n" p (ex c); st (ind + 2) a; Printf.printf "%selse\n" p; st (ind + 2) b
        | SWhile (c, b) -> Printf.printf "%swhile %s\n" p (ex c); st (ind + 2) b
        | SAssign (x, e) -> Printf.printf "%s%s := %s\n" p (nm x) (ex e)
        | SCallF (fr, args, res, dst, b) ->
            Printf.printf "%scallf frame=[%s] args=[%s] res=%s dst=%s\n" p (String.concat "," (List.map nm fr))
              (String.concat "; " (List.map (fun (x, e) -> nm x ^ "=" ^ ex e) args)) (nm res) (nm dst); st (ind + 4) b
        | SRecur (args, dst) -> Printf.printf "%srecur args=[%s] dst=%s\n" p (String.concat "; " (List.map (fun (x, e) -> nm x ^ "=" ^ ex e) args)) (nm dst)
        | SOwner (o, _, _, b) -> Printf.printf "%sowner %s\n" p (nm o); st (ind + 2) b
        | _ -> Printf.printf "%s<stmt>\n" p in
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
      let f = match ds with Some f' -> f' | None -> f0 in
      write_file (Filename.concat outdir "mirror.goose") (print_goose f);
      let ok = check_file f0 in
      print_endline (if ok then "CHECK_OK" else "CHECK_FAIL");
      if ds = None then begin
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
        let why = if ft_file f0 = None then v36why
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
        if ds <> None then
          List.iter (fun (owner, l, m) -> Printf.printf "DIAG\t%s\t%d\t%s\n" owner l m) (Explain.explain f)
      end;
      (* V23: roots whose rewritten program also passes the reflected check need no Goose
         assumption (certified_sound_direct) *)
      (match ds with
       | Some f' when ok -> List.iter (fun h -> if h.fn_kind = FRoot then
           Printf.printf "DIRECT\t%s\t%d\n" h.fn_name (if direct_root_check f' h then 1 else 0)) f'.fl_fns
       | _ -> ());
      if uses_wrap f then print_endline "USES_WRAP"
      ;if uses_rec f then print_endline "USES_REC"
  | _ :: "run" :: prog :: rname :: fuel :: inputs ->
      let f0 = file (parse (read_file prog)) in
      let f = match desugar_file f0 with Some f' -> f' | None -> failwith "desugar failed" in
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
