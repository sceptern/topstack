
type __ = Obj.t

val negb : bool -> bool

val option_map : ('a1 -> 'a2) -> 'a1 option -> 'a2 option

val fst : ('a1 * 'a2) -> 'a1

val snd : ('a1 * 'a2) -> 'a2

val length : 'a1 list -> int

val app : 'a1 list -> 'a1 list -> 'a1 list

type comparison =
| Eq
| Lt
| Gt

val add : int -> int -> int

val mul : int -> int -> int

val sub : int -> int -> int

val eqb : bool -> bool -> bool

module Nat :
 sig
  val sub : int -> int -> int

  val ltb : int -> int -> bool

  val max : int -> int -> int

  val even : int -> bool

  val odd : int -> bool

  val divmod : int -> int -> int -> int -> int * int

  val div : int -> int -> int

  val modulo : int -> int -> int

  val iter : int -> ('a1 -> 'a1) -> 'a1 -> 'a1
 end

module Pos :
 sig
  type mask =
  | IsNul
  | IsPos of Zbig.t
  | IsNeg
 end

module Coq_Pos :
 sig
  val succ : Zbig.t -> Zbig.t

  val add : Zbig.t -> Zbig.t -> Zbig.t

  val add_carry : Zbig.t -> Zbig.t -> Zbig.t

  val pred_double : Zbig.t -> Zbig.t

  val pred_N : Zbig.t -> Zbig.t

  type mask = Pos.mask =
  | IsNul
  | IsPos of Zbig.t
  | IsNeg

  val succ_double_mask : mask -> mask

  val double_mask : mask -> mask

  val double_pred_mask : Zbig.t -> mask

  val sub_mask : Zbig.t -> Zbig.t -> mask

  val sub_mask_carry : Zbig.t -> Zbig.t -> mask

  val mul : Zbig.t -> Zbig.t -> Zbig.t

  val iter : ('a1 -> 'a1) -> 'a1 -> Zbig.t -> 'a1

  val div2 : Zbig.t -> Zbig.t

  val div2_up : Zbig.t -> Zbig.t

  val size : Zbig.t -> Zbig.t

  val compare_cont : comparison -> Zbig.t -> Zbig.t -> comparison

  val compare : Zbig.t -> Zbig.t -> comparison

  val eqb : Zbig.t -> Zbig.t -> bool

  val leb : Zbig.t -> Zbig.t -> bool

  val sqrtrem_step :
    (Zbig.t -> Zbig.t) -> (Zbig.t -> Zbig.t) -> (Zbig.t * mask) ->
    Zbig.t * mask

  val sqrtrem : Zbig.t -> Zbig.t * mask

  val sqrt : Zbig.t -> Zbig.t

  val coq_Nsucc_double : Zbig.t -> Zbig.t

  val coq_Ndouble : Zbig.t -> Zbig.t

  val coq_lor : Zbig.t -> Zbig.t -> Zbig.t

  val coq_land : Zbig.t -> Zbig.t -> Zbig.t

  val ldiff : Zbig.t -> Zbig.t -> Zbig.t

  val coq_lxor : Zbig.t -> Zbig.t -> Zbig.t

  val iter_op : ('a1 -> 'a1 -> 'a1) -> Zbig.t -> 'a1 -> 'a1

  val to_nat : Zbig.t -> int

  val of_succ_nat : int -> Zbig.t
 end

module N :
 sig
  val succ_double : Zbig.t -> Zbig.t

  val double : Zbig.t -> Zbig.t

  val succ_pos : Zbig.t -> Zbig.t

  val add : Zbig.t -> Zbig.t -> Zbig.t

  val sub : Zbig.t -> Zbig.t -> Zbig.t

  val mul : Zbig.t -> Zbig.t -> Zbig.t

  val compare : Zbig.t -> Zbig.t -> comparison

  val leb : Zbig.t -> Zbig.t -> bool

  val ltb : Zbig.t -> Zbig.t -> bool

  val pos_div_eucl : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t

  val div_eucl : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t

  val div : Zbig.t -> Zbig.t -> Zbig.t

  val modulo : Zbig.t -> Zbig.t -> Zbig.t

  val coq_lor : Zbig.t -> Zbig.t -> Zbig.t

  val coq_land : Zbig.t -> Zbig.t -> Zbig.t

  val ldiff : Zbig.t -> Zbig.t -> Zbig.t

  val coq_lxor : Zbig.t -> Zbig.t -> Zbig.t

  val to_nat : Zbig.t -> int

  val of_nat : int -> Zbig.t
 end

val zero : char

val one : char

val shift : bool -> char -> char

val ascii_of_pos : Zbig.t -> char

val ascii_of_N : Zbig.t -> char

val ascii_of_nat : int -> char

val n_of_digits : bool list -> Zbig.t

val n_of_ascii : char -> Zbig.t

val nat_of_ascii : char -> int

val hd : 'a1 -> 'a1 list -> 'a1

val tl : 'a1 list -> 'a1 list

val in_dec : ('a1 -> 'a1 -> bool) -> 'a1 -> 'a1 list -> bool

val nth_error : 'a1 list -> int -> 'a1 option

val rev : 'a1 list -> 'a1 list

val concat : 'a1 list list -> 'a1 list

val list_eq_dec : ('a1 -> 'a1 -> bool) -> 'a1 list -> 'a1 list -> bool

val map : ('a1 -> 'a2) -> 'a1 list -> 'a2 list

val flat_map : ('a1 -> 'a2 list) -> 'a1 list -> 'a2 list

val fold_left : ('a1 -> 'a2 -> 'a1) -> 'a2 list -> 'a1 -> 'a1

val fold_right : ('a2 -> 'a1 -> 'a1) -> 'a1 -> 'a2 list -> 'a1

val existsb : ('a1 -> bool) -> 'a1 list -> bool

val forallb : ('a1 -> bool) -> 'a1 list -> bool

val filter : ('a1 -> bool) -> 'a1 list -> 'a1 list

val find : ('a1 -> bool) -> 'a1 list -> 'a1 option

val partition : ('a1 -> bool) -> 'a1 list -> 'a1 list * 'a1 list

val combine : 'a1 list -> 'a2 list -> ('a1 * 'a2) list

val firstn : int -> 'a1 list -> 'a1 list

val skipn : int -> 'a1 list -> 'a1 list

val nodup : ('a1 -> 'a1 -> bool) -> 'a1 list -> 'a1 list

val seq : int -> int -> int list

val repeat : 'a1 -> int -> 'a1 list

module Z :
 sig
  val double : Zbig.t -> Zbig.t

  val succ_double : Zbig.t -> Zbig.t

  val pred_double : Zbig.t -> Zbig.t

  val pos_sub : Zbig.t -> Zbig.t -> Zbig.t

  val add : Zbig.t -> Zbig.t -> Zbig.t

  val opp : Zbig.t -> Zbig.t

  val pred : Zbig.t -> Zbig.t

  val sub : Zbig.t -> Zbig.t -> Zbig.t

  val mul : Zbig.t -> Zbig.t -> Zbig.t

  val pow_pos : Zbig.t -> Zbig.t -> Zbig.t

  val pow : Zbig.t -> Zbig.t -> Zbig.t

  val compare : Zbig.t -> Zbig.t -> comparison

  val leb : Zbig.t -> Zbig.t -> bool

  val ltb : Zbig.t -> Zbig.t -> bool

  val eqb : Zbig.t -> Zbig.t -> bool

  val min : Zbig.t -> Zbig.t -> Zbig.t

  val abs : Zbig.t -> Zbig.t

  val to_nat : Zbig.t -> int

  val to_N : Zbig.t -> Zbig.t

  val of_nat : int -> Zbig.t

  val of_N : Zbig.t -> Zbig.t

  val pos_div_eucl : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t

  val div_eucl : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t

  val div : Zbig.t -> Zbig.t -> Zbig.t

  val modulo : Zbig.t -> Zbig.t -> Zbig.t

  val quotrem : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t

  val quot : Zbig.t -> Zbig.t -> Zbig.t

  val rem : Zbig.t -> Zbig.t -> Zbig.t

  val div2 : Zbig.t -> Zbig.t

  val log2 : Zbig.t -> Zbig.t

  val sqrt : Zbig.t -> Zbig.t

  val shiftl : Zbig.t -> Zbig.t -> Zbig.t

  val shiftr : Zbig.t -> Zbig.t -> Zbig.t

  val coq_lor : Zbig.t -> Zbig.t -> Zbig.t

  val coq_land : Zbig.t -> Zbig.t -> Zbig.t

  val coq_lxor : Zbig.t -> Zbig.t -> Zbig.t

  val lnot : Zbig.t -> Zbig.t
 end

val length0 : string -> int

val substring : int -> int -> string -> string

val index : int -> string -> string -> int option



type var = int

type pvar = int

type oname = int

type phys = int

type kind =
| KRegion
| KBuffer

type aop =
| AAdd
| ASub
| AMul

val int_min : Zbig.t

val int_max32 : Zbig.t

val arith : aop -> Zbig.t -> Zbig.t -> Zbig.t

val wrap32 : Zbig.t -> Zbig.t

val wrapr : Zbig.t -> Zbig.t -> Zbig.t -> Zbig.t

type bop =
| BAnd
| BOr
| BXor
| BNot

val bits : bop -> Zbig.t -> Zbig.t -> Zbig.t

type fop =
| FLit of bool * string
| FAdd of bool
| FSub of bool
| FMul of bool
| FDiv of bool
| FNeg of bool
| FLt of bool
| FLe of bool
| FEq of bool
| FOfInt of bool
| FCvt of bool
| FToInt of bool * Zbig.t * Zbig.t

type finterp = fop -> Zbig.t -> Zbig.t -> Zbig.t

type expr =
| EConst of Zbig.t
| EVar of var
| EAdd of expr * expr
| ELt of expr * expr
| ENot of expr
| EAnd of expr * expr
| ELen of oname
| EDeref of pvar
| EIndex of oname * expr
| EArith of aop * expr * expr
| EWrap of aop * expr * expr
| ELin of Zbig.t * Zbig.t * expr
| ENotNull of pvar
| EQuot of bool * expr * expr
| EFits of aop * expr * expr
| EPtrVal of pvar
| EBin of aop * expr * expr
| EMod of Zbig.t * Zbig.t * expr
| EBits of bop * expr * expr
| EShift of bool * Zbig.t * expr * expr
| EFl of fop * expr * expr
| EIdx of oname * pvar

type island = Zbig.t list -> Zbig.t list option

type stmt =
| SSkip
| SSeq of stmt * stmt
| SIf of expr * stmt * stmt
| SWhile of expr * stmt
| SAssign of var * expr
| SInput of var
| SOwner of oname * kind * phys * stmt
| SAlloc of pvar * oname * expr
| SAddr of pvar * oname * expr
| SCopy of pvar * pvar
| SNull of pvar
| SStore of pvar * expr
| SWriteIdx of oname * expr * expr
| STruncate of oname * expr
| SIsland of island
| SStop
| SInputOr of var * stmt
| SPtrLoad of pvar * expr * phys list
| SLinkStore of pvar * pvar
| SCallF of var list * (var * expr) list * var * var * stmt
| SRecur of (var * expr) list * var

val unroll : var list -> var -> stmt -> stmt -> stmt

type 'a res =
| Ok of 'a
| RFault
| RAbort

val rbind : 'a1 res -> ('a1 -> 'a2 res) -> 'a2 res

val shift0 : bool -> Zbig.t -> Zbig.t -> Zbig.t -> Zbig.t res

val quot0 : bool -> Zbig.t -> Zbig.t -> Zbig.t res

val fits32 : Zbig.t -> bool

val checked : aop -> Zbig.t -> Zbig.t -> Zbig.t res

type 's outcome =
| Normal of 's
| OFault
| OAbort
| OOF

type cell = { cid : int; cval : Zbig.t }

val find_id : cell list -> int -> int option

val upd : (int -> 'a1) -> int -> 'a1 -> int -> 'a1

val set_all : (var -> Zbig.t) -> (var * Zbig.t) list -> var -> Zbig.t

val replace_nth : 'a1 list -> int -> 'a1 -> 'a1 list

val in_range : Zbig.t -> int -> bool

type cst = { c_vars : (var -> Zbig.t);
             c_ptrs : (pvar -> ((phys * int) * int) option);
             c_mem : (phys -> cell list);
             c_own : (oname -> (phys * int) option); c_next : int;
             c_in : Zbig.t list; c_isl : Zbig.t list; c_fl : finterp }

val c_set_vars : cst -> (var -> Zbig.t) -> cst

val c_set_ptrs : cst -> (pvar -> ((phys * int) * int) option) -> cst

val c_set_mem : cst -> (phys -> cell list) -> cst

val c_set_own : cst -> (oname -> (phys * int) option) -> cst

val c_cell : cst -> phys -> int -> int -> cell option

val ceval : cst -> expr -> Zbig.t res

val cevals : cst -> expr list -> Zbig.t list res

val cfind : cst -> phys list -> int -> (phys * int) option

val c_close : oname -> cst -> cst

val c_link_ok : cst -> pvar -> pvar -> bool

val cexec : int -> stmt -> cst -> cst outcome

type mode =
| Strict
| Lifetime

val oob : mode -> 'a1 res

val ooob : mode -> 'a1 outcome

type ast = { a_vars : (var -> Zbig.t);
             a_ptrs : (pvar -> ((int * int) * int) option);
             a_inst : (int -> cell list option);
             a_own : (oname -> int option); a_next : int; a_ninst : int;
             a_in : Zbig.t list; a_isl : Zbig.t list; a_fl : finterp }

val a_arr : ast -> oname -> (int * cell list) option

val a_cell : ast -> int -> int -> int -> cell option

val quotm : mode -> bool -> Zbig.t -> Zbig.t -> Zbig.t res

val aeval : mode -> ast -> expr -> Zbig.t res

val afind_from : ast -> int list -> int -> (int * int) option

val afind : ast -> int -> (int * int) option

val a_set_inst : ast -> (int -> cell list option) -> ast

val a_set_vars : ast -> (var -> Zbig.t) -> ast

val aevals : mode -> ast -> expr list -> Zbig.t list res

val a_set_ptrs : ast -> (pvar -> ((int * int) * int) option) -> ast

val a_close : oname -> ast -> ast

val a_link_ok : ast -> pvar -> pvar -> bool

val aexec : mode -> int -> stmt -> ast -> ast outcome

val cinitf : finterp -> Zbig.t list -> Zbig.t list -> cst

val ainitf : finterp -> Zbig.t list -> Zbig.t list -> ast

val cinit : Zbig.t list -> Zbig.t list -> cst

val ainit : Zbig.t list -> Zbig.t list -> ast

type genv = ((oname * kind) * phys) list

val entry_phys : ((oname * kind) * phys) -> phys

val lookup : genv -> oname -> (kind * phys) option

val innermost_on : genv -> oname -> bool

val is_buf : genv -> oname -> bool

val phys_free_for : genv -> kind -> phys -> bool

val wfe : genv -> expr -> bool

val no_recur : stmt -> bool

val rec_closed : stmt -> bool

val wf : genv -> stmt -> bool

type ety =
| TyInt
| TyChar
| TyStruct of string
| TyU32
| TyI64
| TyU64
| TyBool
| TyF32
| TyF64
| TyI8
| TyU8
| TyI16
| TyU16
| TyStr

type sbop =
| SAnd
| SOr
| SXor
| SShl
| SShr

type sx =
| XNum of Zbig.t
| XChr of Zbig.t
| XVar of string
| XLt of sx * sx
| XLe of sx * sx
| XGt of sx * sx
| XGe of sx * sx
| XEq of sx * sx
| XNe of sx * sx
| XAnd of sx * sx
| XNot of sx
| XLtSize of sx * string
| XDeref of string
| XIndex of string * sx
| XArith of aop * sx * sx
| XArrow of string * string
| XIndexF of string * sx * string
| XNotNull of string
| XNotNullF of string * string
| XPtrEq of bool * string * string
| XDiv of bool * sx * sx
| XFits of aop * sx * sx
| XPtrOf of string
| XNull
| XSizeof of string
| XLtSizeof of sx * string
| XOr of sx * sx
| XCall of int * string * sx list
| XGet of sx
| XNumT of ety * Zbig.t
| XBool of bool
| XCast of ety * sx
| XSize of string
| XFlt of bool * string
| XBit of sbop * sx * sx
| XUn of bool * sx
| XIdxOf of string * string
| XStr of string
| XSDeref of string
| XAlive of string
| XPAt of bool * string * sx
| XEmpty of string
| XCond of ety * sx * sx * sx

type arg =
| AExp of sx
| AName of string
| ANull

type cdst =
| DBool
| DNone
| DVar of ety * string
| DAuto of string
| DSet of string
| DPtr of ety * string
| DPtrSet of ety * string
| DObj of string * string
| DObjSet of string * string

type callee =
| CFree of string
| CMeth of string * string * string

type fkind =
| FRoot
| FBool
| FVoid
| FVal of ety
| FPtrT of ety
| FObj of string
| FClos

type param =
| PVal of ety * string
| PRef of ety * string
| PPtr of ety * string
| PBuf of ety * string
| PStruct of string * string
| PObjV of string * string
| PFn of fkind * ety list * string
| PPool of ety * string
| PView of string
| PMap of ety * ety * string
| PSlots of ety * string

type fpinit =
| FPName of string
| FPCond of sx * string * string

type sop =
| SoResize
| SoTrunc
| SoClear
| SoEmplace
| SoErase
| SoMark
| SoSet
| SoSetF of string

type item =
| IScope of string
| IScratch of string
| IBuf of ety * string
| IVar of ety * string * sx
| ISet of string * sx
| IRead of string
| IArith of aop * string * sx * sx
| IPtrNull of ety * string
| IPtrMake of ety * string * string * sx list
| IPush of string * sx list
| IPtrAddr of ety * string * string * sx
| IPtrCopy of ety * string * string
| IPtrSet of ety * string * string
| IPtrSetNull of ety * string
| IStore of string * sx
| IWrite of string * sx * sx
| ITrunc of string * sx
| IClear of string
| IIf of sx * item list * item list
| IFor of string * sx * bool * item list
| IWhile of sx * item list
| IArrowSet of string * string * sx
| IWriteF of string * sx * string * sx
| IPtrField of ety * string * string * string
| IPtrAddrF of ety * string * string * sx * string
| ILocal of string * string * arg list
| ICall of int * callee * cdst * arg list
| IFail
| IDivCk of bool * string * sx * string
| ILit of string * string
| IView of string * string
| IArr of ety * string * int * sx list
| IPtrLoad of ety * bool * string * sx
| IReadOr of string * item list
| IGuard of sx * item list
| IBreak
| IContinue
| IIsland of int * string list * string list
| IRec of string * ety * ((string * ety) * sx) list * string * string
   * item list
| IRecur of ety * ((string * ety) * sx) list * string
| IRet of arg
| IObjCopy of string * string * string
| IObjSet of string * string * string
| IPool of ety * string
| IPoolMake of ety * string * string * sx list
| IFree of string * arg
| IRecBuf of string * string list
| IRecPush of string * string list * string * sx list
| IForEach of int * string * string list
   * ((string * string) * item list) list * item list option
| ITextView of string * string * ety
| IHRet
| IRange of ety * bool * string * string * item list
| IMove of ety * string * string
| IAlias of bool * ety * string * string
| ILam of string * int * (param * bool) list * param list * fkind * item list
| IClos of string * string * sx list
| IFnPtr of bool * string * fkind * ety list * string list * fpinit
| IFnSet of string * fpinit
| IRecEdit of int * string * string list
   * ((string * string) * item list) list
| IRecMark of string * string * string list
| IRecTrunc of string * string * string list
| IRecClear of string * string list
| IPoolT of ety * string
| IPoolIdx of ety * string * string * sx list
| ISafe of ety * string * string * sx
| ISafeStore of string * sx
| IPWrite of bool * string * sx * sx
| ICheck of sx
| IPtrLocal of ety * string * string
| IPtrRe of string * string
| IRecReadAt of int * string * string * string list
   * ((string * string) * item list) list * item list option
| IHeapNew of ety * string * string * sx list
| IHeapDel of string
| IEscNew of ety * string * string * sx list
| IMap of ety * ety * string
| IMapPut of int * string * sx * sx
| IMapGet of int * ety * string * string * sx * sx
| IMapHas of int * string * string * sx
| IMapDel of int * string * sx
| ISlots of ety * string
| ISlotOp of int * sop * string * sx list
| IStr of string * string * sx list

type lw =
| W32
| W16
| W8

type fdecl =
| FScalar of ety * string * sx
| FPtr of ety * string
| FBuf of ety * string
| FStruct of string * string
| FLink of lw * bool * ety * string * bool
| FText of ety * string
| FArrF of ety * ety * string
| FFn of fkind * ety list * string * string
| FBase of string
| FSlots of ety * string
| FArr of ety * string * int * sx list

type fn = { fn_name : string; fn_kind : fkind; fn_params : param list;
            fn_body : item list; fn_ret : arg }

type sdecl = { sd_name : string; sd_fields : fdecl list; sd_ctor : fn option;
               sd_dtor : item list option; sd_methods : fn list }

type targ =
| TAType of ety
| TAVal of Zbig.t
| TALam of string

type tmpl = { tm_params : (string * ety option) list; tm_fn : fn;
              tm_insts : targ list list }

type gdecl = { gl_spell : int; gl_const : bool; gl_t : ety; gl_name : 
               string; gl_init : sx }

type stmpl = { stm_params : (string * ety option) list; stm_decl : sdecl;
               stm_insts : targ list list }

type file = { fl_structs : sdecl list; fl_fns : fn list;
              fl_tmpls : tmpl list; fl_globals : gdecl list;
              fl_stmpls : stmpl list }

val ety_eqb : ety -> ety -> bool

val is_scalar : ety -> bool

val fd_name : fdecl -> string

val find_struct : sdecl list -> string -> sdecl option

val find_fn : fn list -> string -> fn option

val find_method : sdecl list -> string -> string -> fn option

val derives_f : int -> sdecl list -> string -> string -> bool

val derives : sdecl list -> string -> string -> bool

val index_of : string list -> string -> int

val digit : int -> string

val digits_fuel : int -> Zbig.t -> string

val string_of_Z : Zbig.t -> string

val string_of_nat : int -> string

val arrow : string -> string -> string

val dot : string -> string -> string

val nodup_str : string list -> bool

val dedup : string list -> string list

val codes : string -> Zbig.t list

val is_nil : 'a1 list -> bool

type leaf =
| LS of ety
| LP of ety
| LL of lw * bool * ety

val leaves : int -> sdecl list -> string -> (string * leaf) list

val sfuel : sdecl list -> int

val lvs : sdecl list -> ety -> (string * leaf) list

val arity : sdecl list -> ety -> int

val leaf_at : (string * leaf) list -> string -> int -> (int * leaf) option

val leaf_of : sdecl list -> ety -> string -> (int * leaf) option

val sub_leaves : (string * leaf) list -> string -> int -> (int * string) list

val objs : int -> sdecl list -> string -> (string * string) list

val assoc : (string * 'a1) list -> string -> 'a1 option

val field_struct : sdecl list -> string -> string -> string option

val link_free : sdecl list -> string -> bool

val plain : int -> sdecl list -> string -> bool

val elem_ok : sdecl list -> ety -> bool

val is_link : leaf -> bool

val self_fields : sdecl list -> string -> string list

val is_self : sx -> bool

val self_suffix : sx list -> bool

val holds_ptrs : sdecl list -> ety -> bool

val rec_fixed : sdecl list -> string list -> bool

val has_links : sdecl list -> ety -> bool

type lk =
| KScal of ety
| KPtr of ety
| KBufk of ety
| KArr of ety * int * sx list

val lfields : int -> sdecl list -> string -> (string * lk) list

val lfs : sdecl list -> string -> (string * lk) list

val vplain : int -> sdecl list -> string -> bool

val agg_ok : sdecl list -> string -> bool

val sleaves : sdecl list -> string -> (string * ety) list

val obj_copy : sdecl list -> string -> string -> string -> bool -> item list

val sinits : int -> sdecl list -> string -> (string * sx) list

val ptr_names : sdecl list -> ety -> string -> string list

val is_num_t : ety -> bool

val small_t : ety -> bool

val text_len_t : ety -> bool

val is_flt_t : ety -> bool

val is_arith_t : ety -> bool

val f32_t : ety -> bool

val t_bits : ety -> Zbig.t

val unsig_t : ety -> bool

val wide_t : ety -> bool

val prom_t : ety -> ety

val common_t : ety -> ety -> ety

val widens_t : ety -> ety -> bool

val t_lo : ety -> Zbig.t

val t_mod : ety -> Zbig.t

val in_t : ety -> Zbig.t -> bool

val lit_ok : ety -> Zbig.t -> bool

val lit_val : sx -> Zbig.t option

val opnd_ok : ety -> sx -> ety -> bool

val small_widens : ety -> ety -> bool

val conv_ok : ety -> sx -> ety -> bool

val is_digit : char -> bool

val all_digits : string -> bool

val nonempty : string -> bool

val split_at : char -> string -> string * string option

val unsigned_flit : string -> bool

val flit_ok : string -> bool

val math_name : string -> bool

val math_f32 : string -> bool

val math_two : string -> bool

val math_cxx : string -> string

val math_call : int -> string -> sx list -> sx

val z_of_digits : Zbig.t -> string -> Zbig.t

val int_of_flit : string -> Zbig.t option

val rnorm : ety -> var -> stmt list

val rn_sx : (string -> string) -> sx -> sx

val rn_arg : (string -> string) -> arg -> arg

val rn_dst : (string -> string) -> cdst -> cdst

val rn_leaf : (string -> string) -> item -> item

val vtmp : int -> string

val hoist_sx : sx -> item list * sx

val hoist_list : sx list -> item list * sx list

val hoist_arg : arg -> item list * arg

val hoist_args : arg list -> item list * arg list

val hoist_item : item -> item list

val hoist_items : item list -> item list

val sx_calls : sx -> bool

val may_jump : item -> bool

val block_jumps : item list -> bool

val has_ret : item -> bool

val block_rets : item list -> bool

val rename_with : (string * string) list -> string -> string -> string

val bind_args :
  sdecl list -> string -> param list -> arg list -> (item
  list * (string * string) list) option

val ret_items : sdecl list -> fn -> item list

val zero_of : ety -> sx

val ret_pre : sdecl list -> fn -> item list

val ret_post : sdecl list -> fn -> item list

val body_items : sdecl list -> fn -> item list

val dst_items : sdecl list -> ety -> cdst -> string -> item list

val fail_with : item list -> item list

val opens_owner : item -> bool

val calls_g : string -> item -> bool

val is_rec : fn -> bool

val fret_ty : fn -> ety

val dtor_fn : item list -> fn

val callees_item : item -> string list

val fn_callees : fn list -> string -> string list

val closure : fn list -> int -> string list -> string list

val reaches : fn list -> string -> string -> bool

val in_group : fn list -> string -> string -> bool

val rec_group : fn list -> string -> fn list

val calls_this : string -> item -> bool

val recursive : fn list -> string option -> fn -> bool

val this_calls : item -> string list

val mcallees : fn list -> string -> string list

val mclosure : fn list -> int -> string list -> string list

val mreaches : fn list -> string -> string -> bool

val mrecursive : fn list -> fn -> bool

val mrec_group : fn list -> string -> fn list

val methods_of : sdecl list -> string -> fn list

val mpfx : string -> int -> string

val mark_g : string -> (int * fn) list -> bool -> item -> item list

val ref_params : param list -> string list

val sx_names : sx -> string list

val arg_names : arg -> string list

val dst_names : cdst -> string list

val fp_names : fpinit -> string list

val item_names : item -> string list

val pptrs : param list -> (ety * string) list

val pv_name : string -> string

val pload_item : (ety * string) list -> item -> item list

val pload_items : (ety * string) list -> item list -> item list

val rec_free : string list -> item list -> bool

val nptrs : string list -> bool -> item -> (ety * string) list

val fn_nptrs : string list -> fn -> (ety * string) list

val nconv : string list -> item -> item list

val nret : arg -> arg

val nret_item : item -> item

val rfn : fn -> fn

val str_pos : string -> string list -> int

val kflds : file -> string -> fdecl list

val cb : string -> int -> string -> string

val rec_decl :
  file -> (string -> string) -> string -> string list -> item list

val rec_push :
  file -> (string -> string) -> string -> string list -> string -> sx list ->
  item list

val rec_binds :
  file -> (string -> string) -> string -> int -> string -> string -> item list

val rec_fbufs :
  file -> (string -> string) -> string -> string list -> (int * string) list

val rec_nums : string list -> int list

val rec_clear :
  file -> (string -> string) -> string -> string list -> item list

val rec_mark :
  (string -> string) -> string -> string -> string list -> item list

val rec_trunc :
  file -> (string -> string) -> string -> string -> string list -> item list

val rec_wb :
  file -> (string -> string) -> string -> int -> string -> string -> item list

val hren : (string -> string) -> string -> string -> string

val reads : item list -> string list -> item list

val inl :
  file -> int -> (string -> string) -> string -> item list -> fkind -> item
  list -> item list option

val callables : file -> int

val item_calls : item -> bool

val items_calls : item list -> bool

val rret : item -> item

val inline_root : file -> fn -> item list option

val param_names : param list -> string list

val decls_item : sdecl list -> item -> string list

val decls_block : sdecl list -> item list -> string list

val fors_item : item -> string list

val fors_block : item list -> string list

val remove_all : string -> string list -> string list

val own_names : sdecl list -> fn -> string list

val max_arity : sdecl list -> int

val temps : sdecl list -> string list

val root_body : file -> fn -> item list

val names : file -> fn -> string list

type nk =
| NBuf of ety
| NPtr of ety
| NLit of int
| NVar of ety
| NOther
| NText of string * ety

val kinds_item : (string * nk) list -> item -> (string * nk) list

val kinds_list : (string * nk) list -> item list -> (string * nk) list

val nk_of : (string * nk) list -> string -> nk

val seqs : stmt list -> stmt -> stmt

val sty : sdecl list -> (string * nk) list -> sx -> ety

val cv : ety -> ety -> expr -> expr

val fcmp : ety -> (bool -> fop) -> expr -> expr -> expr

val stacks : string list -> phys list

val ex : sdecl list -> (string * nk) list -> string list -> sx -> expr

val exc : sdecl list -> (string * nk) list -> string list -> ety -> sx -> expr

val scratch_phys : int -> phys

val buf_phys : string list -> string -> phys

val fresh_ptr : string list -> pvar

val alloc_elem :
  sdecl list -> (string * nk) list -> string list -> ety -> pvar list ->
  string -> sx list -> stmt list

val wide_ty : ety -> bool

val size_cap : sdecl list -> string list -> ety -> string -> stmt list

val pids : sdecl list -> string list -> ety -> string -> pvar list

val fresh_ids : sdecl list -> string list -> ety -> pvar list

val load :
  sdecl list -> string list -> ety -> string -> string -> expr -> stmt

val el_item :
  sdecl list -> (string * nk) list -> string list -> int -> item -> (int ->
  stmt) -> stmt

val el :
  sdecl list -> (string * nk) list -> string list -> int -> item list -> stmt

val elab_root : file -> fn -> stmt

type tag =
| TVar of ety
| TPtr of bool * bool * ety
| TOwn of kind * ety
| TLoop
| TStr of string
| TLit of int
| TFin of Zbig.t * Zbig.t
| TPool of ety
| TRec of string list
| TText of ety
| TView of bool

type env = (string * tag) list

val lookup_tag : env -> string -> tag option

val int_max : Zbig.t

val is_int : env -> string -> bool

val fact_first : env -> string -> string -> bool

val nonneg_start : env -> sx -> bool

val var_ty : env -> string -> ety option

val buf_ty : env -> string -> ety option

val is_buf_name : env -> string -> bool

val is_text : env -> string -> bool

val is_view : env -> string -> bool

val pool_ty : env -> string -> ety option

val is_region : env -> string -> bool

val is_direct : env -> bool

val is_maynull : env -> bool

val ptr_tag : env -> string -> ((bool * bool) * ety) option

val is_rg : string -> bool

val is_lit : env -> string -> bool

val is_st : string -> bool

val slots_ty : env -> string -> ety option

val ptrf_ok : sdecl list -> env -> ety -> string -> string -> bool

val char_ok : Zbig.t -> bool

val str_ok : string -> bool

val char_esc : Zbig.t -> string option

val chr_ok : Zbig.t -> bool

val numeric : ety option -> bool

val flt_exact : Zbig.t -> bool

val fin_fits : ety -> Zbig.t -> Zbig.t -> bool

val bound_val : sx -> Zbig.t option

val calls_of_sx : sx -> string list

val calls_of_arg : arg -> string list

val uses_item :
  item -> ((string list * (string * string) list) * string list) option

val uses_block :
  item list -> ((string list * (string * string) list) * string list) option

val terminates : sdecl list -> fn list -> int -> item list -> bool

val pure_fn : sdecl list -> fn list -> string -> (ety list * ety) option

val rec_args_ok2 : param list -> param list -> arg list -> bool

val rec_args_ok : param list -> arg list -> bool

val no_open_owner : (string * tag) list -> bool

val str_list_eqb : string list -> string list -> bool

val handler_ok : item -> bool

val rec_item_ok : item -> bool

val rec_blk_item : item -> bool

val pparam_ok : string list -> item -> bool

val grp_call : bool -> string list -> callee -> bool

val rec_num_item : bool -> string list -> item -> bool

val rec_item_ok2 : bool -> string list -> bool -> item -> bool

val nptr_ok : bool -> string list -> string list -> item -> bool

val writes : string -> item -> bool

val has_dot : string -> bool

val any_div_name : string

val any_div : fn list -> bool

val with_any_div : file -> file

val any_null_name : string

val any_null : fn list -> bool

val with_any_null : file -> file

val ty : sdecl list -> fn list -> env -> sx -> ety option

val fits : sdecl list -> fn list -> env -> ety -> sx -> bool

val is_num : sdecl list -> fn list -> env -> sx -> bool

val int_like : sdecl list -> fn list -> env -> sx -> bool

val is_cond : sdecl list -> fn list -> env -> sx -> bool

val ptrval_ok : env -> ety -> sx -> bool

val leaf_ok : sdecl list -> fn list -> env -> leaf -> sx -> bool

val arrow_copy_ok : sdecl list -> env -> leaf -> sx -> bool

val store_ok : sdecl list -> fn list -> env -> leaf -> sx -> bool

val init_ok : sdecl list -> fn list -> env -> ety -> sx list -> bool

val struct_tags : sdecl list -> bool -> string -> string -> env

val param_tags : sdecl list -> param list -> env

val param_ok : sdecl list -> param -> bool

val arg_ok : sdecl list -> fn list -> env -> param -> arg -> bool

val ref_names : param list -> arg list -> string list

val alias_free : string list -> bool

val args_ok : sdecl list -> fn list -> env -> param list -> arg list -> bool

val kind_fields : sdecl list -> string -> fdecl list option

val text_ok : ety -> string -> bool

val rec_vals_ok :
  sdecl list -> fn list -> env -> fdecl list -> sx list -> bool

val binder_tags : string -> fdecl list -> env

val dst_ok : sdecl list -> bool -> env -> fkind -> cdst -> env option

val target_of : sdecl list -> fn list -> env -> callee -> fn option

val ptrfield_ty_ok : sdecl list -> ety -> ety -> string -> bool

val ends_ret : item list -> bool

val chk_item :
  sdecl list -> fn list -> bool -> env -> item -> (env -> bool) -> bool

val chk_k :
  sdecl list -> fn list -> bool -> env -> item list -> (env -> bool) -> bool

val fkind_eqb : fkind -> fkind -> bool

val ref_sig_eqb : param list -> param list -> bool

val fkind_nofail : fkind -> bool

val ret_ok : sdecl list -> fn list -> fn -> env -> bool

val fn_env : sdecl list -> string option -> fn -> env

val chk_fn : sdecl list -> fn list -> string option -> fn -> bool

val field_lit_ok : ety -> sx -> bool

val sdecl_ok : sdecl list -> fn list -> string list -> sdecl -> bool

val structs_ok : sdecl list -> fn list -> string list -> sdecl list -> bool

val root_ok : file -> fn -> bool

val check_file0 : file -> bool

val concat_map : ('a1 -> string) -> 'a1 list -> string

val sep : ('a1 -> string) -> 'a1 list -> string

val sepj : string list -> string

val nl : string

val quote : string

val char_lit : Zbig.t -> string

val str_chr : Zbig.t -> string

val split_on : char -> string -> string list

val trim_sp : string -> string

val has_dollar : string -> bool

val last_dseg : string -> string -> string

val lam_targ_text : string -> string

val cfn : string -> string

val nm : string -> string

val prec : sx -> int

val pc : sx -> string

val cty : ety -> string

val aop_name : aop -> string

val mx :
  (ety -> ety) -> (string -> sx) -> (string -> string) -> (string -> string)
  -> (int -> string -> sx list -> sx) -> (sx -> sx) -> sx -> sx

val ma :
  (ety -> ety) -> (string -> sx) -> (string -> string) -> (string -> string)
  -> (int -> string -> sx list -> sx) -> (sx -> sx) -> arg -> arg

val md : (ety -> ety) -> (string -> string) -> cdst -> cdst

val mc : (string -> string) -> (string -> string) -> callee -> callee

val mp : (ety -> ety) -> (string -> string) -> param -> param

val mk : (ety -> ety) -> fkind -> fkind

val mfp :
  (ety -> ety) -> (string -> sx) -> (string -> string) -> (string -> string)
  -> (int -> string -> sx list -> sx) -> (sx -> sx) -> fpinit -> fpinit

val mi :
  (ety -> ety) -> (string -> sx) -> (string -> string) -> (string -> string)
  -> (int -> string -> sx list -> sx) -> (callee -> arg list -> arg list) ->
  (sx -> sx) -> (item -> item) -> item -> item

val mfn :
  (ety -> ety) -> (string -> sx) -> (string -> string) -> (string -> string)
  -> (int -> string -> sx list -> sx) -> (callee -> arg list -> arg list) ->
  (sx -> sx) -> (item -> item) -> fn -> fn

val alias_nm : string -> string -> string -> string

val ren_item : string -> string -> item -> item

val hits : string -> string list -> bool

val mentions : string -> item list -> bool

val isize : item -> int

val bsize : item list -> int

val sx_sites : sx -> int list

val item_sites : item -> int list

val max_site : item list -> int

val resizes : string -> item -> bool

val mark_ok : string -> string -> item -> bool

val str_index : string -> string list -> int option

val fn_refs : fn list -> fn -> string list

val reach_set : fn list -> int -> string list -> string list

val reach2 : fn list -> string -> string -> bool

val in_group2 : fn list -> string -> string -> bool

val ploc_x : string -> string -> sx -> sx

val ploc_i : string -> string -> item -> item

val ploc : string -> string -> item -> item

val pre_targets : string -> item list -> string list

val idx_of : string -> string list -> Zbig.t -> Zbig.t

val w_read : ety -> string -> string list -> Zbig.t -> sx

val w_write : string -> string list -> Zbig.t -> sx -> item list

val scalar_ety : ety -> bool

val may_bind : string -> item -> bool

val ploc_wx : ety -> string -> string -> string list -> sx -> sx

val ploc_wi : string -> string -> string list -> item -> item

val ploc_w : ety -> string -> string -> string list -> item -> item

val writes_item : string -> item -> bool

val ty_code : ety -> string

val lam_mut : int -> bool

val lam_deduced : int -> bool

val lam_caps : (param * bool) list -> item list -> (param * bool) list

val lam_byref : (param * bool) list -> string -> bool

val lam_lcaps : int -> (param * bool) list -> item list -> (param * bool) list

val str_has : string -> string -> bool

val targ_has : string -> string -> bool

val lam_argl :
  (string * (string * arg list)) list -> string -> arg list -> arg list

val lam_sxl :
  (string * (string * arg list)) list -> string -> sx list -> sx list

val sig_name : fkind -> ety list -> string

val last_seg_acc : string -> string -> string

val last_seg : string -> string

val assigns_first : string -> int -> item list -> bool

val uninit_ok : string -> item list -> bool

val zn : string -> int -> string

val fresh_site : int -> int -> int

val fp_set : string -> string list -> fpinit -> item list option

val fp_target_ok : fn list -> fkind -> ety list -> string -> bool

val csig : fn list -> string list -> fkind -> ety list -> string list

val fsig_of :
  (string * (fkind * ety list)) list -> string -> (fkind * ety list) option

val dlf :
  (string * (fkind * ety list)) list -> (string * (string * arg list)) list
  -> string -> (string * arg list) option

val dpf :
  fn list -> string list -> (string * (fkind * ety list)) list ->
  (string * (fkind * string list)) list -> string -> (fkind * string list)
  option

val grp_member : fn list -> string -> string -> bool

val grp_calls : fn list -> string -> sx -> int

val refs_of_owner : param list -> string list

val ro_item : fn list -> string -> item -> bool

val grp_ro : fn list -> string -> bool

val quiet : fn list -> string -> param list -> string list -> sx -> bool

val owner_pure : param list -> bool -> bool

val hoist_grp :
  fn list -> string -> int -> int -> sx -> (item list * sx) * int

val hoist_ok :
  fn list -> string -> param list -> string list -> bool -> sx -> bool

val lam_call :
  (string * (fkind * ety list)) list -> (string * (string * arg list)) list
  -> int -> string -> sx list -> sx

val lam_args :
  (string * (string * arg list)) list -> callee -> arg list -> arg list

val rw_item :
  (string * (fkind * ety list)) list -> (string * (string * arg list)) list
  -> item -> item

val has_cond : sx -> bool

val cond_sx : int -> sx -> ((item list * sx) * int) option

val cond_list : int -> sx list -> ((item list * sx list) * int) option

val cond_args : int -> arg list -> ((item list * arg list) * int) option

val cond_item : int -> item -> ((item list * item) * int) option

val dsb :
  fn list -> string list -> (string * (fkind * ety list)) list -> string ->
  param list -> int -> string list -> bool -> int -> (string * (string * arg
  list)) list -> (string * (fkind * string list)) list -> string list -> int
  -> item list -> ((item list * fn list) * int) option

val targ_text : targ -> string

val inst_name : string -> targ list -> string

val dec_val : string -> Zbig.t -> Zbig.t option

val dec_of : string -> Zbig.t option

val exact_t : ety -> bool

val targ_expr :
  (string * ety option) list -> (string * targ) list -> string -> string
  option

val subst_name_p :
  (string * ety option) list -> (string * targ) list -> string -> string

val subst_ty : (string * targ) list -> ety -> ety

val subst_var :
  (string * targ) list -> (string * ety option) list -> string -> sx

val targ_ok : (string * ety option) -> targ -> bool

val all_some : 'a1 option list -> 'a1 list option

val lams_of : item -> item list

val find_lam :
  fn list -> string -> ((int * (param * bool) list) * item list) option

val lam_cparam : string -> (param * bool) -> (param * arg) option

val instantiate :
  fn list -> tmpl -> targ list -> (fn * (string * (string * arg list)) list)
  option

val pshape : param -> string

val pname_shape : param list -> string -> string

val lam_inst_ok :
  fn list -> string -> (string * (string * arg list)) list -> bool

val sinst_name : string -> targ list -> string

val lam_vcaps : fn list -> string -> (ety * string) list option

val sinst : fn list -> stmpl -> targ list -> sdecl option

val quiet_sx : sx -> bool

val quiet_items : int -> item list -> bool

val quiet_body : item list -> bool

val inherit_structs : sdecl list -> sdecl list -> sdecl list option

val stmpl_ok : sdecl list -> stmpl -> bool

val tmpl_ok : sdecl list -> tmpl -> bool

val const_val : gdecl -> sx option

val fn_mentions : string -> fn -> bool

val reach_fns : fn list -> fn -> fn list

val uses_glob : fn list -> string -> fn -> bool

val writes_glob : fn list -> string -> fn -> bool

val gl_used : fn list -> gdecl list -> fn -> (gdecl * bool) list

val gl_byref : gdecl -> bool

val gl_args : fn list -> gdecl list -> string -> arg list

val gl_param : (gdecl * bool) -> param

val rd : ety -> string -> item list

val fill_buf : sdecl list -> ety -> string -> string -> item list

val gl_start : sdecl list -> gdecl -> item list

val plain_elem : sdecl list -> ety -> bool

val gl_kind_ok : sdecl list -> gdecl -> bool

val mq_item : item -> item

val mq : fn -> fn

val meth_fns : sdecl list -> fn list

val glob_fn :
  sdecl list -> fn list -> gdecl list -> (string * sx) list -> string -> fn
  -> fn

val const_fn : (string * sx) list -> fn -> fn

val marks_item : bool -> item -> string list

val sd_has : sx -> bool

val sd_always : sx -> string list option

type pctx = { pc_pools : (string * (ety * bool)) list;
              pc_idx : (string * (string * string)) list;
              pc_safe : (string * (string * string)) list }

val slot_of : pctx -> string -> sx -> string option

val sp_map : pctx -> sx -> sx

val sp_x : pctx -> sx -> sx

val sp_chk : pctx -> sx -> (item list * sx) option

val sp_chks : pctx -> sx list -> (item list * sx list) option

val sp_inval : pctx -> string -> sx -> item list

val sets_idx : pctx -> item -> bool

val dsp : int -> pctx -> int -> item list -> (item list * int) option

val ds_fn :
  sdecl list -> fn list -> string list -> (string * (fkind * ety list)) list
  -> string list -> string -> (string * (string * arg list)) list -> fn ->
  (fn * fn list) option

val ds_factory :
  sdecl list -> fn list -> string list -> (string * (fkind * ety list)) list
  -> string list -> fn -> fn list option

val is_factory : fn -> bool

val ds_field : fn list -> string list -> fdecl -> fdecl option

val ds_struct :
  sdecl list -> fn list -> string list -> (string * (fkind * ety list)) list
  -> string list -> sdecl -> (sdecl * fn list) option

val fp_addr : item -> string list

val amp_names : string list -> string list

val fn_addr : fn -> string list

val pvals : fn -> ety list

val amp_x : fn list -> string list -> string -> sx

val amp_fn : fn list -> string list -> fn -> fn

val mk_disp : fn list -> string list -> fkind -> ety list -> fn

val fp_addrs : sdecl list -> fn list -> string list

val fp_fields : sdecl list -> (string * (fkind * ety list)) list

val dedup_sig : (fkind * ety list) list -> (fkind * ety list) list

val is_recat : sx -> string option

val recat_scan : int -> string -> string -> item list -> bool

val recat_ok : int -> item list -> bool

val rd_expand : item -> item

val rd_fn : fn -> fn option

val rd_struct : sdecl -> sdecl option

val rd_file : file -> file option

val sd_deps : sdecl -> string list

val take_ready : string list -> sdecl list -> (sdecl * sdecl list) option

val order_structs : int -> sdecl list -> sdecl list

val sl_v : string -> string

val sl_m : string -> string

val sl_c : string -> string

val sl_t : int -> string -> string

val sl_flds : sdecl list -> ety -> ((string * ety) * sx) list option

val sl_leaves : int -> sdecl list -> string -> (string * ety) list

val sl_obj : sdecl list -> string -> string -> (string * ety) list

val sl_decls : sdecl list -> item -> (string * ety) list

val sl_pdecls : sdecl list -> param list -> (string * ety) list

val sl_args : param list -> arg list -> arg list

val sl_callee : sdecl list -> fn list -> callee -> param list

val sl_ctor_ps : sdecl list -> string -> param list

val sl_is : (string * ety) list -> string -> bool

val sl_fld :
  sdecl list -> (string * ety) list -> string -> string -> (ety * sx) option

val sl_all : sx list -> sx -> sx

val sl_full : string -> sx -> sx

val sl_empty : string -> sx -> sx

val sl_atom : sx -> bool

val sl_ix : bool -> int -> sx -> item list * sx

val sl_sx :
  sdecl list -> (string * ety) list -> bool -> bool -> sx -> (item list * sx
  list) * sx

val sl_val : sdecl list -> (string * ety) list -> sx -> item list * sx

val sl_cond :
  sdecl list -> (string * ety) list -> bool -> sx -> item list * sx

val sl_vals :
  sdecl list -> (string * ety) list -> sx list -> item list * sx list

val sl_put :
  string -> sx -> ((string * ety) * sx) list -> sx list -> item list

val sl_add : string -> aop -> item

val sl_op :
  sdecl list -> (string * ety) list -> int -> sop -> string -> sx list ->
  item list option

val sl_arg : sdecl list -> (string * ety) list -> arg -> item list * arg

val sl_item :
  sdecl list -> fn list -> (string * ety) list -> item -> item list option

val sl_fn :
  sdecl list -> fn list -> gdecl list -> string option -> fn -> fn option

val sl_struct : sdecl list -> fn list -> gdecl list -> sdecl -> sdecl option

val sl_any : sdecl list -> fn list -> bool

val sl_file :
  gdecl list -> sdecl list -> fn list -> (sdecl list * fn list) option

val sn : string -> string

val st_max : sx

val st_enc : sx -> sx

val st_none : sx -> sx

val st_vals : sx -> string list

val st_arg_vals : arg -> string list

val st_ivals : item -> string list

val st_uses : sx -> string list

val st_arg_uses : arg -> string list

val st_iuses : item -> string list

val is_str : ety -> bool

val st_par : param -> bool

val st_kind : fkind -> bool

val st_any : item -> bool

val st_fpar : param -> bool

val st_ffd : fdecl -> bool

val st_fd : fdecl -> bool

val st_fn_any : fn -> bool

val sd_fns0 : sdecl -> fn list

val st_keys : sdecl list -> fn list -> (string * fn) list

val st_ckey : callee -> string

val st_in : sdecl list -> fn list -> string list -> string -> bool

val st_esc : fn list -> bool

val st_builtin : string -> bool

val st_xmut : sdecl list -> fn list -> string list -> sx -> bool

val st_amut : sdecl list -> fn list -> string list -> arg -> bool

val st_ctor : sdecl list -> fn list -> string list -> string -> bool

val st_mut : sdecl list -> fn list -> string list -> item -> bool

val st_fmut : sdecl list -> fn list -> string list -> fn -> bool

val st_isc : string list -> string -> bool

val st_rng : string -> sx -> sx

val st_sum : string list -> sx -> sx option

val st_isstr : sdecl list -> fn list -> string -> bool

type stp =
| PQ of string
| PC of sx

val st_under : sx -> stp list -> stp list

val st_pstr : sdecl list -> fn list -> string -> int -> bool

val st_give : string list -> bool -> sx -> sx -> sx

val st_sx :
  sdecl list -> fn list -> string list -> string -> sx -> stp list * sx

val st_fault : item list

val st_zero : item list

val st_decl : stp list -> item list

val st_read : stp list -> item list

val st_len : string -> item list

val st_new : string -> item list

val st_clamp : string -> item list

val st_flat : sx -> bool

val st_put : string -> sx -> item list

val st_quiet : string -> item

val st_take : string -> item list

val st_grow : string -> string list -> item list

val st_bad : sx -> bool

val st_add : string list -> string list -> sx -> sx option

val st_with : string list -> string -> string list -> string list

val st_ok : sdecl list -> fn list -> string list -> sx list -> bool

val st_item :
  sdecl list -> fn list -> string list -> string list -> string list -> bool
  -> item list -> string list -> string -> item -> (item list * string list)
  option

val st_fn_with :
  sdecl list -> fn list -> string list -> bool -> fn -> fn option

val st_fn : sdecl list -> fn list -> string list -> fn -> fn option

val st_struct : sdecl list -> fn list -> string list -> sdecl -> sdecl option

val st_file :
  gdecl list -> sdecl list -> fn list -> (sdecl list * fn list) option

val desugar_file0 : file -> file option

val hn_any : item -> bool

val hn_in : item list -> bool

val mk_any : item -> bool

val mk_ctx : bool -> item -> bool

val mk_fn_bad : fn -> bool

val sd_fns : sdecl -> fn list

val all_fns : file -> fn list

val hsz : item -> int

val hbsize : item list -> int

val hn_scope : int -> string list -> item list -> bool

val hn_body : item list -> bool

val hd_find : string -> item list -> item list -> (ety * item list) option

val hd_ty : sdecl list -> string list -> ety -> bool

val is_scope_it : item -> bool

val hd_blk :
  sdecl list -> string list -> int -> item list -> item list -> bool

val hd_body : sdecl list -> string list -> item list -> bool

val tparams : (string * ety option) list -> string list

val esc_rg : string -> string

val hn_expand : item -> item

val esc_tg : item -> string list

val esc_ins : string list -> int -> item list -> item list

val esc_fn : fn -> fn

val hn_fn : fn -> fn

val hn_struct : sdecl -> sdecl

val sd_bodies : sdecl -> item list list

val sd_link : sdecl -> bool

val hd_file : file -> bool

val hn_file : file -> file option

val ft_etys : ety list

val ft_fail_nm : ety -> string

val ft_catch_nm : ety -> string

val ft_reserved : string -> bool

val ft_fail_ty : string -> ety option

val ft_catch_ty : string -> ety option

val ft_any_ty : string -> ety option

val ft_throw : item -> (ety * sx) option

val ft_catch : item -> ((((int * ety) * string) * string) * arg list) option

val ft_names : item -> string list

val ft_direct : fn -> string list

val ft_th : fn list -> int -> string list -> string list

val ft_nodtor : int -> sdecl list -> string -> bool

val ft_ety_ok : sdecl list -> ety -> bool

val ft_param_ok : sdecl list -> param -> bool

val ft_in : string list -> string -> bool

val ft_bad : string list -> string -> bool

val ft_clean : string list -> string list -> bool

val ft_kind : fn list -> string -> fkind option

val ft_flags : arg list

val ft_jumpable : sdecl list -> item -> bool

val ft_it :
  sdecl list -> fn list -> string list -> ety -> bool -> item -> item -> item
  list option

val ft_blk :
  sdecl list -> fn list -> string list -> ety -> bool -> item -> item list ->
  item list option

val ft_cvars : item -> string list

val ft_rn1 : string -> string -> string option

val ft_rn : string list -> string -> string

val ft_fn : sdecl list -> fn list -> string list -> ety -> fn -> fn option

val ft_all : ('a1 -> 'a2 option) -> 'a1 list -> 'a2 list option

val ft_file : file -> file option

val sx_arg : param -> sx -> arg

val rp_call : fn list -> ety -> sx -> (item * string) option

val rp_item : fn list -> ety -> item -> item list

val rp_fn : fn list -> fn -> fn

val rp_file : file -> file

val up_rg : string

val ue_has : item -> bool

val nosx : sx -> bool

val ue_ok : item -> bool

val ue_rn : (string -> string) -> item -> item

val ue_rp : item -> bool

val ue_fn : fn -> bool

val ue_call : sdecl list -> fn list -> string -> item -> item list

val ue_blk :
  sdecl list -> fn list -> int -> string list -> item list -> item list

val ue_fnb : sdecl list -> fn list -> fn -> fn

val ue_file : file -> file

val hm_tn : ety -> string

val hm_sname : ety -> ety -> string

val hm_struct : (ety * ety) -> sdecl

val hm_t : int -> string -> string

val hm_decls : item -> (string * (ety * ety)) list

val hm_pdecls : param list -> (string * (ety * ety)) list

val hm_loop : int -> string -> sx -> item list -> item

val hm_item : (string * (ety * ety)) list -> item -> item list option

val hm_fn : fn -> fn option

val hm_types : file -> (ety * ety) list

val hm_uniq : string list -> (ety * ety) list -> sdecl list

val hm_file : file -> file option

val rg_n : string -> ety -> string

val rg_types : item -> ety list

val dedup_ety : ety list -> ety list

val pt_decls : item -> (string * ety) list

val fn_ptrs : fn -> (string * ety) list

val pt_of : (string * ety) list -> string -> ety option

val dl_names : item -> string list

val dl_n : string -> ety -> string

val dl_ty : ety -> ety

val dl_struct : ety -> sdecl

val dl_flds : fdecl list -> ((string * ety) * bool) list option

val dl_fields : sdecl list -> ety -> ((string * ety) * bool) list option

val dl_vals :
  string -> ((string * ety) * bool) list -> sx list -> (item
  list * (string * sx) list) option

val dl_new :
  sdecl list -> ety -> string -> string -> sx list -> item list option

val rg_key : callee -> string

val rg_up : string list -> int -> int -> item list -> bool

val is_dl : ety list -> ety -> bool

val dl_makes : ety list -> string list -> int -> int -> item list -> bool

val dl_uses : ety list -> string list -> item -> bool

val hn_other : item -> bool

val rg_bufs : ety list -> ety list -> bool -> string -> item list

val rg_names : ety list -> string -> arg list

val dl_args : ety list -> string -> arg list

val dl_owner : bool -> string list -> string option

val rg_blk :
  sdecl list -> ety list -> ety list -> string list -> string list -> string
  list -> (string -> ety option) -> bool -> int -> string list -> item list
  -> item list option

val rg_fn :
  sdecl list -> ety list -> ety list -> string list -> string list -> string
  list -> string -> fn -> fn option

val rg_struct :
  sdecl list -> ety list -> ety list -> string list -> string list -> string
  list -> sdecl -> sdecl option

val dl_bad : ety list -> bool -> item -> bool

val dl_types : file -> ety list option

val dl_ok : file -> ety list -> bool

val rg_keys : file -> (string * fn) list

val dl_iter : file -> (string list -> fn -> bool) -> string list

val dl_need : file -> ety list -> string list

val dl_cd : file -> ety list -> bool

val rg_file0 : file -> file option

val rg_file : file -> file option

val rq_item : bool -> string list -> item -> item list

val rq_fn : fn list -> fn list option -> fn -> fn

val rq_file : file -> file

val mu_make : item -> bool

val mu_del : item -> bool

val mu_any : (item -> bool) -> item -> bool

val mu_scopes : item -> string list

val mu_item : string list -> item -> item

val mu_fn : fn -> fn

val mu_struct : sdecl -> sdecl

val mu_file : file -> file option

val desugar_file : file -> file option

val nodup_nat : int list -> bool

val call_sites : item -> int list

val fe_sites : item -> int list

val fn_sites_ok : fn -> bool

val sites_ok : file -> bool

val names_closed : file -> fn -> bool

val check_file : file -> bool

val check_file_div : file -> bool

val owner_kind : env -> string -> kind option

val buf_ety : env -> string -> ety

val cinit_struct : int -> sdecl list -> string -> sx list -> string * sx list

val cinit_text : sdecl list -> ety -> sx list -> string

val cmake_args : sdecl list -> ety -> sx list -> string

val carg : arg -> string

val cparam : param -> string

val cret : fkind -> string

val fp_text : fpinit -> string

val call_text : callee -> arg list -> string

val arr_tags : sdecl list -> string -> string -> env

val pi_cpp :
  sdecl list -> string -> string -> env -> string list -> item -> (env ->
  string list -> string) -> string

val print_cpp_block :
  sdecl list -> string -> string -> env -> string list -> item list -> string

val fn_tail : fn -> string

val stop_cpp : fn -> string

val print_fn_in : env -> sdecl list -> string option -> string -> fn -> string

val print_fn_as : sdecl list -> string option -> string -> fn -> string

val print_cpp_fn : file -> fn -> string

val print_cpp_tmpl : file -> tmpl -> string

val print_cpp_stmpl_hdr : stmpl -> string

val print_cpp_global : gdecl -> string

val cfield : fdecl -> string

val print_cpp_struct : sdecl list -> sdecl -> string

val print_cpp_stmpl : sdecl list -> stmpl -> string

val dots : string -> string

val gv : string -> string

val gsan : string -> string

val gty : ety -> string

val is_constx : sx -> bool

type gk =
| GVar of ety
| GPtr of bool * ety
| GBuf of ety
| GReg
| GLit
| GObj of string

type gtab = (string * gk) list

val load_nn : sdecl list -> gtab -> sx -> bool

val obj_gk : sdecl list -> string -> string -> gtab

val gk_item : sdecl list -> gtab -> item -> gtab

val gk_list : sdecl list -> gtab -> item list -> gtab

val param_gk : sdecl list -> param list -> gtab

val fn_gk : sdecl list -> string option -> fn -> gtab

val renull_item : sdecl list -> gtab -> item -> string list

val renull_pass : sdecl list -> gtab -> item list -> gtab

val needs_drop : int -> sdecl list -> string -> bool

val needs_init : int -> sdecl list -> string -> bool

val obj_args : sdecl list -> string -> string -> string list

val drop_call : sdecl list -> string -> string -> string

val nondet : ety -> string

val makes_item : item -> ety list

val rv_name : string -> string

val rv_decl : sdecl list -> string -> string

val rv_value : sdecl list -> string -> string -> string

val rv_take : sdecl list -> string -> string -> string -> bool -> string

val rec_ty : string list -> string

val hmark : string

val gsty : sdecl list -> gtab -> fn list -> sx -> ety

val isbool : sdecl list -> gtab -> fn list -> sx -> bool

val pg : sdecl list -> gtab -> fn list -> sx -> string

val pgc : sdecl list -> gtab -> fn list -> sx -> string

val praw : sdecl list -> gtab -> fn list -> sx -> string option

val pt : sdecl list -> gtab -> fn list -> ety -> sx -> string

val pg_cond : sdecl list -> gtab -> fn list -> sx -> string

val gop : aop -> string

val wide : sdecl list -> gtab -> fn list -> sx -> string

val ginit_struct :
  sdecl list -> gtab -> fn list -> int -> string -> sx list -> string * sx
  list

val ginit : sdecl list -> gtab -> fn list -> ety -> sx list -> string

val region_arr : string -> ety -> string

val gargs :
  sdecl list -> gtab -> fn list -> param list -> arg list -> string list

val pdecl : gtab -> string -> ety -> string -> string

val fail_branch : string -> string -> string

val maybe_fail : string -> string -> string

val local_text :
  sdecl list -> gtab -> fn list -> string -> string -> arg list -> string

val pi_goose :
  sdecl list -> gtab -> string -> string -> string list -> fn list -> ety
  list -> string -> string -> item -> string

val print_goose_block :
  sdecl list -> gtab -> string -> string -> string list -> fn list -> ety
  list -> string -> item list -> string

val gparam : sdecl list -> param -> string list

val gstruct : sdecl -> string

val recbufs_item : item -> string list list

val dedup_ks : string list list -> string list list

val genum : sdecl list -> string list -> string

val gret : fkind -> string

val gtail : fn -> string

val gtail_obj : sdecl list -> fn -> string

val plain_structs : sdecl list -> string list

val stop_goose : fkind -> string

val print_goose_fn_as :
  string -> file -> string option -> string -> fn -> string

val print_goose_obj : string -> file -> sdecl -> string

val print_goose_body : string -> file -> string

val print_goose_ck : string -> file -> string

val print_goose : file -> string

val sx_wrap : sx -> bool

val arg_wrap : arg -> bool

val item_wrap : item -> bool

val fn_wrap : fn -> bool

val uses_rec : file -> bool

val uses_wrap : file -> bool

type atom =
| AV of int
| AL of int
| AT of int
| AP of atom * atom
| ZP of bool * int * int * int * int option
| ZC of int * int * int * int option
| ZQ of int * int

val opt_eqb : int option -> int option -> bool

val opt_ltb : int option -> int option -> bool

val lex : (bool * bool) list -> bool

val atom_eqb : atom -> atom -> bool

val atag : atom -> int

val atom_ltb : atom -> atom -> bool

type terms = (atom * Zbig.t) list

type lexp = Zbig.t * terms

val addt : terms -> terms -> terms

val scalet : Zbig.t -> terms -> terms

val addl : lexp -> lexp -> lexp

val scalel : Zbig.t -> lexp -> lexp

val subl : lexp -> lexp -> lexp

val constl : Zbig.t -> lexp

val atl : atom -> lexp

type con = bool * lexp

type facts = con list

val ge : lexp -> lexp -> con

val lt : lexp -> lexp -> con

val eqc : lexp -> lexp -> con

val gcdz : int -> Zbig.t -> Zbig.t -> Zbig.t

val gcdt : terms -> Zbig.t

val fdiv : Zbig.t -> Zbig.t -> Zbig.t

val sgn : Zbig.t -> Zbig.t

val divt : Zbig.t -> terms -> terms

val tighten : con -> con

val terms_eqb : terms -> terms -> bool

val trivial_con : con -> bool

val ins : con -> facts -> facts

val opp_terms : terms -> terms -> bool

val opp0 : con -> con -> bool

val orient : lexp -> con

val add0 : con -> facts -> facts

val coef : atom -> terms -> Zbig.t

val cc : atom -> con -> Zbig.t

val by_eq : atom -> con -> con -> con

val by_pair : atom -> con -> con -> con

val cap : int

val pick_eq : atom -> facts -> con option

val elim : atom -> facts -> facts

val elimk : atom -> facts -> facts

val false_con : con -> bool

val mentions0 : atom -> con -> bool

val cost : atom -> facts -> Zbig.t

val choose : facts -> atom option

val refute : int -> facts -> bool

val relevant : int -> atom list -> facts -> facts -> facts

val rounds : int

val ent1 : facts -> lexp -> bool

val ent : facts -> con -> bool

val mkp : atom -> atom -> atom

val pmul : lexp -> lexp -> lexp

val is_p : atom -> bool

val flat : lexp -> bool

val occurs : atom -> atom -> bool

val psub1 : atom -> lexp -> con -> con

val pick_def : atom -> facts -> con option

val psub : atom -> facts -> facts

val touches : atom -> con -> bool

val touching : atom -> facts -> atom list

val elimx : atom -> facts -> facts

val drops : atom list -> facts -> facts

val temp_in : atom -> bool

val has_temp : con -> bool

val clean : int -> facts -> facts

val rena : atom -> atom -> atom -> atom

val rent : atom -> atom -> terms -> terms

val renl : atom -> atom -> lexp -> lexp

val assign : atom -> facts -> int -> lexp -> facts

val is_c : atom -> bool

val c_own0 : atom -> int

val c_dep : int -> atom -> bool

val hasp : (atom -> bool) -> atom -> bool

val dropc : (atom -> bool) -> facts -> facts

type how =
| Hkeep
| Hany
| Heq of lexp
| Habs of bool * bool * bool * lexp
| Hcut of bool
| Hadd of Zbig.t

val sg : bool -> Zbig.t

val kof : atom -> terms -> Zbig.t

val alone : atom -> con -> bool

val put_for : atom -> lexp -> con -> lexp

val halves : con -> con list

val looser : con -> con

val cands : atom -> lexp -> facts -> con list

val free_of : atom list -> lexp -> bool

val step : atom list -> atom -> how -> facts -> facts

val mema : atom -> atom list -> bool

val sane : atom list -> how -> how

val distinct : atom list -> atom list

val change : atom list -> (atom -> bool) -> (atom -> how) -> facts -> facts

val big : Zbig.t

val none_of : bool -> Zbig.t

type place =
| At of lexp
| Off
| Unk

val where_ : int -> int -> lexp -> place

val geq : facts -> lexp -> lexp -> bool

val put_how : bool -> facts -> lexp -> (int -> int -> place) -> atom -> how

val memn : int -> int list -> bool

val is0 : lexp -> bool

val write_how : facts -> lexp option -> lexp -> atom -> how

val over : facts -> oname -> int -> int option

val push_at : facts -> oname -> int -> int -> place

val push_how : facts -> oname -> lexp -> atom -> how

val cut_how : facts -> lexp -> atom -> how

val open_how : atom -> how

val var_how : facts -> lexp -> lexp -> atom -> how

val elt_how : lexp -> atom -> how

val is_zp : atom -> bool

val pure : lexp -> bool

val moved : atom list -> oname list -> var -> lexp -> lexp -> facts -> facts

val setx :
  atom list -> oname list -> var -> lexp -> lexp -> int -> facts -> facts

val cutx : atom list -> oname -> lexp -> int -> facts -> facts

val closed : atom list -> oname list -> facts -> facts

val read_at : atom list -> oname -> lexp -> lexp -> facts

type r3 = (lexp * facts) * int

val fresh : facts -> int -> (lexp -> facts) -> r3

val within : Zbig.t -> Zbig.t -> lexp -> facts

val cval0 : facts -> atom -> Zbig.t option

val asc : facts -> lexp -> Zbig.t option

val known : facts -> lexp -> lexp

val nonneg : facts -> lexp -> bool

val uniq : atom list -> atom list

val timesc : con -> atom -> con

val about : atom -> bool -> facts -> facts

val scaled : facts -> atom -> atom -> facts

val renamed : facts -> facts

val enrich : facts -> lexp -> lexp -> facts

val canon : facts -> lexp -> lexp

val small : lexp -> bool

val mulop : facts -> int -> lexp -> lexp -> r3

val arop : aop -> facts -> int -> lexp -> lexp -> r3

val wrapop : Zbig.t -> Zbig.t -> r3 -> r3

val quotop : bool -> facts -> int -> lexp -> lexp -> r3

val shiftop : bool -> facts -> int -> lexp -> lexp -> r3

val bitsop : bop -> facts -> int -> lexp -> lexp -> r3

type fail = { f_kind : int; f_own : int; f_line : Zbig.t }

type evr = { r_f : fail list; r_v : r3; r_c : (bool -> facts list) }

val topc : facts -> atom -> Zbig.t option

val squares : facts -> atom list

val roots : facts -> facts

val rooted : facts -> facts

val prune : facts list -> facts list

val num : fail list -> r3 -> evr

val boo : fail list -> facts -> int -> (bool -> facts list) -> evr

val own_ok : Zbig.t -> oname list -> oname -> fail list

val idx_ok : Zbig.t -> oname list -> oname -> r3 -> fail list

val past : fail list -> oname -> lexp -> facts -> facts

val div_ok : Zbig.t -> facts -> lexp -> lexp -> fail list

val fits_f : lexp -> facts -> facts

val ev :
  atom list -> bool -> Zbig.t -> oname list -> facts -> int -> expr -> evr

val keepc : facts -> con -> con list

val splitc : con -> con list

val atoms_of : facts -> atom list

val others : atom -> atom list -> atom list

val views : facts -> atom list -> facts

val join : facts -> facts -> facts

val slim_go : facts -> facts -> facts

val slim : facts -> facts

val sig0 : int list -> facts -> (atom * Zbig.t) list

val ins_g : int list -> facts -> facts list -> facts list

val few : int

val max_states : int

val ins_s : facts -> facts list -> facts list

val norm : int list -> facts list -> facts list

val covers : facts list -> facts list -> bool

val mods : stmt -> var list

val opens : stmt -> oname list

val quiet0 : oname list -> stmt -> bool

val only : oname list -> oname list -> stmt -> bool

val lost : oname list -> stmt -> oname list

val wonly : oname list -> oname list -> stmt -> bool

val wrote : oname list -> stmt -> oname list

val eatoms : expr -> atom list

val batoms : stmt -> atom list

val omods : stmt -> oname list

val solve : facts -> atom list -> atom -> (atom * lexp) option

val solves : facts -> atom list -> atom list -> (atom * lexp) list

val pairs : 'a1 list -> ('a1 * 'a1) list

val step_of : (atom * lexp) list -> (atom * lexp) -> Zbig.t option

val seeds : facts -> facts list -> atom list -> atom list -> facts

val weaken : facts -> facts -> facts

val meet : int list -> facts -> facts -> facts list -> facts list

val tidy : facts -> facts

type anr = { a_fs : fail list; a_outs : facts list; a_recs : facts list;
             a_ln : Zbig.t }

val lp :
  int list -> (facts list -> facts list * anr) -> (facts list -> facts ->
  facts) -> facts list -> int -> facts list -> anr

val invariant :
  int list -> facts list option -> (facts list -> facts list * anr) -> (facts
  list -> facts -> facts) -> facts list -> anr

type hint =
| HN
| HS of atom list * hint * hint
| HL of facts list option * facts * atom list * hint * hint

val h1 : hint -> hint

val h2 : hint -> hint

val hd0 : hint -> atom list

val hinv : hint -> facts list option

val con_eqb : con -> con -> bool

val slimh : hint -> facts -> facts

val mark : Zbig.t

type ctx = ((var list * var) * stmt) * (oname list * facts)

val post_on : oname list -> var -> con -> bool

val post_as : var -> var -> con -> con

val post_in : oname list -> var -> facts list option -> facts

val post_all : facts -> facts list -> bool

val returned : var -> var -> facts -> facts -> facts

val call_drop : oname list -> var list -> var list -> var -> stmt -> atom list

val call_gone :
  oname list -> var list -> var list -> var -> stmt -> atom -> bool

val reopens : oname list -> stmt -> bool

val scoped : oname list -> atom -> bool

val frame : oname list -> stmt -> facts -> facts

val framed :
  ctx option -> oname list -> hint -> stmt -> facts list -> facts list ->
  facts list

val later : ctx option -> hint -> hint

val evs :
  atom list -> bool -> Zbig.t -> oname list -> facts -> int -> expr list ->
  ((fail list * lexp list) * facts) * int

val binds : facts -> int -> var list -> lexp list -> facts

val enter :
  atom list -> bool -> Zbig.t -> oname list -> (var * expr) list -> facts ->
  fail list * facts

val lens : atom list -> atom list

val cls2 : aop -> Zbig.t -> Zbig.t option -> Zbig.t option -> Zbig.t option

val ecls : var -> Zbig.t -> Zbig.t -> expr -> Zbig.t option

val keeps_cls : var -> Zbig.t -> Zbig.t -> stmt -> bool

val consts : expr -> Zbig.t list

val moves : var -> stmt -> Zbig.t list

val strides : var -> stmt -> Zbig.t list

type walk = (var * Zbig.t) * Zbig.t

val walks : facts list -> stmt -> walk list

val rest : var -> lexp -> lexp

val moved_to : facts -> walk -> con -> facts

val stepped : walk list -> facts -> facts

val notflag : int list -> atom -> bool

val an :
  int list -> atom list -> bool -> ctx option -> oname list -> Zbig.t ->
  facts list -> hint -> stmt -> anr

val store_ok0 : __

type opts = int list * atom list

val bounds_run : bool -> opts -> hint -> stmt -> fail list

val bounds_check : bool -> opts -> hint -> stmt -> bool

type vset = int list

val vunion : vset -> vset -> vset

val vdiff : vset -> vset -> vset

val evars : expr -> vset

val vall : vset list -> vset

val dead : vset -> vset -> atom list

val hgen : vset -> vset -> stmt -> (vset * vset) * hint

val hints : stmt -> hint

val flagvars : stmt -> vset * vset

val flags_of : stmt -> opts

val bounds_fails : stmt -> fail list

val bounds_ok : stmt -> bool

val bounds_fails_pt : stmt -> fail list

val bounds_ok_pt : stmt -> bool

type hints0 = { ks : (int -> int option list);
                tp : (pvar -> (int * int) option); tv : (var -> int option);
                ot : (oname -> int option); rg : (int -> oname option);
                cap0 : int }

type atm =
| AP0 of pvar
| AX of var

val atm_eqb : atm -> atm -> bool

type know = { lb : (atm * int) list; cs : (var * Zbig.t) list;
              pv : (var * int) list }

val top : know

val getl : know -> atm -> int option

val fresh0 : know -> int

val dropa : atm -> know -> know

val putl : atm -> int -> know -> know

val ensure : atm -> know -> int * know

val relabel : int -> int -> know -> know

val learn : atm -> bool -> know -> know list

val nn : know -> pvar -> bool

val getc : know -> var -> Zbig.t option

val getv : know -> var -> int option

val putls : pvar list -> int -> know -> know

val memo : oname list -> oname -> bool

val sz : hints0 -> int -> int

val kind_at : hints0 -> int -> int -> int option

val lit_ok0 : expr -> bool

val cev : know -> expr -> Zbig.t option

val asm : know -> expr -> bool -> know list

val safe : hints0 -> oname list -> know -> expr -> bool

val leaf_ix : hints0 -> int -> expr -> int option

val ptyp : hints0 -> know -> expr -> int option

val isptr : hints0 -> oname list -> know -> int -> expr -> bool

val fits_kind : hints0 -> oname list -> know -> int option -> expr -> bool

val setlab : atm -> atm option -> know -> know

val assign0 : hints0 -> var -> expr -> know -> know

val group :
  hints0 -> oname list -> know -> oname -> int -> bool -> int option list ->
  int -> stmt -> (pvar list * stmt) option

val op2_eqb : aop -> aop -> bool

val ieq : expr -> expr -> bool

val loads : hints0 -> expr -> int -> stmt -> pvar list option

val nulls : stmt -> pvar list option

val mems : pvar list -> pvar -> bool

val same_set : pvar list -> pvar list -> bool

val after_load : pvar list -> expr -> know -> know

val ncode : (int * int) list -> (int * int) -> int

val join0 : know -> know -> know

val covered : know -> know -> bool

val covers0 : know list -> know list -> bool

val same_cs : know -> know -> bool

val ins0 : know -> know list -> know list

val norm0 : int -> know list -> know list

val pmods : stmt -> pvar list

val vmods : stmt -> var list

type ctx0 = ((var list * var) * stmt) * oname list

val is_skip : stmt -> bool

val typed_ok : hints0 -> know -> var -> expr -> oname list -> bool

val args_ok0 : hints0 -> oname list -> (var * expr) list -> know -> bool

val after_call : var list -> (var * expr) list -> var -> stmt -> know -> know

val res_typed : hints0 -> var -> var -> bool

val each : know list -> (know -> know list option) -> know list option

val chk1 : bool -> know list -> know list option

val loop :
  hints0 -> int -> (know list -> know list option) -> know list -> know list
  option

val an0 :
  hints0 -> int -> ctx0 option -> bool -> oname list -> know list -> stmt ->
  know list option

val size0 : stmt -> int

val arena_check : hints0 -> stmt -> bool

val frame0 : __

val sets : stmt -> (var * expr) list

val rec_dsts : var -> stmt -> (var * expr) list

val etyp : hints0 -> expr -> int option

val grow_tv :
  hints0 -> (var * expr) list -> (var * int) list -> (var * int) list

val with_tv : hints0 -> (var * int) list -> hints0

val trim_tv :
  hints0 -> (var * expr) list -> (var * int) list -> (var * int) list

val infer_tv : hints0 -> stmt -> hints0

val node_owners : hints0 -> stmt -> oname list

val has_link : stmt -> bool

val made_in : hints0 -> stmt -> (int * oname) list

val infer_ot : hints0 -> stmt -> hints0

val with_cap : int -> hints0 -> hints0

val arena_ok : hints0 -> stmt -> bool

val active : oname option -> int -> bool

val guard_view : expr -> (oname * var) option

val condition_index_guard : expr -> (oname * var) option

val guarded : int option -> int -> bool

val total_expr : oname option -> int option -> expr -> bool

val forget_index : int option -> int -> int option

val merge_index : int option -> int option -> int option

val learn_index : oname option -> var option -> expr -> var option

val learn_after_false : oname option -> var option -> expr -> var option

val stops : stmt -> bool

val branch_index : stmt -> stmt -> int option -> int option -> int option

val flow_check : oname option -> var option -> stmt -> var option option

val direct_check : oname option -> stmt -> bool

val ty_code0 : sdecl list -> ety -> int

val ty_leaves : sdecl list -> int -> int option list

val arena_hints : file -> fn -> hints0

val arena_root : file -> fn -> bool

val direct_root_check : file -> fn -> bool

val direct_root_given : bool -> opts -> hint -> file -> fn -> bool

val idx_mirror : file -> string

val split_root_given : opts -> hint -> file -> fn -> bool

val split_file : file -> file option
