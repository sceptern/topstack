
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

val nth_error : 'a1 list -> int -> 'a1 option

val rev : 'a1 list -> 'a1 list

val concat : 'a1 list list -> 'a1 list

val map : ('a1 -> 'a2) -> 'a1 list -> 'a2 list

val flat_map : ('a1 -> 'a2 list) -> 'a1 list -> 'a2 list

val fold_left : ('a1 -> 'a2 -> 'a1) -> 'a2 list -> 'a1 -> 'a1

val fold_right : ('a2 -> 'a1 -> 'a1) -> 'a1 -> 'a2 list -> 'a1

val existsb : ('a1 -> bool) -> 'a1 list -> bool

val forallb : ('a1 -> bool) -> 'a1 list -> bool

val filter : ('a1 -> bool) -> 'a1 list -> 'a1 list

val find : ('a1 -> bool) -> 'a1 list -> 'a1 option

val combine : 'a1 list -> 'a2 list -> ('a1 * 'a2) list

val firstn : int -> 'a1 list -> 'a1 list

val skipn : int -> 'a1 list -> 'a1 list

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

  val abs : Zbig.t -> Zbig.t

  val to_nat : Zbig.t -> int

  val to_N : Zbig.t -> Zbig.t

  val of_nat : int -> Zbig.t

  val of_N : Zbig.t -> Zbig.t

  val pos_div_eucl : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t

  val div_eucl : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t

  val modulo : Zbig.t -> Zbig.t -> Zbig.t

  val quotrem : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t

  val quot : Zbig.t -> Zbig.t -> Zbig.t

  val rem : Zbig.t -> Zbig.t -> Zbig.t

  val div2 : Zbig.t -> Zbig.t

  val log2 : Zbig.t -> Zbig.t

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

type fpinit =
| FPName of string
| FPCond of sx * string * string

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

val ptr_tag : env -> string -> ((bool * bool) * ety) option

val is_lit : env -> string -> bool

val slots_ty : env -> string -> ety option

val ptrf_ok : sdecl list -> env -> ety -> string -> string -> bool

val char_ok : Zbig.t -> bool

val str_ok : string -> bool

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

val desugar_file : file -> file option

val nodup_nat : int list -> bool

val call_sites : item -> int list

val fe_sites : item -> int list

val fn_sites_ok : fn -> bool

val sites_ok : file -> bool

val names_closed : file -> fn -> bool

val check_file : file -> bool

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
  sdecl list -> string -> env -> string list -> item -> (env -> string list
  -> string) -> string

val print_cpp_block :
  sdecl list -> string -> env -> string list -> item list -> string

val fn_tail : fn -> string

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
  sdecl list -> gtab -> string -> string list -> fn list -> ety list ->
  string -> string -> item -> string

val print_goose_block :
  sdecl list -> gtab -> string -> string list -> fn list -> ety list ->
  string -> item list -> string

val gparam : sdecl list -> param -> string list

val gstruct : sdecl -> string

val recbufs_item : item -> string list list

val dedup_ks : string list list -> string list list

val genum : sdecl list -> string list -> string

val gret : fkind -> string

val gtail : fn -> string

val gtail_obj : sdecl list -> fn -> string

val plain_structs : sdecl list -> string list

val print_goose_fn_as : file -> string option -> string -> fn -> string

val print_goose_obj : file -> sdecl -> string

val print_goose_body : file -> string

val print_goose : file -> string

val sx_wrap : sx -> bool

val arg_wrap : arg -> bool

val item_wrap : item -> bool

val fn_wrap : fn -> bool

val uses_rec : file -> bool

val uses_wrap : file -> bool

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

val direct_root_check : file -> fn -> bool
