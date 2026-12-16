
(** val negb : bool -> bool **)

let negb = function
| true -> false
| false -> true

(** val option_map : ('a1 -> 'a2) -> 'a1 option -> 'a2 option **)

let option_map f = function
| Some a -> Some (f a)
| None -> None

(** val fst : ('a1 * 'a2) -> 'a1 **)

let fst = function
| (x, _) -> x

(** val snd : ('a1 * 'a2) -> 'a2 **)

let snd = function
| (_, y) -> y

(** val length : 'a1 list -> int **)

let rec length = function
| [] -> 0
| _ :: l' -> Stdlib.Int.succ (length l')

(** val app : 'a1 list -> 'a1 list -> 'a1 list **)

let rec app l m =
  match l with
  | [] -> m
  | a :: l1 -> a :: (app l1 m)

type comparison =
| Eq
| Lt
| Gt

module Coq__1 = struct
 (** val add : int -> int -> int **)

 let rec add = (+)
end
include Coq__1

(** val mul : int -> int -> int **)

let rec mul = ( * )

(** val sub : int -> int -> int **)

let rec sub = fun n m -> Stdlib.max 0 (n-m)

(** val eqb : bool -> bool -> bool **)

let eqb b1 b2 =
  if b1 then b2 else if b2 then false else true

module Nat =
 struct
  (** val sub : int -> int -> int **)

  let rec sub n0 m =
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ -> n0)
      (fun k ->
      (fun fO fS n -> if n=0 then fO () else fS (n-1))
        (fun _ -> n0)
        (fun l -> sub k l)
        m)
      n0

  (** val ltb : int -> int -> bool **)

  let ltb n0 m =
    (<=) (Stdlib.Int.succ n0) m

  (** val max : int -> int -> int **)

  let rec max n0 m =
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ -> m)
      (fun n' ->
      (fun fO fS n -> if n=0 then fO () else fS (n-1))
        (fun _ -> n0)
        (fun m' -> Stdlib.Int.succ (max n' m'))
        m)
      n0

  (** val even : int -> bool **)

  let rec even n0 =
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ -> true)
      (fun n1 ->
      (fun fO fS n -> if n=0 then fO () else fS (n-1))
        (fun _ -> false)
        (fun n' -> even n')
        n1)
      n0

  (** val odd : int -> bool **)

  let odd n0 =
    negb (even n0)

  (** val divmod : int -> int -> int -> int -> int * int **)

  let rec divmod x y q u =
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ -> (q, u))
      (fun x' ->
      (fun fO fS n -> if n=0 then fO () else fS (n-1))
        (fun _ -> divmod x' y (Stdlib.Int.succ q) y)
        (fun u' -> divmod x' y q u')
        u)
      x

  (** val div : int -> int -> int **)

  let div x y =
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ -> y)
      (fun y' -> fst (divmod x y' 0 y'))
      y

  (** val modulo : int -> int -> int **)

  let modulo x y =
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ -> x)
      (fun y' -> sub y' (snd (divmod x y' 0 y')))
      y
 end

module Pos =
 struct
  type mask =
  | IsNul
  | IsPos of Zbig.t
  | IsNeg
 end

module Coq_Pos =
 struct
  (** val succ : Zbig.t -> Zbig.t **)

  let rec succ = Zbig.succ

  (** val add : Zbig.t -> Zbig.t -> Zbig.t **)

  let rec add = Zbig.add

  (** val add_carry : Zbig.t -> Zbig.t -> Zbig.t **)

  and add_carry x y =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> (fun p -> Zbig.succ (Zbig.shift_left p 1))
        (add_carry p q))
        (fun q -> (fun p -> Zbig.shift_left p 1) (add_carry p q))
        (fun _ -> (fun p -> Zbig.succ (Zbig.shift_left p 1)) (succ p))
        y)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> (fun p -> Zbig.shift_left p 1) (add_carry p q))
        (fun q -> (fun p -> Zbig.succ (Zbig.shift_left p 1))
        (add p q))
        (fun _ -> (fun p -> Zbig.shift_left p 1) (succ p))
        y)
      (fun _ ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> (fun p -> Zbig.succ (Zbig.shift_left p 1))
        (succ q))
        (fun q -> (fun p -> Zbig.shift_left p 1) (succ q))
        (fun _ -> (fun p -> Zbig.succ (Zbig.shift_left p 1)) Zbig.one)
        y)
      x

  (** val pred_double : Zbig.t -> Zbig.t **)

  let rec pred_double x =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p -> (fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.shift_left p 1) p))
      (fun p -> (fun p -> Zbig.succ (Zbig.shift_left p 1))
      (pred_double p))
      (fun _ -> Zbig.one)
      x

  (** val pred_N : Zbig.t -> Zbig.t **)

  let pred_N x =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p -> ((fun p -> Zbig.shift_left p 1) p))
      (fun p -> (pred_double p))
      (fun _ -> Zbig.zero)
      x

  type mask = Pos.mask =
  | IsNul
  | IsPos of Zbig.t
  | IsNeg

  (** val succ_double_mask : mask -> mask **)

  let succ_double_mask = function
  | IsNul -> IsPos Zbig.one
  | IsPos p -> IsPos ((fun p -> Zbig.succ (Zbig.shift_left p 1)) p)
  | IsNeg -> IsNeg

  (** val double_mask : mask -> mask **)

  let double_mask = function
  | IsPos p -> IsPos ((fun p -> Zbig.shift_left p 1) p)
  | x0 -> x0

  (** val double_pred_mask : Zbig.t -> mask **)

  let double_pred_mask x =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p -> IsPos ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) p)))
      (fun p -> IsPos ((fun p -> Zbig.shift_left p 1)
      (pred_double p)))
      (fun _ -> IsNul)
      x

  (** val sub_mask : Zbig.t -> Zbig.t -> mask **)

  let rec sub_mask x y =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> double_mask (sub_mask p q))
        (fun q -> succ_double_mask (sub_mask p q))
        (fun _ -> IsPos ((fun p -> Zbig.shift_left p 1) p))
        y)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> succ_double_mask (sub_mask_carry p q))
        (fun q -> double_mask (sub_mask p q))
        (fun _ -> IsPos (pred_double p))
        y)
      (fun _ ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun _ -> IsNeg)
        (fun _ -> IsNeg)
        (fun _ -> IsNul)
        y)
      x

  (** val sub_mask_carry : Zbig.t -> Zbig.t -> mask **)

  and sub_mask_carry x y =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> succ_double_mask (sub_mask_carry p q))
        (fun q -> double_mask (sub_mask p q))
        (fun _ -> IsPos (pred_double p))
        y)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> double_mask (sub_mask_carry p q))
        (fun q -> succ_double_mask (sub_mask_carry p q))
        (fun _ -> double_pred_mask p)
        y)
      (fun _ -> IsNeg)
      x

  (** val mul : Zbig.t -> Zbig.t -> Zbig.t **)

  let rec mul = Zbig.mul

  (** val iter : ('a1 -> 'a1) -> 'a1 -> Zbig.t -> 'a1 **)

  let rec iter f x n0 =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun n' -> f (iter f (iter f x n') n'))
      (fun n' -> iter f (iter f x n') n')
      (fun _ -> f x)
      n0

  (** val div2 : Zbig.t -> Zbig.t **)

  let div2 p =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p0 -> p0)
      (fun p0 -> p0)
      (fun _ -> Zbig.one)
      p

  (** val div2_up : Zbig.t -> Zbig.t **)

  let div2_up p =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p0 -> succ p0)
      (fun p0 -> p0)
      (fun _ -> Zbig.one)
      p

  (** val size : Zbig.t -> Zbig.t **)

  let rec size p =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p0 -> succ (size p0))
      (fun p0 -> succ (size p0))
      (fun _ -> Zbig.one)
      p

  (** val compare_cont : comparison -> Zbig.t -> Zbig.t -> comparison **)

  let rec compare_cont r x y =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> compare_cont r p q)
        (fun q -> compare_cont Gt p q)
        (fun _ -> Gt)
        y)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> compare_cont Lt p q)
        (fun q -> compare_cont r p q)
        (fun _ -> Gt)
        y)
      (fun _ ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun _ -> Lt)
        (fun _ -> Lt)
        (fun _ -> r)
        y)
      x

  (** val compare : Zbig.t -> Zbig.t -> comparison **)

  let compare = (fun x y -> let c = Zbig.compare x y in if c = 0 then Eq else if c < 0 then Lt else Gt)

  (** val eqb : Zbig.t -> Zbig.t -> bool **)

  let rec eqb = Zbig.equal

  (** val coq_Nsucc_double : Zbig.t -> Zbig.t **)

  let coq_Nsucc_double x =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> Zbig.one)
      (fun p -> ((fun p -> Zbig.succ (Zbig.shift_left p 1)) p))
      x

  (** val coq_Ndouble : Zbig.t -> Zbig.t **)

  let coq_Ndouble n0 =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> Zbig.zero)
      (fun p -> ((fun p -> Zbig.shift_left p 1) p))
      n0

  (** val coq_lor : Zbig.t -> Zbig.t -> Zbig.t **)

  let rec coq_lor p q =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p0 ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q0 -> (fun p -> Zbig.succ (Zbig.shift_left p 1))
        (coq_lor p0 q0))
        (fun q0 -> (fun p -> Zbig.succ (Zbig.shift_left p 1))
        (coq_lor p0 q0))
        (fun _ -> p)
        q)
      (fun p0 ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q0 -> (fun p -> Zbig.succ (Zbig.shift_left p 1))
        (coq_lor p0 q0))
        (fun q0 -> (fun p -> Zbig.shift_left p 1) (coq_lor p0 q0))
        (fun _ -> (fun p -> Zbig.succ (Zbig.shift_left p 1)) p0)
        q)
      (fun _ ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun _ -> q)
        (fun q0 -> (fun p -> Zbig.succ (Zbig.shift_left p 1)) q0)
        (fun _ -> q)
        q)
      p

  (** val coq_land : Zbig.t -> Zbig.t -> Zbig.t **)

  let rec coq_land p q =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p0 ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q0 -> coq_Nsucc_double (coq_land p0 q0))
        (fun q0 -> coq_Ndouble (coq_land p0 q0))
        (fun _ -> Zbig.one)
        q)
      (fun p0 ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q0 -> coq_Ndouble (coq_land p0 q0))
        (fun q0 -> coq_Ndouble (coq_land p0 q0))
        (fun _ -> Zbig.zero)
        q)
      (fun _ ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun _ -> Zbig.one)
        (fun _ -> Zbig.zero)
        (fun _ -> Zbig.one)
        q)
      p

  (** val ldiff : Zbig.t -> Zbig.t -> Zbig.t **)

  let rec ldiff p q =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p0 ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q0 -> coq_Ndouble (ldiff p0 q0))
        (fun q0 -> coq_Nsucc_double (ldiff p0 q0))
        (fun _ -> ((fun p -> Zbig.shift_left p 1) p0))
        q)
      (fun p0 ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q0 -> coq_Ndouble (ldiff p0 q0))
        (fun q0 -> coq_Ndouble (ldiff p0 q0))
        (fun _ -> p)
        q)
      (fun _ ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun _ -> Zbig.zero)
        (fun _ -> Zbig.one)
        (fun _ -> Zbig.zero)
        q)
      p

  (** val coq_lxor : Zbig.t -> Zbig.t -> Zbig.t **)

  let rec coq_lxor p q =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p0 ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q0 -> coq_Ndouble (coq_lxor p0 q0))
        (fun q0 -> coq_Nsucc_double (coq_lxor p0 q0))
        (fun _ -> ((fun p -> Zbig.shift_left p 1) p0))
        q)
      (fun p0 ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q0 -> coq_Nsucc_double (coq_lxor p0 q0))
        (fun q0 -> coq_Ndouble (coq_lxor p0 q0))
        (fun _ -> ((fun p -> Zbig.succ (Zbig.shift_left p 1)) p0))
        q)
      (fun _ ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q0 -> ((fun p -> Zbig.shift_left p 1) q0))
        (fun q0 -> ((fun p -> Zbig.succ (Zbig.shift_left p 1)) q0))
        (fun _ -> Zbig.zero)
        q)
      p

  (** val iter_op : ('a1 -> 'a1 -> 'a1) -> Zbig.t -> 'a1 -> 'a1 **)

  let rec iter_op op p a =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p0 -> op a (iter_op op p0 (op a a)))
      (fun p0 -> iter_op op p0 (op a a))
      (fun _ -> a)
      p

  (** val to_nat : Zbig.t -> int **)

  let to_nat x =
    iter_op Coq__1.add x (Stdlib.Int.succ 0)

  (** val of_succ_nat : int -> Zbig.t **)

  let rec of_succ_nat n0 =
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ -> Zbig.one)
      (fun x -> succ (of_succ_nat x))
      n0
 end

module N =
 struct
  (** val succ_double : Zbig.t -> Zbig.t **)

  let succ_double x =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> Zbig.one)
      (fun p -> ((fun p -> Zbig.succ (Zbig.shift_left p 1)) p))
      x

  (** val double : Zbig.t -> Zbig.t **)

  let double n0 =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> Zbig.zero)
      (fun p -> ((fun p -> Zbig.shift_left p 1) p))
      n0

  (** val succ_pos : Zbig.t -> Zbig.t **)

  let succ_pos n0 =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> Zbig.one)
      (fun p -> Coq_Pos.succ p)
      n0

  (** val add : Zbig.t -> Zbig.t -> Zbig.t **)

  let add n0 m =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> m)
      (fun p ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> n0)
        (fun q -> (Coq_Pos.add p q))
        m)
      n0

  (** val sub : Zbig.t -> Zbig.t -> Zbig.t **)

  let sub n0 m =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> Zbig.zero)
      (fun n' ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> n0)
        (fun m' ->
        match Coq_Pos.sub_mask n' m' with
        | Coq_Pos.IsPos p -> p
        | _ -> Zbig.zero)
        m)
      n0

  (** val mul : Zbig.t -> Zbig.t -> Zbig.t **)

  let mul n0 m =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> Zbig.zero)
      (fun p ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> Zbig.zero)
        (fun q -> (Coq_Pos.mul p q))
        m)
      n0

  (** val compare : Zbig.t -> Zbig.t -> comparison **)

  let compare n0 m =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> Eq)
        (fun _ -> Lt)
        m)
      (fun n' ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> Gt)
        (fun m' -> Coq_Pos.compare n' m')
        m)
      n0

  (** val leb : Zbig.t -> Zbig.t -> bool **)

  let leb = Zbig.leq

  (** val ltb : Zbig.t -> Zbig.t -> bool **)

  let ltb = Zbig.lt

  (** val pos_div_eucl : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t **)

  let rec pos_div_eucl a b =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun a' ->
      let (q, r) = pos_div_eucl a' b in
      let r' = succ_double r in
      if leb b r' then ((succ_double q), (sub r' b)) else ((double q), r'))
      (fun a' ->
      let (q, r) = pos_div_eucl a' b in
      let r' = double r in
      if leb b r' then ((succ_double q), (sub r' b)) else ((double q), r'))
      (fun _ ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> (Zbig.zero, Zbig.one))
        (fun p ->
        (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
          (fun _ -> (Zbig.zero, Zbig.one))
          (fun _ -> (Zbig.zero, Zbig.one))
          (fun _ -> (Zbig.one, Zbig.zero))
          p)
        b)
      a

  (** val div_eucl : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t **)

  let div_eucl a b =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> (Zbig.zero, Zbig.zero))
      (fun na ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> (Zbig.zero, a))
        (fun _ -> pos_div_eucl na b)
        b)
      a

  (** val div : Zbig.t -> Zbig.t -> Zbig.t **)

  let div = (fun a b -> if Zbig.sign b = 0 then Zbig.zero else Zbig.fdiv a b)

  (** val modulo : Zbig.t -> Zbig.t -> Zbig.t **)

  let modulo = (fun a b -> if Zbig.sign b = 0 then a else Zbig.sub a (Zbig.mul b (Zbig.fdiv a b)))

  (** val coq_lor : Zbig.t -> Zbig.t -> Zbig.t **)

  let coq_lor n0 m =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> m)
      (fun p ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> n0)
        (fun q -> (Coq_Pos.coq_lor p q))
        m)
      n0

  (** val coq_land : Zbig.t -> Zbig.t -> Zbig.t **)

  let coq_land n0 m =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> Zbig.zero)
      (fun p ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> Zbig.zero)
        (fun q -> Coq_Pos.coq_land p q)
        m)
      n0

  (** val ldiff : Zbig.t -> Zbig.t -> Zbig.t **)

  let ldiff n0 m =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> Zbig.zero)
      (fun p ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> n0)
        (fun q -> Coq_Pos.ldiff p q)
        m)
      n0

  (** val coq_lxor : Zbig.t -> Zbig.t -> Zbig.t **)

  let coq_lxor n0 m =
    (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
      (fun _ -> m)
      (fun p ->
      (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
        (fun _ -> n0)
        (fun q -> Coq_Pos.coq_lxor p q)
        m)
      n0

  (** val to_nat : Zbig.t -> int **)

  let to_nat = (fun n -> if Zbig.fits_int n then Zbig.to_int n else max_int)

  (** val of_nat : int -> Zbig.t **)

  let of_nat = Zbig.of_int
 end

(** val zero : char **)

let zero = '\000'

(** val one : char **)

let one = '\001'

(** val shift : bool -> char -> char **)

let shift = fun b c -> Char.chr (((Char.code c) lsl 1) land 255 + if b then 1 else 0)

(** val ascii_of_pos : Zbig.t -> char **)

let ascii_of_pos =
  let rec loop n0 p =
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ -> zero)
      (fun n' ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun p' -> shift true (loop n' p'))
        (fun p' -> shift false (loop n' p'))
        (fun _ -> one)
        p)
      n0
  in loop (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       0))))))))

(** val ascii_of_N : Zbig.t -> char **)

let ascii_of_N n0 =
  (fun f0 fp n -> if Zbig.sign n = 0 then f0 () else fp n)
    (fun _ -> zero)
    (fun p -> ascii_of_pos p)
    n0

(** val ascii_of_nat : int -> char **)

let ascii_of_nat a =
  ascii_of_N (N.of_nat a)

(** val n_of_digits : bool list -> Zbig.t **)

let rec n_of_digits = function
| [] -> Zbig.zero
| b :: l' ->
  N.add (if b then Zbig.one else Zbig.zero)
    (N.mul ((fun p -> Zbig.shift_left p 1) Zbig.one) (n_of_digits l'))

(** val n_of_ascii : char -> Zbig.t **)

let n_of_ascii a =
  (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
    (fun a0 a1 a2 a3 a4 a5 a6 a7 ->
    n_of_digits
      (a0 :: (a1 :: (a2 :: (a3 :: (a4 :: (a5 :: (a6 :: (a7 :: [])))))))))
    a

(** val nat_of_ascii : char -> int **)

let nat_of_ascii a =
  N.to_nat (n_of_ascii a)

(** val hd : 'a1 -> 'a1 list -> 'a1 **)

let hd default = function
| [] -> default
| x :: _ -> x

(** val tl : 'a1 list -> 'a1 list **)

let tl = function
| [] -> []
| _ :: m -> m

(** val nth_error : 'a1 list -> int -> 'a1 option **)

let rec nth_error l n0 =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> match l with
              | [] -> None
              | x :: _ -> Some x)
    (fun n1 -> match l with
               | [] -> None
               | _ :: l0 -> nth_error l0 n1)
    n0

(** val rev : 'a1 list -> 'a1 list **)

let rec rev = function
| [] -> []
| x :: l' -> app (rev l') (x :: [])

(** val concat : 'a1 list list -> 'a1 list **)

let rec concat = function
| [] -> []
| x :: l0 -> app x (concat l0)

(** val map : ('a1 -> 'a2) -> 'a1 list -> 'a2 list **)

let rec map f = function
| [] -> []
| a :: t -> (f a) :: (map f t)

(** val flat_map : ('a1 -> 'a2 list) -> 'a1 list -> 'a2 list **)

let rec flat_map f = function
| [] -> []
| x :: t -> app (f x) (flat_map f t)

(** val fold_left : ('a1 -> 'a2 -> 'a1) -> 'a2 list -> 'a1 -> 'a1 **)

let rec fold_left f l a0 =
  match l with
  | [] -> a0
  | b :: t -> fold_left f t (f a0 b)

(** val fold_right : ('a2 -> 'a1 -> 'a1) -> 'a1 -> 'a2 list -> 'a1 **)

let rec fold_right f a0 = function
| [] -> a0
| b :: t -> f b (fold_right f a0 t)

(** val existsb : ('a1 -> bool) -> 'a1 list -> bool **)

let rec existsb f = function
| [] -> false
| a :: l0 -> (||) (f a) (existsb f l0)

(** val forallb : ('a1 -> bool) -> 'a1 list -> bool **)

let rec forallb f = function
| [] -> true
| a :: l0 -> (&&) (f a) (forallb f l0)

(** val filter : ('a1 -> bool) -> 'a1 list -> 'a1 list **)

let rec filter f = function
| [] -> []
| x :: l0 -> if f x then x :: (filter f l0) else filter f l0

(** val find : ('a1 -> bool) -> 'a1 list -> 'a1 option **)

let rec find f = function
| [] -> None
| x :: tl0 -> if f x then Some x else find f tl0

(** val combine : 'a1 list -> 'a2 list -> ('a1 * 'a2) list **)

let rec combine l l' =
  match l with
  | [] -> []
  | x :: tl0 ->
    (match l' with
     | [] -> []
     | y :: tl' -> (x, y) :: (combine tl0 tl'))

(** val firstn : int -> 'a1 list -> 'a1 list **)

let rec firstn n0 l =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> [])
    (fun n1 -> match l with
               | [] -> []
               | a :: l0 -> a :: (firstn n1 l0))
    n0

(** val skipn : int -> 'a1 list -> 'a1 list **)

let rec skipn n0 l =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> l)
    (fun n1 -> match l with
               | [] -> []
               | _ :: l0 -> skipn n1 l0)
    n0

(** val seq : int -> int -> int list **)

let rec seq start len =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> [])
    (fun len0 -> start :: (seq (Stdlib.Int.succ start) len0))
    len

(** val repeat : 'a1 -> int -> 'a1 list **)

let rec repeat x n0 =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> [])
    (fun k -> x :: (repeat x k))
    n0

module Z =
 struct
  (** val double : Zbig.t -> Zbig.t **)

  let double x =
    (fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
      (fun _ -> Zbig.zero)
      (fun p -> ((fun p -> Zbig.shift_left p 1) p))
      (fun p -> Zbig.neg ((fun p -> Zbig.shift_left p 1) p))
      x

  (** val succ_double : Zbig.t -> Zbig.t **)

  let succ_double x =
    (fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
      (fun _ -> Zbig.one)
      (fun p -> ((fun p -> Zbig.succ (Zbig.shift_left p 1)) p))
      (fun p -> Zbig.neg (Coq_Pos.pred_double p))
      x

  (** val pred_double : Zbig.t -> Zbig.t **)

  let pred_double x =
    (fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
      (fun _ -> Zbig.neg Zbig.one)
      (fun p -> (Coq_Pos.pred_double p))
      (fun p -> Zbig.neg ((fun p -> Zbig.succ (Zbig.shift_left p 1)) p))
      x

  (** val pos_sub : Zbig.t -> Zbig.t -> Zbig.t **)

  let rec pos_sub x y =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> double (pos_sub p q))
        (fun q -> succ_double (pos_sub p q))
        (fun _ -> ((fun p -> Zbig.shift_left p 1) p))
        y)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> pred_double (pos_sub p q))
        (fun q -> double (pos_sub p q))
        (fun _ -> (Coq_Pos.pred_double p))
        y)
      (fun _ ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun q -> Zbig.neg ((fun p -> Zbig.shift_left p 1) q))
        (fun q -> Zbig.neg (Coq_Pos.pred_double q))
        (fun _ -> Zbig.zero)
        y)
      x

  (** val add : Zbig.t -> Zbig.t -> Zbig.t **)

  let add = Zbig.add

  (** val opp : Zbig.t -> Zbig.t **)

  let opp = Zbig.neg

  (** val pred : Zbig.t -> Zbig.t **)

  let pred = Zbig.pred

  (** val sub : Zbig.t -> Zbig.t -> Zbig.t **)

  let sub = Zbig.sub

  (** val mul : Zbig.t -> Zbig.t -> Zbig.t **)

  let mul = Zbig.mul

  (** val pow_pos : Zbig.t -> Zbig.t -> Zbig.t **)

  let pow_pos z0 =
    Coq_Pos.iter (mul z0) Zbig.one

  (** val pow : Zbig.t -> Zbig.t -> Zbig.t **)

  let pow = (fun a n -> if Zbig.sign n < 0 then Zbig.zero else Zbig.pow a (Zbig.to_int n))

  (** val compare : Zbig.t -> Zbig.t -> comparison **)

  let compare = (fun x y -> let c = Zbig.compare x y in if c = 0 then Eq else if c < 0 then Lt else Gt)

  (** val leb : Zbig.t -> Zbig.t -> bool **)

  let leb = Zbig.leq

  (** val ltb : Zbig.t -> Zbig.t -> bool **)

  let ltb = Zbig.lt

  (** val eqb : Zbig.t -> Zbig.t -> bool **)

  let eqb = Zbig.equal

  (** val abs : Zbig.t -> Zbig.t **)

  let abs = Zbig.abs

  (** val to_nat : Zbig.t -> int **)

  let to_nat = (fun z -> if Zbig.sign z <= 0 then 0 else if Zbig.fits_int z then Zbig.to_int z else max_int)

  (** val to_N : Zbig.t -> Zbig.t **)

  let to_N = (fun z -> if Zbig.sign z < 0 then Zbig.zero else z)

  (** val of_nat : int -> Zbig.t **)

  let of_nat = Zbig.of_int

  (** val of_N : Zbig.t -> Zbig.t **)

  let of_N = (fun n -> n)

  (** val pos_div_eucl : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t **)

  let rec pos_div_eucl a b =
    (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
      (fun a' ->
      let (q, r) = pos_div_eucl a' b in
      let r' = add (mul ((fun p -> Zbig.shift_left p 1) Zbig.one) r) Zbig.one
      in
      if ltb r' b
      then ((mul ((fun p -> Zbig.shift_left p 1) Zbig.one) q), r')
      else ((add (mul ((fun p -> Zbig.shift_left p 1) Zbig.one) q) Zbig.one),
             (sub r' b)))
      (fun a' ->
      let (q, r) = pos_div_eucl a' b in
      let r' = mul ((fun p -> Zbig.shift_left p 1) Zbig.one) r in
      if ltb r' b
      then ((mul ((fun p -> Zbig.shift_left p 1) Zbig.one) q), r')
      else ((add (mul ((fun p -> Zbig.shift_left p 1) Zbig.one) q) Zbig.one),
             (sub r' b)))
      (fun _ ->
      if leb ((fun p -> Zbig.shift_left p 1) Zbig.one) b
      then (Zbig.zero, Zbig.one)
      else (Zbig.one, Zbig.zero))
      a

  (** val div_eucl : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t **)

  let div_eucl a b =
    (fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
      (fun _ -> (Zbig.zero, Zbig.zero))
      (fun a' ->
      (fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
        (fun _ -> (Zbig.zero, a))
        (fun _ -> pos_div_eucl a' b)
        (fun b' ->
        let (q, r) = pos_div_eucl a' b' in
        ((fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
           (fun _ -> ((opp q), Zbig.zero))
           (fun _ -> ((opp (add q Zbig.one)), (add b r)))
           (fun _ -> ((opp (add q Zbig.one)), (add b r)))
           r))
        b)
      (fun a' ->
      (fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
        (fun _ -> (Zbig.zero, a))
        (fun _ ->
        let (q, r) = pos_div_eucl a' b in
        ((fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
           (fun _ -> ((opp q), Zbig.zero))
           (fun _ -> ((opp (add q Zbig.one)), (sub b r)))
           (fun _ -> ((opp (add q Zbig.one)), (sub b r)))
           r))
        (fun b' -> let (q, r) = pos_div_eucl a' b' in (q, (opp r)))
        b)
      a

  (** val modulo : Zbig.t -> Zbig.t -> Zbig.t **)

  let modulo = (fun a b -> if Zbig.sign b = 0 then a else Zbig.sub a (Zbig.mul b (Zbig.fdiv a b)))

  (** val quotrem : Zbig.t -> Zbig.t -> Zbig.t * Zbig.t **)

  let quotrem a b =
    (fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
      (fun _ -> (Zbig.zero, Zbig.zero))
      (fun a0 ->
      (fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
        (fun _ -> (Zbig.zero, a))
        (fun b0 ->
        let (q, r) = N.pos_div_eucl a0 b0 in ((of_N q), (of_N r)))
        (fun b0 ->
        let (q, r) = N.pos_div_eucl a0 b0 in ((opp (of_N q)), (of_N r)))
        b)
      (fun a0 ->
      (fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
        (fun _ -> (Zbig.zero, a))
        (fun b0 ->
        let (q, r) = N.pos_div_eucl a0 b0 in ((opp (of_N q)), (opp (of_N r))))
        (fun b0 ->
        let (q, r) = N.pos_div_eucl a0 b0 in ((of_N q), (opp (of_N r))))
        b)
      a

  (** val quot : Zbig.t -> Zbig.t -> Zbig.t **)

  let quot = (fun a b -> if Zbig.sign b = 0 then Zbig.zero else Zbig.div a b)

  (** val rem : Zbig.t -> Zbig.t -> Zbig.t **)

  let rem = (fun a b -> if Zbig.sign b = 0 then a else Zbig.rem a b)

  (** val div2 : Zbig.t -> Zbig.t **)

  let div2 z0 =
    (fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
      (fun _ -> Zbig.zero)
      (fun p ->
      (fun f2p1 f2p f1 p -> if Zbig.equal p Zbig.one then f1 () else
      let q = Zbig.shift_right p 1 in if Zbig.is_even p then f2p q else f2p1 q)
        (fun _ -> (Coq_Pos.div2 p))
        (fun _ -> (Coq_Pos.div2 p))
        (fun _ -> Zbig.zero)
        p)
      (fun p -> Zbig.neg (Coq_Pos.div2_up p))
      z0

  (** val log2 : Zbig.t -> Zbig.t **)

  let log2 = (fun a -> if Zbig.sign a <= 0 then Zbig.zero else Zbig.of_int (Zbig.numbits a - 1))

  (** val shiftl : Zbig.t -> Zbig.t -> Zbig.t **)

  let shiftl = (fun a n -> if Zbig.sign n >= 0 then Zbig.shift_left a (Zbig.to_int n) else Zbig.shift_right a (Zbig.to_int (Zbig.neg n)))

  (** val shiftr : Zbig.t -> Zbig.t -> Zbig.t **)

  let shiftr = (fun a n -> if Zbig.sign n >= 0 then Zbig.shift_right a (Zbig.to_int n) else Zbig.shift_left a (Zbig.to_int (Zbig.neg n)))

  (** val coq_lor : Zbig.t -> Zbig.t -> Zbig.t **)

  let coq_lor = Zbig.logor

  (** val coq_land : Zbig.t -> Zbig.t -> Zbig.t **)

  let coq_land = Zbig.logand

  (** val coq_lxor : Zbig.t -> Zbig.t -> Zbig.t **)

  let coq_lxor = Zbig.logxor

  (** val lnot : Zbig.t -> Zbig.t **)

  let lnot = Zbig.lognot
 end

(** val length0 : string -> int **)

let rec length0 s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> 0)
    (fun _ s' -> Stdlib.Int.succ (length0 s'))
    s

(** val substring : int -> int -> string -> string **)

let rec substring n0 m s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ ->
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ -> "")
      (fun m' ->
      (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

        (fun _ -> s)
        (fun c s' ->
        (* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

        (c, (substring 0 m' s')))
        s)
      m)
    (fun n' ->
    (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

      (fun _ -> s)
      (fun _ s' -> substring n' m s')
      s)
    n0

(** val index : int -> string -> string -> int option **)

let rec index n0 s1 s2 =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ ->
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ ->
      (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

        (fun _ -> Some 0)
        (fun _ _ -> None)
        s1)
      (fun _ -> None)
      n0)
    (fun _ s2' ->
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ ->
      if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
           s1 s2
      then Some 0
      else (match index 0 s1 s2' with
            | Some n1 -> Some (Stdlib.Int.succ n1)
            | None -> None))
      (fun n' ->
      match index n' s1 s2' with
      | Some n1 -> Some (Stdlib.Int.succ n1)
      | None -> None)
      n0)
    s2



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

(** val int_min : Zbig.t **)

let int_min =
  Zbig.neg ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) Zbig.one)))))))))))))))))))))))))))))))

(** val int_max32 : Zbig.t **)

let int_max32 =
  ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    Zbig.one))))))))))))))))))))))))))))))

(** val arith : aop -> Zbig.t -> Zbig.t -> Zbig.t **)

let arith o x y =
  match o with
  | AAdd -> Z.add x y
  | ASub -> Z.sub x y
  | AMul -> Z.mul x y

(** val wrap32 : Zbig.t -> Zbig.t **)

let wrap32 z0 =
  Z.sub
    (Z.modulo
      (Z.add z0 ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        Zbig.one))))))))))))))))))))))))))))))))
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      Zbig.one)))))))))))))))))))))))))))))))))
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) Zbig.one)))))))))))))))))))))))))))))))

(** val wrapr : Zbig.t -> Zbig.t -> Zbig.t -> Zbig.t **)

let wrapr lo m z0 =
  Z.add lo (Z.modulo (Z.sub z0 lo) m)

type bop =
| BAnd
| BOr
| BXor
| BNot

(** val bits : bop -> Zbig.t -> Zbig.t -> Zbig.t **)

let bits o x y =
  match o with
  | BAnd -> Z.coq_land x y
  | BOr -> Z.coq_lor x y
  | BXor -> Z.coq_lxor x y
  | BNot -> Z.lnot x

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

(** val unroll : var list -> var -> stmt -> stmt -> stmt **)

let rec unroll fr res0 b0 s = match s with
| SSeq (a, b) -> SSeq ((unroll fr res0 b0 a), (unroll fr res0 b0 b))
| SIf (c, a, b) -> SIf (c, (unroll fr res0 b0 a), (unroll fr res0 b0 b))
| SWhile (c, b) -> SWhile (c, (unroll fr res0 b0 b))
| SOwner (o, k, ps, b) -> SOwner (o, k, ps, (unroll fr res0 b0 b))
| SInputOr (x, b) -> SInputOr (x, (unroll fr res0 b0 b))
| SRecur (args, dst) -> SCallF (fr, args, res0, dst, b0)
| _ -> s

type 'a res =
| Ok of 'a
| RFault
| RAbort

(** val rbind : 'a1 res -> ('a1 -> 'a2 res) -> 'a2 res **)

let rbind r f =
  match r with
  | Ok a -> f a
  | RFault -> RFault
  | RAbort -> RAbort

(** val shift0 : bool -> Zbig.t -> Zbig.t -> Zbig.t -> Zbig.t res **)

let shift0 left w x y =
  if (&&) (Z.leb Zbig.zero y) (Z.ltb y w)
  then Ok (if left then Z.shiftl x y else Z.shiftr x y)
  else RFault

(** val quot0 : bool -> Zbig.t -> Zbig.t -> Zbig.t res **)

let quot0 rem0 x y =
  if (||) (Z.eqb y Zbig.zero)
       ((&&) (Z.eqb x int_min) (Z.eqb y (Zbig.neg Zbig.one)))
  then RFault
  else Ok (if rem0 then Z.rem x y else Z.quot x y)

(** val fits32 : Zbig.t -> bool **)

let fits32 z0 =
  (&&) (Z.leb int_min z0) (Z.leb z0 int_max32)

(** val checked : aop -> Zbig.t -> Zbig.t -> Zbig.t res **)

let checked o x y =
  let z0 = arith o x y in
  if (&&) (Z.leb int_min z0) (Z.leb z0 int_max32) then Ok z0 else RAbort

type 's outcome =
| Normal of 's
| OFault
| OAbort
| OOF

type cell = { cid : int; cval : Zbig.t }

(** val find_id : cell list -> int -> int option **)

let rec find_id l id =
  match l with
  | [] -> None
  | c :: r ->
    if (=) c.cid id
    then Some 0
    else option_map (fun x -> Stdlib.Int.succ x) (find_id r id)

(** val upd : (int -> 'a1) -> int -> 'a1 -> int -> 'a1 **)

let upd f k v k' =
  if (=) k k' then v else f k'

(** val set_all : (var -> Zbig.t) -> (var * Zbig.t) list -> var -> Zbig.t **)

let rec set_all m = function
| [] -> m
| p :: r -> let (x, v) = p in set_all (upd m x v) r

(** val replace_nth : 'a1 list -> int -> 'a1 -> 'a1 list **)

let rec replace_nth l n0 x =
  match l with
  | [] -> []
  | h :: t ->
    ((fun fO fS n -> if n=0 then fO () else fS (n-1))
       (fun _ -> x :: t)
       (fun n' -> h :: (replace_nth t n' x))
       n0)

(** val in_range : Zbig.t -> int -> bool **)

let in_range z0 len =
  (&&) (Z.leb Zbig.zero z0) (Z.ltb z0 (Z.of_nat len))

type cst = { c_vars : (var -> Zbig.t);
             c_ptrs : (pvar -> ((phys * int) * int) option);
             c_mem : (phys -> cell list);
             c_own : (oname -> (phys * int) option); c_next : int;
             c_in : Zbig.t list; c_isl : Zbig.t list; c_fl : finterp }

(** val c_set_vars : cst -> (var -> Zbig.t) -> cst **)

let c_set_vars s v =
  { c_vars = v; c_ptrs = s.c_ptrs; c_mem = s.c_mem; c_own = s.c_own; c_next =
    s.c_next; c_in = s.c_in; c_isl = s.c_isl; c_fl = s.c_fl }

(** val c_set_ptrs : cst -> (pvar -> ((phys * int) * int) option) -> cst **)

let c_set_ptrs s v =
  { c_vars = s.c_vars; c_ptrs = v; c_mem = s.c_mem; c_own = s.c_own; c_next =
    s.c_next; c_in = s.c_in; c_isl = s.c_isl; c_fl = s.c_fl }

(** val c_set_mem : cst -> (phys -> cell list) -> cst **)

let c_set_mem s v =
  { c_vars = s.c_vars; c_ptrs = s.c_ptrs; c_mem = v; c_own = s.c_own;
    c_next = s.c_next; c_in = s.c_in; c_isl = s.c_isl; c_fl = s.c_fl }

(** val c_set_own : cst -> (oname -> (phys * int) option) -> cst **)

let c_set_own s v =
  { c_vars = s.c_vars; c_ptrs = s.c_ptrs; c_mem = s.c_mem; c_own = v;
    c_next = s.c_next; c_in = s.c_in; c_isl = s.c_isl; c_fl = s.c_fl }

(** val c_cell : cst -> phys -> int -> int -> cell option **)

let c_cell s ps off id =
  match nth_error (s.c_mem ps) off with
  | Some c -> if (=) c.cid id then Some c else None
  | None -> None

(** val ceval : cst -> expr -> Zbig.t res **)

let rec ceval s = function
| EConst z0 -> Ok z0
| EVar x -> Ok (s.c_vars x)
| EAdd (a, b) ->
  rbind (ceval s a) (fun x -> rbind (ceval s b) (fun y -> Ok (Z.add x y)))
| ELt (a, b) ->
  rbind (ceval s a) (fun x ->
    rbind (ceval s b) (fun y -> Ok
      (if Z.ltb x y then Zbig.one else Zbig.zero)))
| ENot a ->
  rbind (ceval s a) (fun x -> Ok
    (if Z.eqb x Zbig.zero then Zbig.one else Zbig.zero))
| EAnd (a, b) ->
  rbind (ceval s a) (fun x ->
    if Z.eqb x Zbig.zero
    then Ok Zbig.zero
    else rbind (ceval s b) (fun y -> Ok
           (if Z.eqb y Zbig.zero then Zbig.zero else Zbig.one)))
| ELen o ->
  (match s.c_own o with
   | Some p -> let (ps, m) = p in Ok (Z.of_nat (sub (length (s.c_mem ps)) m))
   | None -> RFault)
| EDeref p ->
  (match s.c_ptrs p with
   | Some p0 ->
     let (p1, id) = p0 in
     let (ps, off) = p1 in
     (match c_cell s ps off id with
      | Some c -> Ok c.cval
      | None -> RFault)
   | None -> RFault)
| EIndex (o, i) ->
  rbind (ceval s i) (fun z0 ->
    match s.c_own o with
    | Some p ->
      let (ps, m) = p in
      if in_range z0 (sub (length (s.c_mem ps)) m)
      then (match nth_error (s.c_mem ps) (add m (Z.to_nat z0)) with
            | Some c -> Ok c.cval
            | None -> RFault)
      else RFault
    | None -> RFault)
| EArith (op, a, b) ->
  rbind (ceval s a) (fun x -> rbind (ceval s b) (fun y -> checked op x y))
| EWrap (op, a, b) ->
  rbind (ceval s a) (fun x ->
    rbind (ceval s b) (fun y -> Ok (wrap32 (arith op x y))))
| ELin (k, m, a) -> rbind (ceval s a) (fun x -> Ok (Z.add (Z.mul k x) m))
| ENotNull p ->
  (match s.c_ptrs p with
   | Some _ -> Ok Zbig.one
   | None -> Ok Zbig.zero)
| EQuot (m, a, b) ->
  rbind (ceval s a) (fun x -> rbind (ceval s b) (fun y -> quot0 m x y))
| EFits (op, a, b) ->
  rbind (ceval s a) (fun x ->
    rbind (ceval s b) (fun y -> Ok
      (if fits32 (arith op x y) then Zbig.one else Zbig.zero)))
| EPtrVal p ->
  (match s.c_ptrs p with
   | Some p0 -> let (_, id) = p0 in Ok (Z.add (Z.of_nat id) Zbig.one)
   | None -> Ok Zbig.zero)
| EBin (op, a, b) ->
  rbind (ceval s a) (fun x -> rbind (ceval s b) (fun y -> Ok (arith op x y)))
| EMod (lo, md0, a) -> rbind (ceval s a) (fun x -> Ok (wrapr lo md0 x))
| EBits (o, a, b) ->
  rbind (ceval s a) (fun x -> rbind (ceval s b) (fun y -> Ok (bits o x y)))
| EShift (l, w, a, b) ->
  rbind (ceval s a) (fun x -> rbind (ceval s b) (fun y -> shift0 l w x y))
| EFl (o, a, b) ->
  rbind (ceval s a) (fun x -> rbind (ceval s b) (fun y -> Ok (s.c_fl o x y)))
| EIdx (o, p) ->
  (match s.c_ptrs p with
   | Some p0 ->
     let (p1, id) = p0 in
     let (ps, off) = p1 in
     (match c_cell s ps off id with
      | Some _ ->
        (match s.c_own o with
         | Some p2 ->
           let (ps', m) = p2 in
           if (=) ps ps' then Ok (Z.of_nat (sub off m)) else RFault
         | None -> RFault)
      | None -> RFault)
   | None -> RFault)

(** val cevals : cst -> expr list -> Zbig.t list res **)

let rec cevals s = function
| [] -> Ok []
| e :: r ->
  rbind (ceval s e) (fun v -> rbind (cevals s r) (fun vs -> Ok (v :: vs)))

(** val cfind : cst -> phys list -> int -> (phys * int) option **)

let rec cfind s stacks0 id =
  match stacks0 with
  | [] -> None
  | ps :: r ->
    (match find_id (s.c_mem ps) id with
     | Some off -> Some (ps, off)
     | None -> cfind s r id)

(** val c_close : oname -> cst -> cst **)

let c_close o s =
  match s.c_own o with
  | Some p ->
    let (ps, m) = p in
    c_set_own (c_set_mem s (upd s.c_mem ps (firstn m (s.c_mem ps))))
      (upd s.c_own o None)
  | None -> s

(** val c_link_ok : cst -> pvar -> pvar -> bool **)

let c_link_ok s p q =
  match s.c_ptrs q with
  | Some p0 ->
    let (p1, idq) = p0 in
    let (psq, offq) = p1 in
    (match c_cell s psq offq idq with
     | Some _ ->
       (match s.c_ptrs p with
        | Some p2 -> let (p3, _) = p2 in let (ps, _) = p3 in (=) ps psq
        | None -> false)
     | None -> false)
  | None -> true

(** val cexec : int -> stmt -> cst -> cst outcome **)

let rec cexec fuel st s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> OOF)
    (fun f ->
    match st with
    | SSkip -> Normal s
    | SSeq (a, b) ->
      (match cexec f a s with
       | Normal s' -> cexec f b s'
       | x -> x)
    | SIf (c, a, b) ->
      (match ceval s c with
       | Ok z0 -> if Z.eqb z0 Zbig.zero then cexec f b s else cexec f a s
       | RFault -> OFault
       | RAbort -> OAbort)
    | SWhile (c, b) ->
      (match ceval s c with
       | Ok z0 ->
         if Z.eqb z0 Zbig.zero
         then Normal s
         else (match cexec f b s with
               | Normal s' -> cexec f (SWhile (c, b)) s'
               | x -> x)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SAssign (x, e) ->
      (match ceval s e with
       | Ok z0 -> Normal (c_set_vars s (upd s.c_vars x z0))
       | RFault -> OFault
       | RAbort -> OAbort)
    | SInput x ->
      (match s.c_in with
       | [] -> OAbort
       | z0 :: rest ->
         Normal { c_vars = (upd s.c_vars x z0); c_ptrs = s.c_ptrs; c_mem =
           s.c_mem; c_own = s.c_own; c_next = s.c_next; c_in = rest; c_isl =
           s.c_isl; c_fl = s.c_fl })
    | SOwner (o, _, ps, body) ->
      let s1 = c_set_own s (upd s.c_own o (Some (ps, (length (s.c_mem ps)))))
      in
      (match cexec f body s1 with
       | Normal s2 -> Normal (c_close o s2)
       | x -> x)
    | SAlloc (p, o, e) ->
      (match ceval s e with
       | Ok v ->
         (match s.c_own o with
          | Some p0 ->
            let (ps, _) = p0 in
            Normal { c_vars = s.c_vars; c_ptrs =
            (upd s.c_ptrs p (Some ((ps, (length (s.c_mem ps))), s.c_next)));
            c_mem =
            (upd s.c_mem ps
              (app (s.c_mem ps) ({ cid = s.c_next; cval = v } :: [])));
            c_own = s.c_own; c_next = (Stdlib.Int.succ s.c_next); c_in =
            s.c_in; c_isl = s.c_isl; c_fl = s.c_fl }
          | None -> OFault)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SAddr (p, o, i) ->
      (match ceval s i with
       | Ok z0 ->
         (match s.c_own o with
          | Some p0 ->
            let (ps, m) = p0 in
            if in_range z0 (sub (length (s.c_mem ps)) m)
            then (match nth_error (s.c_mem ps) (add m (Z.to_nat z0)) with
                  | Some c ->
                    Normal
                      (c_set_ptrs s
                        (upd s.c_ptrs p (Some ((ps, (add m (Z.to_nat z0))),
                          c.cid))))
                  | None -> OFault)
            else OFault
          | None -> OFault)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SCopy (p, q) -> Normal (c_set_ptrs s (upd s.c_ptrs p (s.c_ptrs q)))
    | SNull p -> Normal (c_set_ptrs s (upd s.c_ptrs p None))
    | SStore (p, e) ->
      (match ceval s e with
       | Ok v ->
         (match s.c_ptrs p with
          | Some p0 ->
            let (p1, id) = p0 in
            let (ps, off) = p1 in
            (match c_cell s ps off id with
             | Some _ ->
               Normal
                 (c_set_mem s
                   (upd s.c_mem ps
                     (replace_nth (s.c_mem ps) off { cid = id; cval = v })))
             | None -> OFault)
          | None -> OFault)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SWriteIdx (o, i, e) ->
      (match ceval s i with
       | Ok z0 ->
         (match ceval s e with
          | Ok v ->
            (match s.c_own o with
             | Some p ->
               let (ps, m) = p in
               if in_range z0 (sub (length (s.c_mem ps)) m)
               then (match nth_error (s.c_mem ps) (add m (Z.to_nat z0)) with
                     | Some c ->
                       Normal
                         (c_set_mem s
                           (upd s.c_mem ps
                             (replace_nth (s.c_mem ps) (add m (Z.to_nat z0))
                               { cid = c.cid; cval = v })))
                     | None -> OFault)
               else OFault
             | None -> OFault)
          | RFault -> OFault
          | RAbort -> OAbort)
       | RFault -> OFault
       | RAbort -> OAbort)
    | STruncate (o, n0) ->
      (match ceval s n0 with
       | Ok z0 ->
         (match s.c_own o with
          | Some p ->
            let (ps, m) = p in
            if (&&) (Z.leb Zbig.zero z0)
                 (Z.leb z0 (Z.of_nat (sub (length (s.c_mem ps)) m)))
            then Normal
                   (c_set_mem s
                     (upd s.c_mem ps
                       (firstn (add m (Z.to_nat z0)) (s.c_mem ps))))
            else OAbort
          | None -> OFault)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SIsland g ->
      (match g s.c_isl with
       | Some l ->
         Normal { c_vars = s.c_vars; c_ptrs = s.c_ptrs; c_mem = s.c_mem;
           c_own = s.c_own; c_next = s.c_next; c_in = s.c_in; c_isl = l;
           c_fl = s.c_fl }
       | None -> OAbort)
    | SInputOr (x, b) ->
      (match s.c_in with
       | [] -> cexec f b s
       | z0 :: rest ->
         Normal { c_vars = (upd s.c_vars x z0); c_ptrs = s.c_ptrs; c_mem =
           s.c_mem; c_own = s.c_own; c_next = s.c_next; c_in = rest; c_isl =
           s.c_isl; c_fl = s.c_fl })
    | SPtrLoad (p, e, stacks0) ->
      (match ceval s e with
       | Ok z0 ->
         if Z.eqb z0 Zbig.zero
         then Normal (c_set_ptrs s (upd s.c_ptrs p None))
         else if Z.ltb z0 Zbig.zero
              then OFault
              else (match cfind s stacks0 (Z.to_nat (Z.sub z0 Zbig.one)) with
                    | Some p0 ->
                      Normal
                        (c_set_ptrs s
                          (upd s.c_ptrs p (Some (p0,
                            (Z.to_nat (Z.sub z0 Zbig.one))))))
                    | None -> OFault)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SLinkStore (p, q) ->
      if c_link_ok s p q then cexec f (SStore (p, (EPtrVal q))) s else OFault
    | SCallF (fr, args, res0, dst, b) ->
      (match cevals s (map snd args) with
       | Ok vs ->
         (match cexec f (unroll fr res0 b b)
                  (c_set_vars s
                    (set_all s.c_vars (combine (map fst args) vs))) with
          | Normal s2 ->
            Normal
              (c_set_vars s2
                (upd (set_all s2.c_vars (combine fr (map s.c_vars fr))) dst
                  (s2.c_vars res0)))
          | x -> x)
       | RFault -> OFault
       | RAbort -> OAbort)
    | _ -> OAbort)
    fuel

type mode =
| Strict
| Lifetime

(** val oob : mode -> 'a1 res **)

let oob = function
| Strict -> RFault
| Lifetime -> RAbort

(** val ooob : mode -> 'a1 outcome **)

let ooob = function
| Strict -> OFault
| Lifetime -> OAbort

type ast = { a_vars : (var -> Zbig.t);
             a_ptrs : (pvar -> ((int * int) * int) option);
             a_inst : (int -> cell list option);
             a_own : (oname -> int option); a_next : int; a_ninst : int;
             a_in : Zbig.t list; a_isl : Zbig.t list; a_fl : finterp }

(** val a_arr : ast -> oname -> (int * cell list) option **)

let a_arr s o =
  match s.a_own o with
  | Some i -> (match s.a_inst i with
               | Some l -> Some (i, l)
               | None -> None)
  | None -> None

(** val a_cell : ast -> int -> int -> int -> cell option **)

let a_cell s i idx id =
  match s.a_inst i with
  | Some l ->
    (match nth_error l idx with
     | Some c -> if (=) c.cid id then Some c else None
     | None -> None)
  | None -> None

(** val aeval : mode -> ast -> expr -> Zbig.t res **)

let rec aeval m s = function
| EConst z0 -> Ok z0
| EVar x -> Ok (s.a_vars x)
| EAdd (a, b) ->
  rbind (aeval m s a) (fun x -> rbind (aeval m s b) (fun y -> Ok (Z.add x y)))
| ELt (a, b) ->
  rbind (aeval m s a) (fun x ->
    rbind (aeval m s b) (fun y -> Ok
      (if Z.ltb x y then Zbig.one else Zbig.zero)))
| ENot a ->
  rbind (aeval m s a) (fun x -> Ok
    (if Z.eqb x Zbig.zero then Zbig.one else Zbig.zero))
| EAnd (a, b) ->
  rbind (aeval m s a) (fun x ->
    if Z.eqb x Zbig.zero
    then Ok Zbig.zero
    else rbind (aeval m s b) (fun y -> Ok
           (if Z.eqb y Zbig.zero then Zbig.zero else Zbig.one)))
| ELen o ->
  (match a_arr s o with
   | Some p -> let (_, l) = p in Ok (Z.of_nat (length l))
   | None -> RFault)
| EDeref p ->
  (match s.a_ptrs p with
   | Some p0 ->
     let (p1, id) = p0 in
     let (i, idx) = p1 in
     (match a_cell s i idx id with
      | Some c -> Ok c.cval
      | None -> RFault)
   | None -> RFault)
| EIndex (o, i) ->
  rbind (aeval m s i) (fun z0 ->
    match a_arr s o with
    | Some p ->
      let (_, l) = p in
      if in_range z0 (length l)
      then (match nth_error l (Z.to_nat z0) with
            | Some c -> Ok c.cval
            | None -> RFault)
      else oob m
    | None -> RFault)
| EArith (op, a, b) ->
  rbind (aeval m s a) (fun x -> rbind (aeval m s b) (fun y -> checked op x y))
| EWrap (op, a, b) ->
  rbind (aeval m s a) (fun x ->
    rbind (aeval m s b) (fun y -> Ok (wrap32 (arith op x y))))
| ELin (k, m', a) -> rbind (aeval m s a) (fun x -> Ok (Z.add (Z.mul k x) m'))
| ENotNull p ->
  (match s.a_ptrs p with
   | Some _ -> Ok Zbig.one
   | None -> Ok Zbig.zero)
| EQuot (r, a, b) ->
  rbind (aeval m s a) (fun x -> rbind (aeval m s b) (fun y -> quot0 r x y))
| EFits (op, a, b) ->
  rbind (aeval m s a) (fun x ->
    rbind (aeval m s b) (fun y -> Ok
      (if fits32 (arith op x y) then Zbig.one else Zbig.zero)))
| EPtrVal p ->
  (match s.a_ptrs p with
   | Some p0 -> let (_, id) = p0 in Ok (Z.add (Z.of_nat id) Zbig.one)
   | None -> Ok Zbig.zero)
| EBin (op, a, b) ->
  rbind (aeval m s a) (fun x ->
    rbind (aeval m s b) (fun y -> Ok (arith op x y)))
| EMod (lo, md0, a) -> rbind (aeval m s a) (fun x -> Ok (wrapr lo md0 x))
| EBits (o, a, b) ->
  rbind (aeval m s a) (fun x ->
    rbind (aeval m s b) (fun y -> Ok (bits o x y)))
| EShift (l, w, a, b) ->
  rbind (aeval m s a) (fun x -> rbind (aeval m s b) (fun y -> shift0 l w x y))
| EFl (o, a, b) ->
  rbind (aeval m s a) (fun x ->
    rbind (aeval m s b) (fun y -> Ok (s.a_fl o x y)))
| EIdx (o, p) ->
  (match s.a_ptrs p with
   | Some p0 ->
     let (p1, id) = p0 in
     let (i, idx) = p1 in
     (match a_cell s i idx id with
      | Some _ ->
        (match s.a_own o with
         | Some i' -> if (=) i i' then Ok (Z.of_nat idx) else RFault
         | None -> RFault)
      | None -> RFault)
   | None -> RFault)

(** val afind_from : ast -> int list -> int -> (int * int) option **)

let rec afind_from s is id =
  match is with
  | [] -> None
  | i :: r ->
    (match s.a_inst i with
     | Some l ->
       (match find_id l id with
        | Some n0 -> Some (i, n0)
        | None -> afind_from s r id)
     | None -> afind_from s r id)

(** val afind : ast -> int -> (int * int) option **)

let afind s id =
  afind_from s (seq 0 s.a_ninst) id

(** val a_set_inst : ast -> (int -> cell list option) -> ast **)

let a_set_inst s v =
  { a_vars = s.a_vars; a_ptrs = s.a_ptrs; a_inst = v; a_own = s.a_own;
    a_next = s.a_next; a_ninst = s.a_ninst; a_in = s.a_in; a_isl = s.a_isl;
    a_fl = s.a_fl }

(** val a_set_vars : ast -> (var -> Zbig.t) -> ast **)

let a_set_vars s v =
  { a_vars = v; a_ptrs = s.a_ptrs; a_inst = s.a_inst; a_own = s.a_own;
    a_next = s.a_next; a_ninst = s.a_ninst; a_in = s.a_in; a_isl = s.a_isl;
    a_fl = s.a_fl }

(** val aevals : mode -> ast -> expr list -> Zbig.t list res **)

let rec aevals m s = function
| [] -> Ok []
| e :: r ->
  rbind (aeval m s e) (fun v -> rbind (aevals m s r) (fun vs -> Ok (v :: vs)))

(** val a_set_ptrs : ast -> (pvar -> ((int * int) * int) option) -> ast **)

let a_set_ptrs s v =
  { a_vars = s.a_vars; a_ptrs = v; a_inst = s.a_inst; a_own = s.a_own;
    a_next = s.a_next; a_ninst = s.a_ninst; a_in = s.a_in; a_isl = s.a_isl;
    a_fl = s.a_fl }

(** val a_close : oname -> ast -> ast **)

let a_close o s =
  match s.a_own o with
  | Some i ->
    { a_vars = s.a_vars; a_ptrs = s.a_ptrs; a_inst = (upd s.a_inst i None);
      a_own = (upd s.a_own o None); a_next = s.a_next; a_ninst = s.a_ninst;
      a_in = s.a_in; a_isl = s.a_isl; a_fl = s.a_fl }
  | None -> s

(** val a_link_ok : ast -> pvar -> pvar -> bool **)

let a_link_ok s p q =
  match s.a_ptrs q with
  | Some p0 ->
    let (p1, idq) = p0 in
    let (iq, idxq) = p1 in
    (match a_cell s iq idxq idq with
     | Some _ ->
       (match s.a_ptrs p with
        | Some p2 -> let (p3, _) = p2 in let (i, _) = p3 in (=) i iq
        | None -> false)
     | None -> false)
  | None -> true

(** val aexec : mode -> int -> stmt -> ast -> ast outcome **)

let rec aexec m fuel st s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> OOF)
    (fun f ->
    match st with
    | SSkip -> Normal s
    | SSeq (a, b) ->
      (match aexec m f a s with
       | Normal s' -> aexec m f b s'
       | x -> x)
    | SIf (c, a, b) ->
      (match aeval m s c with
       | Ok z0 -> if Z.eqb z0 Zbig.zero then aexec m f b s else aexec m f a s
       | RFault -> OFault
       | RAbort -> OAbort)
    | SWhile (c, b) ->
      (match aeval m s c with
       | Ok z0 ->
         if Z.eqb z0 Zbig.zero
         then Normal s
         else (match aexec m f b s with
               | Normal s' -> aexec m f (SWhile (c, b)) s'
               | x -> x)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SAssign (x, e) ->
      (match aeval m s e with
       | Ok z0 ->
         Normal { a_vars = (upd s.a_vars x z0); a_ptrs = s.a_ptrs; a_inst =
           s.a_inst; a_own = s.a_own; a_next = s.a_next; a_ninst = s.a_ninst;
           a_in = s.a_in; a_isl = s.a_isl; a_fl = s.a_fl }
       | RFault -> OFault
       | RAbort -> OAbort)
    | SInput x ->
      (match s.a_in with
       | [] -> OAbort
       | z0 :: rest ->
         Normal { a_vars = (upd s.a_vars x z0); a_ptrs = s.a_ptrs; a_inst =
           s.a_inst; a_own = s.a_own; a_next = s.a_next; a_ninst = s.a_ninst;
           a_in = rest; a_isl = s.a_isl; a_fl = s.a_fl })
    | SOwner (o, _, _, body) ->
      let n0 = s.a_ninst in
      let s1 = { a_vars = s.a_vars; a_ptrs = s.a_ptrs; a_inst =
        (upd s.a_inst n0 (Some [])); a_own = (upd s.a_own o (Some n0));
        a_next = s.a_next; a_ninst = (Stdlib.Int.succ n0); a_in = s.a_in;
        a_isl = s.a_isl; a_fl = s.a_fl }
      in
      (match aexec m f body s1 with
       | Normal s2 -> Normal (a_close o s2)
       | x -> x)
    | SAlloc (p, o, e) ->
      (match aeval m s e with
       | Ok v ->
         (match a_arr s o with
          | Some p0 ->
            let (i, l) = p0 in
            Normal { a_vars = s.a_vars; a_ptrs =
            (upd s.a_ptrs p (Some ((i, (length l)), s.a_next))); a_inst =
            (upd s.a_inst i (Some
              (app l ({ cid = s.a_next; cval = v } :: [])))); a_own =
            s.a_own; a_next = (Stdlib.Int.succ s.a_next); a_ninst =
            s.a_ninst; a_in = s.a_in; a_isl = s.a_isl; a_fl = s.a_fl }
          | None -> OFault)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SAddr (p, o, i) ->
      (match aeval m s i with
       | Ok z0 ->
         (match a_arr s o with
          | Some p0 ->
            let (r, l) = p0 in
            if in_range z0 (length l)
            then (match nth_error l (Z.to_nat z0) with
                  | Some c ->
                    Normal
                      (a_set_ptrs s
                        (upd s.a_ptrs p (Some ((r, (Z.to_nat z0)), c.cid))))
                  | None -> OFault)
            else ooob m
          | None -> OFault)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SCopy (p, q) -> Normal (a_set_ptrs s (upd s.a_ptrs p (s.a_ptrs q)))
    | SNull p -> Normal (a_set_ptrs s (upd s.a_ptrs p None))
    | SStore (p, e) ->
      (match aeval m s e with
       | Ok v ->
         (match s.a_ptrs p with
          | Some p0 ->
            let (p1, id) = p0 in
            let (i, idx) = p1 in
            (match a_cell s i idx id with
             | Some _ ->
               (match s.a_inst i with
                | Some l ->
                  Normal
                    (a_set_inst s
                      (upd s.a_inst i (Some
                        (replace_nth l idx { cid = id; cval = v }))))
                | None -> OFault)
             | None -> OFault)
          | None -> OFault)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SWriteIdx (o, i, e) ->
      (match aeval m s i with
       | Ok z0 ->
         (match aeval m s e with
          | Ok v ->
            (match a_arr s o with
             | Some p ->
               let (r, l) = p in
               if in_range z0 (length l)
               then (match nth_error l (Z.to_nat z0) with
                     | Some c ->
                       Normal
                         (a_set_inst s
                           (upd s.a_inst r (Some
                             (replace_nth l (Z.to_nat z0) { cid = c.cid;
                               cval = v }))))
                     | None -> OFault)
               else ooob m
             | None -> OFault)
          | RFault -> OFault
          | RAbort -> OAbort)
       | RFault -> OFault
       | RAbort -> OAbort)
    | STruncate (o, n0) ->
      (match aeval m s n0 with
       | Ok z0 ->
         (match a_arr s o with
          | Some p ->
            let (r, l) = p in
            if (&&) (Z.leb Zbig.zero z0) (Z.leb z0 (Z.of_nat (length l)))
            then Normal
                   (a_set_inst s
                     (upd s.a_inst r (Some (firstn (Z.to_nat z0) l))))
            else OAbort
          | None -> OFault)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SIsland g ->
      (match g s.a_isl with
       | Some l ->
         Normal { a_vars = s.a_vars; a_ptrs = s.a_ptrs; a_inst = s.a_inst;
           a_own = s.a_own; a_next = s.a_next; a_ninst = s.a_ninst; a_in =
           s.a_in; a_isl = l; a_fl = s.a_fl }
       | None -> OAbort)
    | SInputOr (x, b) ->
      (match s.a_in with
       | [] -> aexec m f b s
       | z0 :: rest ->
         Normal { a_vars = (upd s.a_vars x z0); a_ptrs = s.a_ptrs; a_inst =
           s.a_inst; a_own = s.a_own; a_next = s.a_next; a_ninst = s.a_ninst;
           a_in = rest; a_isl = s.a_isl; a_fl = s.a_fl })
    | SPtrLoad (p, e, _) ->
      (match aeval m s e with
       | Ok z0 ->
         if Z.eqb z0 Zbig.zero
         then Normal (a_set_ptrs s (upd s.a_ptrs p None))
         else if Z.ltb z0 Zbig.zero
              then OFault
              else (match afind s (Z.to_nat (Z.sub z0 Zbig.one)) with
                    | Some p0 ->
                      Normal
                        (a_set_ptrs s
                          (upd s.a_ptrs p (Some (p0,
                            (Z.to_nat (Z.sub z0 Zbig.one))))))
                    | None -> OFault)
       | RFault -> OFault
       | RAbort -> OAbort)
    | SLinkStore (p, q) ->
      if a_link_ok s p q
      then aexec m f (SStore (p, (EPtrVal q))) s
      else OFault
    | SCallF (fr, args, res0, dst, b) ->
      (match aevals m s (map snd args) with
       | Ok vs ->
         (match aexec m f (unroll fr res0 b b)
                  (a_set_vars s
                    (set_all s.a_vars (combine (map fst args) vs))) with
          | Normal s2 ->
            Normal
              (a_set_vars s2
                (upd (set_all s2.a_vars (combine fr (map s.a_vars fr))) dst
                  (s2.a_vars res0)))
          | x -> x)
       | RFault -> OFault
       | RAbort -> OAbort)
    | _ -> OAbort)
    fuel

(** val cinitf : finterp -> Zbig.t list -> Zbig.t list -> cst **)

let cinitf fl inp isl =
  { c_vars = (fun _ -> Zbig.zero); c_ptrs = (fun _ -> None); c_mem =
    (fun _ -> []); c_own = (fun _ -> None); c_next = 0; c_in = inp; c_isl =
    isl; c_fl = fl }

(** val ainitf : finterp -> Zbig.t list -> Zbig.t list -> ast **)

let ainitf fl inp isl =
  { a_vars = (fun _ -> Zbig.zero); a_ptrs = (fun _ -> None); a_inst =
    (fun _ -> None); a_own = (fun _ -> None); a_next = 0; a_ninst = 0; a_in =
    inp; a_isl = isl; a_fl = fl }

(** val cinit : Zbig.t list -> Zbig.t list -> cst **)

let cinit =
  cinitf (fun _ _ _ -> Zbig.zero)

(** val ainit : Zbig.t list -> Zbig.t list -> ast **)

let ainit =
  ainitf (fun _ _ _ -> Zbig.zero)

type genv = ((oname * kind) * phys) list

(** val entry_phys : ((oname * kind) * phys) -> phys **)

let entry_phys = function
| (_, q) -> q

(** val lookup : genv -> oname -> (kind * phys) option **)

let rec lookup g o =
  match g with
  | [] -> None
  | p :: g' ->
    let (p0, q) = p in
    let (o', k) = p0 in if (=) o o' then Some (k, q) else lookup g' o

(** val innermost_on : genv -> oname -> bool **)

let rec innermost_on g o =
  match g with
  | [] -> false
  | p :: g' ->
    let (p0, q) = p in
    let (o', _) = p0 in
    if (=) o o'
    then forallb (fun e -> negb ((=) (entry_phys e) q)) g'
    else innermost_on g' o

(** val is_buf : genv -> oname -> bool **)

let is_buf g o =
  match lookup g o with
  | Some p ->
    let (k, _) = p in (match k with
                       | KRegion -> false
                       | KBuffer -> true)
  | None -> false

(** val phys_free_for : genv -> kind -> phys -> bool **)

let phys_free_for g k ps =
  forallb (fun pat ->
    let (y, q) = pat in
    let (_, k') = y in
    (||) (negb ((=) q ps))
      (match k with
       | KRegion -> (match k' with
                     | KRegion -> true
                     | KBuffer -> false)
       | KBuffer -> false)) g

(** val wfe : genv -> expr -> bool **)

let rec wfe g = function
| EAdd (a, b) -> (&&) (wfe g a) (wfe g b)
| ELt (a, b) -> (&&) (wfe g a) (wfe g b)
| ENot a -> wfe g a
| EAnd (a, b) -> (&&) (wfe g a) (wfe g b)
| ELen o -> is_buf g o
| EIndex (o, i) -> (&&) (is_buf g o) (wfe g i)
| EArith (_, a, b) -> (&&) (wfe g a) (wfe g b)
| EWrap (_, a, b) -> (&&) (wfe g a) (wfe g b)
| ELin (_, _, a) -> wfe g a
| EQuot (_, a, b) -> (&&) (wfe g a) (wfe g b)
| EFits (_, a, b) -> (&&) (wfe g a) (wfe g b)
| EBin (_, a, b) -> (&&) (wfe g a) (wfe g b)
| EMod (_, _, a) -> wfe g a
| EBits (_, a, b) -> (&&) (wfe g a) (wfe g b)
| EShift (_, _, a, b) -> (&&) (wfe g a) (wfe g b)
| EFl (_, a, b) -> (&&) (wfe g a) (wfe g b)
| EIdx (o, _) -> is_buf g o
| _ -> true

(** val no_recur : stmt -> bool **)

let rec no_recur = function
| SSeq (a, b) -> (&&) (no_recur a) (no_recur b)
| SIf (_, a, b) -> (&&) (no_recur a) (no_recur b)
| SWhile (_, b) -> no_recur b
| SOwner (_, _, _, b) -> no_recur b
| SInputOr (_, b) -> no_recur b
| SRecur (_, _) -> false
| _ -> true

(** val rec_closed : stmt -> bool **)

let rec rec_closed = function
| SSeq (a, b) -> (&&) (rec_closed a) (rec_closed b)
| SIf (_, a, b) -> (&&) (rec_closed a) (rec_closed b)
| SWhile (_, b) -> rec_closed b
| SOwner (_, _, _, b) -> no_recur b
| SInputOr (_, b) -> rec_closed b
| _ -> true

(** val wf : genv -> stmt -> bool **)

let rec wf g = function
| SSeq (a, b) -> (&&) (wf g a) (wf g b)
| SIf (c, a, b) -> (&&) ((&&) (wfe g c) (wf g a)) (wf g b)
| SWhile (c, b) -> (&&) (wfe g c) (wf g b)
| SAssign (_, e) -> wfe g e
| SOwner (o, k, ps, body) ->
  (&&)
    ((&&) (match lookup g o with
           | Some _ -> false
           | None -> true) (phys_free_for g k ps))
    (wf (app g (((o, k), ps) :: [])) body)
| SAlloc (_, o, e) -> (&&) (wfe g e) (innermost_on g o)
| SAddr (_, o, i) -> (&&) (is_buf g o) (wfe g i)
| SStore (_, e) -> wfe g e
| SWriteIdx (o, i, e) -> (&&) ((&&) (is_buf g o) (wfe g i)) (wfe g e)
| STruncate (o, n0) -> (&&) (is_buf g o) (wfe g n0)
| SInputOr (_, b) -> wf g b
| SPtrLoad (_, e, stacks0) ->
  (&&) (wfe g e) (forallb (fun en -> existsb ((=) (entry_phys en)) stacks0) g)
| SCallF (_, args, _, _, b) ->
  (&&) ((&&) (forallb (wfe g) (map snd args)) (wf g b)) (rec_closed b)
| SRecur (args, _) -> forallb (wfe g) (map snd args)
| _ -> true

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
| IRecReadAt of int * string * string * string list
   * ((string * string) * item list) list * item list option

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

(** val ety_eqb : ety -> ety -> bool **)

let ety_eqb a b =
  match a with
  | TyInt -> (match b with
              | TyInt -> true
              | _ -> false)
  | TyChar -> (match b with
               | TyChar -> true
               | _ -> false)
  | TyStruct x -> (match b with
                   | TyStruct y -> (=) x y
                   | _ -> false)
  | TyU32 -> (match b with
              | TyU32 -> true
              | _ -> false)
  | TyI64 -> (match b with
              | TyI64 -> true
              | _ -> false)
  | TyU64 -> (match b with
              | TyU64 -> true
              | _ -> false)
  | TyBool -> (match b with
               | TyBool -> true
               | _ -> false)
  | TyF32 -> (match b with
              | TyF32 -> true
              | _ -> false)
  | TyF64 -> (match b with
              | TyF64 -> true
              | _ -> false)
  | TyI8 -> (match b with
             | TyI8 -> true
             | _ -> false)
  | TyU8 -> (match b with
             | TyU8 -> true
             | _ -> false)
  | TyI16 -> (match b with
              | TyI16 -> true
              | _ -> false)
  | TyU16 -> (match b with
              | TyU16 -> true
              | _ -> false)

(** val is_scalar : ety -> bool **)

let is_scalar = function
| TyStruct _ -> false
| _ -> true

(** val fd_name : fdecl -> string **)

let fd_name = function
| FScalar (_, f, _) -> f
| FPtr (_, f) -> f
| FBuf (_, f) -> f
| FStruct (_, f) -> f
| FLink (_, _, _, f, _) -> f
| FText (_, f) -> f
| FArrF (_, _, f) -> f
| FFn (_, _, f, _) -> f
| FBase _ -> "$base"

(** val find_struct : sdecl list -> string -> sdecl option **)

let rec find_struct ss s =
  match ss with
  | [] -> None
  | d :: r -> if (=) d.sd_name s then Some d else find_struct r s

(** val find_fn : fn list -> string -> fn option **)

let rec find_fn fs g =
  match fs with
  | [] -> None
  | h :: r -> if (=) h.fn_name g then Some h else find_fn r g

(** val find_method : sdecl list -> string -> string -> fn option **)

let find_method ss s m =
  match find_struct ss s with
  | Some d -> find_fn d.sd_methods m
  | None -> None

(** val derives_f : int -> sdecl list -> string -> string -> bool **)

let rec derives_f fuel ss b s =
  (||) ((=) b s)
    ((fun fO fS n -> if n=0 then fO () else fS (n-1))
       (fun _ -> false)
       (fun fu ->
       match find_struct ss s with
       | Some d ->
         (match d.sd_fields with
          | [] -> false
          | f :: _ ->
            (match f with
             | FBase p -> derives_f fu ss b p
             | _ -> false))
       | None -> false)
       fuel)

(** val derives : sdecl list -> string -> string -> bool **)

let derives ss b s =
  derives_f (Stdlib.Int.succ (length ss)) ss b s

(** val index_of : string list -> string -> int **)

let rec index_of l s =
  match l with
  | [] -> 0
  | h :: t -> if (=) h s then 0 else Stdlib.Int.succ (index_of t s)

(** val digit : int -> string **)

let digit n0 =
  (* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

    ((ascii_of_nat
       (add (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ 0))))))))))))))))))))))))))))))))))))))))))))))))
         n0)), "")

(** val digits_fuel : int -> Zbig.t -> string **)

let rec digits_fuel fuel n0 =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> "")
    (fun f ->
    if N.ltb n0 ((fun p -> Zbig.shift_left p 1)
         ((fun p -> Zbig.succ (Zbig.shift_left p 1))
         ((fun p -> Zbig.shift_left p 1) Zbig.one)))
    then digit (N.to_nat n0)
    else (^)
           (digits_fuel f
             (N.div n0 ((fun p -> Zbig.shift_left p 1)
               ((fun p -> Zbig.succ (Zbig.shift_left p 1))
               ((fun p -> Zbig.shift_left p 1) Zbig.one)))))
           (digit
             (N.to_nat
               (N.modulo n0 ((fun p -> Zbig.shift_left p 1)
                 ((fun p -> Zbig.succ (Zbig.shift_left p 1))
                 ((fun p -> Zbig.shift_left p 1) Zbig.one)))))))
    fuel

(** val string_of_Z : Zbig.t -> string **)

let string_of_Z z0 =
  if Z.ltb z0 Zbig.zero
  then (^) "-"
         (digits_fuel (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           0)))))))))))))))))))))))) (Z.to_N (Z.opp z0)))
  else digits_fuel (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ 0)))))))))))))))))))))))) (Z.to_N z0)

(** val string_of_nat : int -> string **)

let string_of_nat n0 =
  string_of_Z (Z.of_nat n0)

(** val arrow : string -> string -> string **)

let arrow p f =
  (^) p ((^) "->" f)

(** val dot : string -> string -> string **)

let dot x f =
  (^) x ((^) "." f)

(** val nodup_str : string list -> bool **)

let rec nodup_str = function
| [] -> true
| h :: t -> (&&) (negb (existsb ((=) h) t)) (nodup_str t)

(** val dedup : string list -> string list **)

let rec dedup = function
| [] -> []
| h :: t -> if existsb ((=) h) t then dedup t else h :: (dedup t)

(** val codes : string -> Zbig.t list **)

let codes s =
  map (fun c -> Z.of_nat (nat_of_ascii c))
    ((fun s -> List.init (String.length s) (fun i -> s.[i])) s)

(** val is_nil : 'a1 list -> bool **)

let is_nil = function
| [] -> true
| _ :: _ -> false

type leaf =
| LS of ety
| LP of ety
| LL of lw * bool * ety

(** val leaves : int -> sdecl list -> string -> (string * leaf) list **)

let rec leaves fuel ss s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> [])
    (fun fu ->
    match find_struct ss s with
    | Some d ->
      flat_map (fun fd ->
        match fd with
        | FScalar (t, f, _) -> (f, (LS t)) :: []
        | FPtr (t, f) -> (f, (LP t)) :: []
        | FStruct (s', f) ->
          map (fun pl -> ((dot f (fst pl)), (snd pl))) (leaves fu ss s')
        | FLink (w, o, t, f, _) -> (f, (LL (w, o, t))) :: []
        | FFn (_, _, f, _) -> (f, (LS TyInt)) :: []
        | _ -> []) d.sd_fields
    | None -> [])
    fuel

(** val sfuel : sdecl list -> int **)

let sfuel ss =
  Stdlib.Int.succ (length ss)

(** val lvs : sdecl list -> ety -> (string * leaf) list **)

let lvs ss = function
| TyStruct s -> leaves (sfuel ss) ss s
| _ -> []

(** val arity : sdecl list -> ety -> int **)

let arity ss t = match t with
| TyStruct _ -> length (lvs ss t)
| _ -> Stdlib.Int.succ 0

(** val leaf_at :
    (string * leaf) list -> string -> int -> (int * leaf) option **)

let rec leaf_at l f k =
  match l with
  | [] -> None
  | p :: r ->
    let (g, lf) = p in
    if (=) g f then Some (k, lf) else leaf_at r f (Stdlib.Int.succ k)

(** val leaf_of : sdecl list -> ety -> string -> (int * leaf) option **)

let leaf_of ss t f =
  leaf_at (lvs ss t) f 0

(** val sub_leaves :
    (string * leaf) list -> string -> int -> (int * string) list **)

let rec sub_leaves l f k =
  match l with
  | [] -> []
  | p :: r ->
    let (g, _) = p in
    if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
         ((^) f ".") g
    then (k,
           (substring (add (length0 f) (Stdlib.Int.succ 0))
             (sub (sub (length0 g) (length0 f)) (Stdlib.Int.succ 0)) g)) :: 
           (sub_leaves r f (Stdlib.Int.succ k))
    else sub_leaves r f (Stdlib.Int.succ k)

(** val objs : int -> sdecl list -> string -> (string * string) list **)

let rec objs fuel ss s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> [])
    (fun fu ->
    match find_struct ss s with
    | Some d ->
      flat_map (fun fd ->
        match fd with
        | FStruct (s', f) ->
          (f,
            s') :: (map (fun p -> ((dot f (fst p)), (snd p))) (objs fu ss s'))
        | _ -> []) d.sd_fields
    | None -> [])
    fuel

(** val assoc : (string * 'a1) list -> string -> 'a1 option **)

let rec assoc l x =
  match l with
  | [] -> None
  | p :: r -> let (y, v) = p in if (=) x y then Some v else assoc r x

(** val field_struct : sdecl list -> string -> string -> string option **)

let field_struct ss s f =
  assoc (objs (sfuel ss) ss s) f

(** val link_free : sdecl list -> string -> bool **)

let link_free ss s =
  match find_struct ss s with
  | Some d ->
    forallb (fun fd ->
      match fd with
      | FLink (_, _, _, _, _) -> false
      | _ -> true) d.sd_fields
  | None -> false

(** val plain : int -> sdecl list -> string -> bool **)

let rec plain fuel ss s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> false)
    (fun fu ->
    match find_struct ss s with
    | Some d ->
      (match d.sd_ctor with
       | Some _ -> false
       | None ->
         (match d.sd_dtor with
          | Some _ -> false
          | None ->
            (match d.sd_methods with
             | [] ->
               (&&)
                 ((&&) (Nat.ltb 0 (length d.sd_fields))
                   (match d.sd_fields with
                    | [] -> true
                    | f :: _ ->
                      (match f with
                       | FLink (_, _, _, _, _) -> false
                       | _ -> true)))
                 (forallb (fun fd ->
                   match fd with
                   | FScalar (t, _, _) -> is_scalar t
                   | FPtr (t, _) ->
                     (match t with
                      | TyStruct s' -> (||) ((=) s' s) (plain fu ss s')
                      | _ -> true)
                   | FStruct (s', _) ->
                     (&&) (plain fu ss s') (link_free ss s')
                   | FLink (_, o, t, _, slf) ->
                     (match t with
                      | TyStruct s' ->
                        (&&) ((||) ((=) s' s) (plain fu ss s'))
                          ((||) (negb slf) ((&&) (negb o) ((=) s' s)))
                      | _ -> negb slf)
                   | _ -> false) d.sd_fields)
             | _ :: _ -> false)))
    | None -> false)
    fuel

(** val elem_ok : sdecl list -> ety -> bool **)

let elem_ok ss = function
| TyStruct s -> plain (sfuel ss) ss s
| _ -> true

(** val is_link : leaf -> bool **)

let is_link = function
| LL (_, _, _) -> true
| _ -> false

(** val self_fields : sdecl list -> string -> string list **)

let self_fields ss s =
  match find_struct ss s with
  | Some d ->
    flat_map (fun fd ->
      match fd with
      | FLink (_, _, _, f, slf) -> if slf then f :: [] else []
      | _ -> []) d.sd_fields
  | None -> []

(** val is_self : sx -> bool **)

let is_self = function
| XVar x ->
  let n0 = length0 x in
  (&&)
    ((<=) (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ 0))))) n0)
    ((=)
      (substring
        (sub n0 (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ 0)))))) (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        0))))) x) "$self")
| _ -> false

(** val self_suffix : sx list -> bool **)

let rec self_suffix = function
| [] -> true
| e :: r -> if is_self e then forallb is_self r else self_suffix r

(** val holds_ptrs : sdecl list -> ety -> bool **)

let holds_ptrs ss t =
  existsb (fun pl -> match snd pl with
                     | LS _ -> false
                     | _ -> true) (lvs ss t)

(** val rec_fixed : sdecl list -> string list -> bool **)

let rec_fixed ss ks =
  forallb (fun k ->
    match find_struct ss k with
    | Some d ->
      forallb (fun fd ->
        match fd with
        | FText (_, _) -> false
        | FArrF (_, _, _) -> false
        | _ -> true) d.sd_fields
    | None -> false) ks

(** val has_links : sdecl list -> ety -> bool **)

let has_links ss t =
  existsb (fun pl -> is_link (snd pl)) (lvs ss t)

type lk =
| KScal of ety
| KPtr of ety
| KBufk of ety

(** val lfields : int -> sdecl list -> string -> (string * lk) list **)

let rec lfields fuel ss s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> [])
    (fun fu ->
    match find_struct ss s with
    | Some d ->
      flat_map (fun fd ->
        match fd with
        | FScalar (t, f, _) -> (f, (KScal t)) :: []
        | FPtr (t, f) -> (f, (KPtr t)) :: []
        | FBuf (t, f) -> (f, (KBufk t)) :: []
        | FStruct (s', f) ->
          map (fun pl -> ((dot f (fst pl)), (snd pl))) (lfields fu ss s')
        | FLink (_, _, t, f, _) -> (f, (KPtr t)) :: []
        | _ -> []) d.sd_fields
    | None -> [])
    fuel

(** val lfs : sdecl list -> string -> (string * lk) list **)

let lfs ss s =
  lfields (sfuel ss) ss s

(** val vplain : int -> sdecl list -> string -> bool **)

let rec vplain fuel ss s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> false)
    (fun fu ->
    match find_struct ss s with
    | Some d ->
      (match d.sd_dtor with
       | Some _ -> false
       | None ->
         (&&) (Nat.ltb 0 (length d.sd_fields))
           (forallb (fun fd ->
             match fd with
             | FScalar (_, _, _) -> true
             | FStruct (s', _) -> vplain fu ss s'
             | _ -> false) d.sd_fields))
    | None -> false)
    fuel

(** val agg_ok : sdecl list -> string -> bool **)

let agg_ok ss s =
  match find_struct ss s with
  | Some d ->
    (match d.sd_ctor with
     | Some _ -> false
     | None ->
       (match d.sd_dtor with
        | Some _ -> false
        | None ->
          forallb (fun fd ->
            match fd with
            | FScalar (_, _, _) -> true
            | _ -> false) d.sd_fields))
  | None -> false

(** val sleaves : sdecl list -> string -> (string * ety) list **)

let sleaves ss s =
  flat_map (fun pl ->
    match snd pl with
    | KScal t -> ((fst pl), t) :: []
    | _ -> []) (lfs ss s)

(** val obj_copy :
    sdecl list -> string -> string -> string -> bool -> item list **)

let obj_copy ss s a b decl =
  map (fun ft ->
    if decl
    then IVar ((snd ft), (dot a (fst ft)), (XVar (dot b (fst ft))))
    else ISet ((dot a (fst ft)), (XVar (dot b (fst ft))))) (sleaves ss s)

(** val sinits : int -> sdecl list -> string -> (string * sx) list **)

let rec sinits fuel ss s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> [])
    (fun fu ->
    match find_struct ss s with
    | Some d ->
      flat_map (fun fd ->
        match fd with
        | FScalar (_, f, e) -> (f, e) :: []
        | FStruct (s', f) ->
          map (fun p -> ((dot f (fst p)), (snd p))) (sinits fu ss s')
        | _ -> []) d.sd_fields
    | None -> [])
    fuel

(** val ptr_names : sdecl list -> ety -> string -> string list **)

let ptr_names ss t p =
  match t with
  | TyStruct _ -> map (fun pl -> arrow p (fst pl)) (lvs ss t)
  | _ -> p :: []

(** val is_num_t : ety -> bool **)

let is_num_t = function
| TyStruct _ -> false
| TyBool -> false
| TyF32 -> false
| TyF64 -> false
| _ -> true

(** val small_t : ety -> bool **)

let small_t = function
| TyI8 -> true
| TyU8 -> true
| TyI16 -> true
| TyU16 -> true
| _ -> false

(** val text_len_t : ety -> bool **)

let text_len_t = function
| TyU32 -> true
| TyU8 -> true
| TyU16 -> true
| _ -> false

(** val is_flt_t : ety -> bool **)

let is_flt_t = function
| TyF32 -> true
| TyF64 -> true
| _ -> false

(** val is_arith_t : ety -> bool **)

let is_arith_t t =
  (||) (is_num_t t) (is_flt_t t)

(** val f32_t : ety -> bool **)

let f32_t = function
| TyF32 -> true
| _ -> false

(** val t_bits : ety -> Zbig.t **)

let t_bits = function
| TyI64 ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    Zbig.one))))))
| TyU64 ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    Zbig.one))))))
| _ ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) Zbig.one)))))

(** val unsig_t : ety -> bool **)

let unsig_t = function
| TyU32 -> true
| TyU64 -> true
| _ -> false

(** val wide_t : ety -> bool **)

let wide_t = function
| TyI64 -> true
| TyU64 -> true
| _ -> false

(** val prom_t : ety -> ety **)

let prom_t t = match t with
| TyChar -> TyInt
| TyBool -> TyInt
| TyI8 -> TyInt
| TyU8 -> TyInt
| TyI16 -> TyInt
| TyU16 -> TyInt
| _ -> t

(** val common_t : ety -> ety -> ety **)

let common_t a0 b0 =
  let a = prom_t a0 in
  let b = prom_t b0 in
  if (||) (ety_eqb a TyF64) (ety_eqb b TyF64)
  then TyF64
  else if (||) (ety_eqb a TyF32) (ety_eqb b TyF32)
       then TyF32
       else if ety_eqb a b
            then a
            else if unsig_t a
                 then if unsig_t b
                      then if wide_t a then a else b
                      else if (&&) (wide_t b) (negb (wide_t a)) then b else a
                 else if unsig_t b
                      then if (&&) (wide_t a) (negb (wide_t b)) then a else b
                      else if wide_t a then a else b

(** val widens_t : ety -> ety -> bool **)

let widens_t f t =
  match f with
  | TyInt ->
    (match t with
     | TyInt -> true
     | TyI64 -> true
     | TyF32 -> true
     | TyF64 -> true
     | _ -> false)
  | TyChar -> (match t with
               | TyChar -> true
               | _ -> false)
  | TyStruct _ -> false
  | TyU32 ->
    (match t with
     | TyU32 -> true
     | TyI64 -> true
     | TyU64 -> true
     | TyF32 -> true
     | TyF64 -> true
     | _ -> false)
  | TyI64 ->
    (match t with
     | TyI64 -> true
     | TyF32 -> true
     | TyF64 -> true
     | _ -> false)
  | TyU64 ->
    (match t with
     | TyU64 -> true
     | TyF32 -> true
     | TyF64 -> true
     | _ -> false)
  | TyBool -> (match t with
               | TyBool -> true
               | _ -> false)
  | TyF32 -> (match t with
              | TyF32 -> true
              | TyF64 -> true
              | _ -> false)
  | TyF64 -> (match t with
              | TyF64 -> true
              | _ -> false)
  | TyI8 ->
    (match t with
     | TyInt -> true
     | TyI64 -> true
     | TyF32 -> true
     | TyF64 -> true
     | TyI8 -> true
     | TyI16 -> true
     | _ -> false)
  | TyU8 ->
    (match t with
     | TyChar -> false
     | TyStruct _ -> false
     | TyBool -> false
     | TyI8 -> false
     | _ -> true)
  | TyI16 ->
    (match t with
     | TyInt -> true
     | TyI64 -> true
     | TyF32 -> true
     | TyF64 -> true
     | TyI16 -> true
     | _ -> false)
  | TyU16 ->
    (match t with
     | TyChar -> false
     | TyStruct _ -> false
     | TyBool -> false
     | TyI8 -> false
     | TyU8 -> false
     | TyI16 -> false
     | _ -> true)

(** val t_lo : ety -> Zbig.t **)

let t_lo = function
| TyInt ->
  Zbig.neg ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) Zbig.one)))))))))))))))))))))))))))))))
| TyI64 ->
  Zbig.neg ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1)
    Zbig.one)))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))
| TyI8 ->
  Zbig.neg ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) Zbig.one)))))))
| TyI16 ->
  Zbig.neg ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) Zbig.one)))))))))))))))
| _ -> Zbig.zero

(** val t_mod : ety -> Zbig.t **)

let t_mod = function
| TyChar ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    Zbig.one))))))))
| TyI64 ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    Zbig.one))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))
| TyU64 ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    Zbig.one))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))
| TyBool -> ((fun p -> Zbig.shift_left p 1) Zbig.one)
| TyI8 ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    Zbig.one))))))))
| TyU8 ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    Zbig.one))))))))
| TyI16 ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    Zbig.one))))))))))))))))
| TyU16 ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    Zbig.one))))))))))))))))
| _ ->
  ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
    Zbig.one))))))))))))))))))))))))))))))))

(** val in_t : ety -> Zbig.t -> bool **)

let in_t t z0 =
  (&&) (Z.leb (t_lo t) z0) (Z.ltb z0 (Z.add (t_lo t) (t_mod t)))

(** val lit_ok : ety -> Zbig.t -> bool **)

let lit_ok t z0 =
  match t with
  | TyU32 -> in_t t z0
  | TyI64 ->
    Z.leb (Z.abs z0) ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      ((fun p -> Zbig.succ (Zbig.shift_left p 1))
      Zbig.one))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))
  | TyU64 -> in_t t z0
  | _ -> false

(** val lit_val : sx -> Zbig.t option **)

let lit_val = function
| XNum z0 -> Some z0
| XNumT (_, z0) -> Some z0
| _ -> None

(** val opnd_ok : ety -> sx -> ety -> bool **)

let opnd_ok t e c =
  (||) (widens_t (prom_t t) c)
    (match lit_val e with
     | Some z0 -> in_t c z0
     | None -> false)

(** val small_widens : ety -> ety -> bool **)

let small_widens f t =
  (&&) (small_t f) (widens_t f t)

(** val conv_ok : ety -> sx -> ety -> bool **)

let conv_ok te e t = match t with
| TyChar -> ety_eqb te TyChar
| TyBool -> ety_eqb te TyBool
| TyF32 -> (&&) (is_arith_t te) (widens_t (prom_t te) t)
| TyF64 -> (&&) (is_arith_t te) (widens_t (prom_t te) t)
| _ ->
  (&&) ((&&) (is_num_t t) (is_num_t te))
    ((||) (opnd_ok te e t) (small_widens te t))

(** val is_digit : char -> bool **)

let is_digit c =
  let n0 = nat_of_ascii c in
  (&&)
    ((<=) (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      0)))))))))))))))))))))))))))))))))))))))))))))))) n0)
    ((<=) n0 (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
      (Stdlib.Int.succ (Stdlib.Int.succ
      0))))))))))))))))))))))))))))))))))))))))))))))))))))))))))

(** val all_digits : string -> bool **)

let rec all_digits s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> true)
    (fun c r -> (&&) (is_digit c) (all_digits r))
    s

(** val nonempty : string -> bool **)

let nonempty s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> false)
    (fun _ _ -> true)
    s

(** val split_at : char -> string -> string * string option **)

let rec split_at c s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> ("", None))
    (fun d r ->
    if (=) c d
    then ("", (Some r))
    else let (a, b) = split_at c r in
         (((* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

         (d, a)), b))
    s

(** val unsigned_flit : string -> bool **)

let unsigned_flit s =
  let (mant, ex0) = split_at 'e' s in
  let (ip, fp) = split_at '.' mant in
  (&&)
    ((&&) ((&&) (nonempty ip) (all_digits ip))
      (match fp with
       | Some f -> (&&) (nonempty f) (all_digits f)
       | None -> false))
    (match ex0 with
     | Some r ->
       ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

          (fun _ -> (&&) (nonempty r) (all_digits r))
          (fun a r0 ->
          (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
            (fun b b0 b1 b2 b3 b4 b5 b6 ->
            if b
            then if b0
                 then if b1
                      then (&&) (nonempty r) (all_digits r)
                      else if b2
                           then if b3
                                then (&&) (nonempty r) (all_digits r)
                                else if b4
                                     then if b5
                                          then (&&) (nonempty r)
                                                 (all_digits r)
                                          else if b6
                                               then (&&) (nonempty r)
                                                      (all_digits r)
                                               else (&&) (nonempty r0)
                                                      (all_digits r0)
                                     else (&&) (nonempty r) (all_digits r)
                           else (&&) (nonempty r) (all_digits r)
                 else if b1
                      then if b2
                           then if b3
                                then (&&) (nonempty r) (all_digits r)
                                else if b4
                                     then if b5
                                          then (&&) (nonempty r)
                                                 (all_digits r)
                                          else if b6
                                               then (&&) (nonempty r)
                                                      (all_digits r)
                                               else (&&) (nonempty r0)
                                                      (all_digits r0)
                                     else (&&) (nonempty r) (all_digits r)
                           else (&&) (nonempty r) (all_digits r)
                      else (&&) (nonempty r) (all_digits r)
            else (&&) (nonempty r) (all_digits r))
            a)
          r)
     | None -> true)

(** val flit_ok : string -> bool **)

let flit_ok s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> unsigned_flit s)
    (fun a r ->
    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
      (fun b b0 b1 b2 b3 b4 b5 b6 ->
      if b
      then if b0
           then unsigned_flit s
           else if b1
                then if b2
                     then if b3
                          then unsigned_flit s
                          else if b4
                               then if b5
                                    then unsigned_flit s
                                    else if b6
                                         then unsigned_flit s
                                         else unsigned_flit r
                               else unsigned_flit s
                     else unsigned_flit s
                else unsigned_flit s
      else unsigned_flit s)
      a)
    s

(** val z_of_digits : Zbig.t -> string -> Zbig.t **)

let rec z_of_digits acc s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> acc)
    (fun c r ->
    z_of_digits
      (Z.add
        (Z.mul acc ((fun p -> Zbig.shift_left p 1)
          ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.shift_left p 1) Zbig.one))))
        (Z.of_nat
          (sub (nat_of_ascii c) (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ
            0))))))))))))))))))))))))))))))))))))))))))))))))))) r)
    s

(** val int_of_flit : string -> Zbig.t option **)

let int_of_flit s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ ->
    let sg = Zbig.one in
    let (ip, fp) = split_at '.' s in
    (match fp with
     | Some f ->
       if (&&) ((&&) ((&&) (nonempty ip) (all_digits ip)) (all_digits f))
            (forallb (fun c ->
              (=) (nat_of_ascii c) (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ
                0)))))))))))))))))))))))))))))))))))))))))))))))))
              ((fun s -> List.init (String.length s) (fun i -> s.[i])) f))
       then Some (Z.mul sg (z_of_digits Zbig.zero ip))
       else None
     | None -> None))
    (fun a r ->
    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
      (fun b b0 b1 b2 b3 b4 b5 b6 ->
      if b
      then if b0
           then let sg = Zbig.one in
                let (ip, fp) = split_at '.' s in
                (match fp with
                 | Some f ->
                   if (&&)
                        ((&&) ((&&) (nonempty ip) (all_digits ip))
                          (all_digits f))
                        (forallb (fun c ->
                          (=) (nat_of_ascii c) (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ (Stdlib.Int.succ
                            (Stdlib.Int.succ
                            0)))))))))))))))))))))))))))))))))))))))))))))))))
                          ((fun s -> List.init (String.length s) (fun i -> s.[i]))
                            f))
                   then Some (Z.mul sg (z_of_digits Zbig.zero ip))
                   else None
                 | None -> None)
           else if b1
                then if b2
                     then if b3
                          then let sg = Zbig.one in
                               let (ip, fp) = split_at '.' s in
                               (match fp with
                                | Some f ->
                                  if (&&)
                                       ((&&)
                                         ((&&) (nonempty ip) (all_digits ip))
                                         (all_digits f))
                                       (forallb (fun c ->
                                         (=) (nat_of_ascii c)
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           (Stdlib.Int.succ (Stdlib.Int.succ
                                           0)))))))))))))))))))))))))))))))))))))))))))))))))
                                         ((fun s -> List.init (String.length s) (fun i -> s.[i]))
                                           f))
                                  then Some
                                         (Z.mul sg (z_of_digits Zbig.zero ip))
                                  else None
                                | None -> None)
                          else if b4
                               then if b5
                                    then let sg = Zbig.one in
                                         let (ip, fp) = split_at '.' s in
                                         (match fp with
                                          | Some f ->
                                            if (&&)
                                                 ((&&)
                                                   ((&&) (nonempty ip)
                                                     (all_digits ip))
                                                   (all_digits f))
                                                 (forallb (fun c ->
                                                   (=) (nat_of_ascii c)
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     (Stdlib.Int.succ
                                                     0)))))))))))))))))))))))))))))))))))))))))))))))))
                                                   ((fun s -> List.init (String.length s) (fun i -> s.[i]))
                                                     f))
                                            then Some
                                                   (Z.mul sg
                                                     (z_of_digits Zbig.zero
                                                       ip))
                                            else None
                                          | None -> None)
                                    else if b6
                                         then let sg = Zbig.one in
                                              let (ip, fp) = split_at '.' s in
                                              (match fp with
                                               | Some f ->
                                                 if (&&)
                                                      ((&&)
                                                        ((&&) (nonempty ip)
                                                          (all_digits ip))
                                                        (all_digits f))
                                                      (forallb (fun c ->
                                                        (=) (nat_of_ascii c)
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          0)))))))))))))))))))))))))))))))))))))))))))))))))
                                                        ((fun s -> List.init (String.length s) (fun i -> s.[i]))
                                                          f))
                                                 then Some
                                                        (Z.mul sg
                                                          (z_of_digits
                                                            Zbig.zero ip))
                                                 else None
                                               | None -> None)
                                         else let sg = Zbig.neg Zbig.one in
                                              let (ip, fp) = split_at '.' r in
                                              (match fp with
                                               | Some f ->
                                                 if (&&)
                                                      ((&&)
                                                        ((&&) (nonempty ip)
                                                          (all_digits ip))
                                                        (all_digits f))
                                                      (forallb (fun c ->
                                                        (=) (nat_of_ascii c)
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          (Stdlib.Int.succ
                                                          0)))))))))))))))))))))))))))))))))))))))))))))))))
                                                        ((fun s -> List.init (String.length s) (fun i -> s.[i]))
                                                          f))
                                                 then Some
                                                        (Z.mul sg
                                                          (z_of_digits
                                                            Zbig.zero ip))
                                                 else None
                                               | None -> None)
                               else let sg = Zbig.one in
                                    let (ip, fp) = split_at '.' s in
                                    (match fp with
                                     | Some f ->
                                       if (&&)
                                            ((&&)
                                              ((&&) (nonempty ip)
                                                (all_digits ip))
                                              (all_digits f))
                                            (forallb (fun c ->
                                              (=) (nat_of_ascii c)
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                (Stdlib.Int.succ
                                                0)))))))))))))))))))))))))))))))))))))))))))))))))
                                              ((fun s -> List.init (String.length s) (fun i -> s.[i]))
                                                f))
                                       then Some
                                              (Z.mul sg
                                                (z_of_digits Zbig.zero ip))
                                       else None
                                     | None -> None)
                     else let sg = Zbig.one in
                          let (ip, fp) = split_at '.' s in
                          (match fp with
                           | Some f ->
                             if (&&)
                                  ((&&) ((&&) (nonempty ip) (all_digits ip))
                                    (all_digits f))
                                  (forallb (fun c ->
                                    (=) (nat_of_ascii c) (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ (Stdlib.Int.succ
                                      (Stdlib.Int.succ
                                      0)))))))))))))))))))))))))))))))))))))))))))))))))
                                    ((fun s -> List.init (String.length s) (fun i -> s.[i]))
                                      f))
                             then Some (Z.mul sg (z_of_digits Zbig.zero ip))
                             else None
                           | None -> None)
                else let sg = Zbig.one in
                     let (ip, fp) = split_at '.' s in
                     (match fp with
                      | Some f ->
                        if (&&)
                             ((&&) ((&&) (nonempty ip) (all_digits ip))
                               (all_digits f))
                             (forallb (fun c ->
                               (=) (nat_of_ascii c) (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ (Stdlib.Int.succ
                                 (Stdlib.Int.succ
                                 0)))))))))))))))))))))))))))))))))))))))))))))))))
                               ((fun s -> List.init (String.length s) (fun i -> s.[i]))
                                 f))
                        then Some (Z.mul sg (z_of_digits Zbig.zero ip))
                        else None
                      | None -> None)
      else let sg = Zbig.one in
           let (ip, fp) = split_at '.' s in
           (match fp with
            | Some f ->
              if (&&)
                   ((&&) ((&&) (nonempty ip) (all_digits ip)) (all_digits f))
                   (forallb (fun c ->
                     (=) (nat_of_ascii c) (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                       (Stdlib.Int.succ
                       0)))))))))))))))))))))))))))))))))))))))))))))))))
                     ((fun s -> List.init (String.length s) (fun i -> s.[i]))
                       f))
              then Some (Z.mul sg (z_of_digits Zbig.zero ip))
              else None
            | None -> None))
      a)
    s

(** val rnorm : ety -> var -> stmt list **)

let rnorm t v =
  match t with
  | TyInt -> []
  | TyChar -> []
  | TyStruct _ -> []
  | TyBool -> (SAssign (v, (ENot (ENot (EVar v))))) :: []
  | TyF32 -> []
  | TyF64 -> []
  | _ -> (SAssign (v, (EMod ((t_lo t), (t_mod t), (EVar v))))) :: []

(** val rn_sx : (string -> string) -> sx -> sx **)

let rec rn_sx r = function
| XVar x -> XVar (r x)
| XLt (a, b) -> XLt ((rn_sx r a), (rn_sx r b))
| XLe (a, b) -> XLe ((rn_sx r a), (rn_sx r b))
| XGt (a, b) -> XGt ((rn_sx r a), (rn_sx r b))
| XGe (a, b) -> XGe ((rn_sx r a), (rn_sx r b))
| XEq (a, b) -> XEq ((rn_sx r a), (rn_sx r b))
| XNe (a, b) -> XNe ((rn_sx r a), (rn_sx r b))
| XAnd (a, b) -> XAnd ((rn_sx r a), (rn_sx r b))
| XNot a -> XNot (rn_sx r a)
| XLtSize (a, b) -> XLtSize ((rn_sx r a), (r b))
| XDeref p -> XDeref (r p)
| XIndex (b, i) -> XIndex ((r b), (rn_sx r i))
| XArith (o, a, b) -> XArith (o, (rn_sx r a), (rn_sx r b))
| XArrow (p, f) -> XArrow ((r p), f)
| XIndexF (b, i, f) -> XIndexF ((r b), (rn_sx r i), f)
| XNotNull p -> XNotNull (r p)
| XDiv (m, a, b) -> XDiv (m, (rn_sx r a), (rn_sx r b))
| XFits (o, a, b) -> XFits (o, (rn_sx r a), (rn_sx r b))
| XPtrOf p -> XPtrOf (r p)
| XSizeof s -> XSizeof (r s)
| XLtSizeof (a, s) -> XLtSizeof ((rn_sx r a), (r s))
| XOr (a, b) -> XOr ((rn_sx r a), (rn_sx r b))
| XCall (site, g, args) -> XCall (site, g, (map (rn_sx r) args))
| XGet e0 -> XGet (rn_sx r e0)
| XCast (t, a) -> XCast (t, (rn_sx r a))
| XSize b -> XSize (r b)
| XBit (o, a, b) -> XBit (o, (rn_sx r a), (rn_sx r b))
| XUn (n0, a) -> XUn (n0, (rn_sx r a))
| XIdxOf (o, p) -> XIdxOf ((r o), (r p))
| XSDeref p -> XSDeref (r p)
| XAlive p -> XAlive (r p)
| XPAt (tr, o, i) -> XPAt (tr, (r o), (rn_sx r i))
| XEmpty o -> XEmpty (r o)
| XCond (t, c, a, b) -> XCond (t, (rn_sx r c), (rn_sx r a), (rn_sx r b))
| x -> x

(** val rn_arg : (string -> string) -> arg -> arg **)

let rn_arg r = function
| AExp e -> AExp (rn_sx r e)
| AName x -> AName (r x)
| ANull -> ANull

(** val rn_dst : (string -> string) -> cdst -> cdst **)

let rn_dst r d = match d with
| DVar (t, v) -> DVar (t, (r v))
| DAuto v -> DAuto (r v)
| DSet v -> DSet (r v)
| DPtr (t, v) -> DPtr (t, (r v))
| DPtrSet (t, v) -> DPtrSet (t, (r v))
| DObj (st, v) -> DObj (st, (r v))
| DObjSet (st, v) -> DObjSet (st, (r v))
| _ -> d

(** val rn_leaf : (string -> string) -> item -> item **)

let rn_leaf r it = match it with
| IScope o -> IScope (r o)
| IScratch o -> IScratch (r o)
| IBuf (t, o) -> IBuf (t, (r o))
| IVar (t, x, e) -> IVar (t, (r x), (rn_sx r e))
| ISet (x, e) -> ISet ((r x), (rn_sx r e))
| IRead x -> IRead (r x)
| IArith (op, x, a, b) -> IArith (op, (r x), (rn_sx r a), (rn_sx r b))
| IPtrNull (t, p) -> IPtrNull (t, (r p))
| IPtrMake (t, p, o, es) -> IPtrMake (t, (r p), (r o), (map (rn_sx r) es))
| IPush (o, es) -> IPush ((r o), (map (rn_sx r) es))
| IPtrAddr (t, p, o, i) -> IPtrAddr (t, (r p), (r o), (rn_sx r i))
| IPtrCopy (t, p, q) -> IPtrCopy (t, (r p), (r q))
| IPtrSet (t, p, q) -> IPtrSet (t, (r p), (r q))
| IPtrSetNull (t, p) -> IPtrSetNull (t, (r p))
| IStore (p, e) -> IStore ((r p), (rn_sx r e))
| IWrite (o, i, e) -> IWrite ((r o), (rn_sx r i), (rn_sx r e))
| ITrunc (o, n0) -> ITrunc ((r o), (rn_sx r n0))
| IClear o -> IClear (r o)
| IArrowSet (p, f, e) -> IArrowSet ((r p), f, (rn_sx r e))
| IWriteF (o, i, f, e) -> IWriteF ((r o), (rn_sx r i), f, (rn_sx r e))
| IPtrField (t, q, p, f) -> IPtrField (t, (r q), (r p), f)
| IPtrAddrF (t, q, o, i, f) -> IPtrAddrF (t, (r q), (r o), (rn_sx r i), f)
| ILit (x, s) -> ILit ((r x), s)
| IArr (t, x, n0, es) -> IArr (t, (r x), n0, (map (rn_sx r) es))
| IPtrLoad (t, d, q, src) -> IPtrLoad (t, d, (r q), (rn_sx r src))
| IIsland (k, ds, os) -> IIsland (k, (map r ds), (map r os))
| IRecur (rt, vals, dst) ->
  IRecur (rt,
    (map (fun v -> (((r (fst (fst v))), (snd (fst v))), (rn_sx r (snd v))))
      vals), (r dst))
| IPool (t, o) -> IPool (t, (r o))
| IPoolMake (t, p, o, es) -> IPoolMake (t, (r p), (r o), (map (rn_sx r) es))
| IFree (o, a) ->
  IFree ((r o),
    (match a with
     | AExp e -> AExp (rn_sx r e)
     | AName p -> AName (r p)
     | ANull -> a))
| ICheck c -> ICheck (rn_sx r c)
| _ -> it

(** val vtmp : int -> string **)

let vtmp site =
  (^) "$v" (string_of_nat site)

(** val hoist_sx : sx -> item list * sx **)

let rec hoist_sx e =
  let bin = fun k a b ->
    let (p1, a') = hoist_sx a in
    let (p2, b') = hoist_sx b in ((app p1 p2), (k a' b'))
  in
  let un = fun k a -> let (p, a') = hoist_sx a in (p, (k a')) in
  (match e with
   | XLt (a, b) -> bin (fun x x0 -> XLt (x, x0)) a b
   | XLe (a, b) -> bin (fun x x0 -> XLe (x, x0)) a b
   | XGt (a, b) -> bin (fun x x0 -> XGt (x, x0)) a b
   | XGe (a, b) -> bin (fun x x0 -> XGe (x, x0)) a b
   | XEq (a, b) -> bin (fun x x0 -> XEq (x, x0)) a b
   | XNe (a, b) -> bin (fun x x0 -> XNe (x, x0)) a b
   | XAnd (a, b) -> bin (fun x x0 -> XAnd (x, x0)) a b
   | XNot a -> un (fun x -> XNot x) a
   | XLtSize (a, b) -> un (fun a' -> XLtSize (a', b)) a
   | XIndex (b, i) -> un (fun x -> XIndex (b, x)) i
   | XArith (o, a, b) -> bin (fun x x0 -> XArith (o, x, x0)) a b
   | XIndexF (b, i, f) -> un (fun i' -> XIndexF (b, i', f)) i
   | XDiv (m, a, b) -> bin (fun x x0 -> XDiv (m, x, x0)) a b
   | XFits (o, a, b) -> bin (fun x x0 -> XFits (o, x, x0)) a b
   | XLtSizeof (a, s) -> un (fun a' -> XLtSizeof (a', s)) a
   | XOr (a, b) -> bin (fun x x0 -> XOr (x, x0)) a b
   | XCall (site, g, args) ->
     let hl =
       let rec hl = function
       | [] -> ([], [])
       | x :: r ->
         let (p1, x') = hoist_sx x in
         let (p2, r') = hl r in ((app p1 p2), (x' :: r'))
       in hl
     in
     let (p, args') = hl args in
     if (=) g "$list"
     then (p, (XCall (site, g, args')))
     else ((app p ((ICall (site, (CFree g), (DAuto (vtmp site)),
             (map (fun x -> AExp x) args'))) :: [])), (XVar (vtmp site)))
   | XGet a -> un (fun x -> XGet x) a
   | XCast (t, a) -> un (fun x -> XCast (t, x)) a
   | XBit (o, a, b) -> bin (fun x x0 -> XBit (o, x, x0)) a b
   | XUn (n0, a) -> un (fun x -> XUn (n0, x)) a
   | _ -> ([], e))

(** val hoist_list : sx list -> item list * sx list **)

let rec hoist_list = function
| [] -> ([], [])
| x :: r ->
  let (p1, x') = hoist_sx x in
  let (p2, r') = hoist_list r in ((app p1 p2), (x' :: r'))

(** val hoist_arg : arg -> item list * arg **)

let hoist_arg a = match a with
| AExp e -> let (p, e') = hoist_sx e in (p, (AExp e'))
| _ -> ([], a)

(** val hoist_args : arg list -> item list * arg list **)

let rec hoist_args = function
| [] -> ([], [])
| x :: r ->
  let (p1, x') = hoist_arg x in
  let (p2, r') = hoist_args r in ((app p1 p2), (x' :: r'))

(** val hoist_item : item -> item list **)

let rec hoist_item x =
  let hoist_items0 =
    let rec hoist_items0 = function
    | [] -> []
    | y :: r -> app (hoist_item y) (hoist_items0 r)
    in hoist_items0
  in
  (match x with
   | IVar (t, v, e) ->
     let (p, e') = hoist_sx e in app p ((IVar (t, v, e')) :: [])
   | ISet (v, e) -> let (p, e') = hoist_sx e in app p ((ISet (v, e')) :: [])
   | IArith (o, v, a, c) ->
     let (p, a') = hoist_sx a in
     let (q, c') = hoist_sx c in app (app p q) ((IArith (o, v, a', c')) :: [])
   | IPtrMake (t, pv, o, es) ->
     let (p, es') = hoist_list es in app p ((IPtrMake (t, pv, o, es')) :: [])
   | IPush (o, es) ->
     let (p, es') = hoist_list es in app p ((IPush (o, es')) :: [])
   | IPtrAddr (t, pv, o, i) ->
     let (p, i') = hoist_sx i in app p ((IPtrAddr (t, pv, o, i')) :: [])
   | IStore (pv, e) ->
     let (p, e') = hoist_sx e in app p ((IStore (pv, e')) :: [])
   | IWrite (o, i, e) ->
     let (p, i') = hoist_sx i in
     let (q, e') = hoist_sx e in app (app p q) ((IWrite (o, i', e')) :: [])
   | ITrunc (o, n0) ->
     let (p, n') = hoist_sx n0 in app p ((ITrunc (o, n')) :: [])
   | IIf (c, t, f) ->
     let (p, c') = hoist_sx c in
     app p ((IIf (c', (hoist_items0 t), (hoist_items0 f))) :: [])
   | IFor (k, n0, po, bd) -> (IFor (k, n0, po, (hoist_items0 bd))) :: []
   | IWhile (c, bd) -> (IWhile (c, (hoist_items0 bd))) :: []
   | IArrowSet (pv, f, e) ->
     let (p, e') = hoist_sx e in app p ((IArrowSet (pv, f, e')) :: [])
   | IWriteF (o, i, f, e) ->
     let (p, i') = hoist_sx i in
     let (q, e') = hoist_sx e in
     app (app p q) ((IWriteF (o, i', f, e')) :: [])
   | IPtrAddrF (t, q, o, i, f) ->
     let (p, i') = hoist_sx i in app p ((IPtrAddrF (t, q, o, i', f)) :: [])
   | ILocal (st, v, args) ->
     let (p, args') = hoist_args args in app p ((ILocal (st, v, args')) :: [])
   | ICall (site, c, d, args) ->
     let (p, args') = hoist_args args in
     app p ((ICall (site, c, d, args')) :: [])
   | IDivCk (m, v, a, bn) ->
     let (p, a') = hoist_sx a in app p ((IDivCk (m, v, a', bn)) :: [])
   | IPtrLoad (t, d, q, src) ->
     let (p, src') = hoist_sx src in app p ((IPtrLoad (t, d, q, src')) :: [])
   | IRecur (rt, vals, dst) ->
     let (p, es') = hoist_list (map snd vals) in
     app p ((IRecur (rt,
       (map (fun ve -> (((fst (fst ve)), (snd (fst ve))), (snd ve)))
         (combine (map fst vals) es')), dst)) :: [])
   | IRet a ->
     (match a with
      | AExp e -> let (p, e') = hoist_sx e in app p ((IRet (AExp e')) :: [])
      | _ -> x :: [])
   | IPoolMake (t, pv, o, es) ->
     let (p, es') = hoist_list es in app p ((IPoolMake (t, pv, o, es')) :: [])
   | IFree (o, a) ->
     (match a with
      | AExp e ->
        let (p, es') = hoist_list (e :: []) in
        app p ((IFree (o, (AExp (hd e es')))) :: [])
      | _ -> x :: [])
   | IRecPush (o, ks, k, es) ->
     let (p, es') = hoist_list es in app p ((IRecPush (o, ks, k, es')) :: [])
   | _ -> x :: [])

(** val hoist_items : item list -> item list **)

let hoist_items b =
  flat_map hoist_item b

(** val sx_calls : sx -> bool **)

let rec sx_calls = function
| XLt (a, b) -> (||) (sx_calls a) (sx_calls b)
| XLe (a, b) -> (||) (sx_calls a) (sx_calls b)
| XGt (a, b) -> (||) (sx_calls a) (sx_calls b)
| XGe (a, b) -> (||) (sx_calls a) (sx_calls b)
| XEq (a, b) -> (||) (sx_calls a) (sx_calls b)
| XNe (a, b) -> (||) (sx_calls a) (sx_calls b)
| XAnd (a, b) -> (||) (sx_calls a) (sx_calls b)
| XNot a -> sx_calls a
| XLtSize (a, _) -> sx_calls a
| XIndex (_, a) -> sx_calls a
| XArith (_, a, b) -> (||) (sx_calls a) (sx_calls b)
| XIndexF (_, a, _) -> sx_calls a
| XDiv (_, a, b) -> (||) (sx_calls a) (sx_calls b)
| XFits (_, a, b) -> (||) (sx_calls a) (sx_calls b)
| XLtSizeof (a, _) -> sx_calls a
| XOr (a, b) -> (||) (sx_calls a) (sx_calls b)
| XCall (_, g, args) ->
  if (||) ((=) g "$list") ((=) g "$recat")
  then existsb sx_calls args
  else true
| XGet a -> sx_calls a
| XCast (_, a) -> sx_calls a
| XBit (_, a, b) -> (||) (sx_calls a) (sx_calls b)
| XUn (_, a) -> sx_calls a
| XCond (_, c, a, b) -> (||) ((||) (sx_calls c) (sx_calls a)) (sx_calls b)
| _ -> false

(** val may_jump : item -> bool **)

let rec may_jump x =
  let any =
    let rec any = function
    | [] -> false
    | y :: r -> (||) (may_jump y) (any r)
    in any
  in
  (match x with
   | IIf (_, t, f) -> (||) (any t) (any f)
   | IBreak -> true
   | IContinue -> true
   | _ -> false)

(** val block_jumps : item list -> bool **)

let block_jumps b =
  existsb may_jump b

(** val has_ret : item -> bool **)

let rec has_ret x =
  let any =
    let rec any = function
    | [] -> false
    | y :: r -> (||) (has_ret y) (any r)
    in any
  in
  (match x with
   | IIf (_, t, f) -> (||) (any t) (any f)
   | IFor (_, _, _, b) -> any b
   | IWhile (_, b) -> any b
   | IRet _ -> true
   | _ -> false)

(** val block_rets : item list -> bool **)

let block_rets b =
  existsb has_ret b

(** val rename_with : (string * string) list -> string -> string -> string **)

let rename_with binds pfx n0 =
  match find (fun b ->
          (||)
            ((||) ((=) n0 (fst b))
              ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
                ((^) (fst b) ".") n0))
            ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
              ((^) (fst b) "->") n0)) binds with
  | Some p ->
    let (x, a) = p in
    (^) a (substring (length0 x) (sub (length0 n0) (length0 x)) n0)
  | None -> (^) pfx n0

(** val bind_args :
    sdecl list -> string -> param list -> arg list -> (item
    list * (string * string) list) option **)

let rec bind_args ss pfx ps args =
  match ps with
  | [] -> (match args with
           | [] -> Some ([], [])
           | _ :: _ -> None)
  | p :: ps' ->
    (match args with
     | [] -> None
     | a :: args' ->
       (match bind_args ss pfx ps' args' with
        | Some p0 ->
          let (pre, bs) = p0 in
          (match p with
           | PVal (t, x) ->
             (match a with
              | AExp e -> Some (((IVar (t, ((^) pfx x), e)) :: pre), bs)
              | _ -> None)
           | PRef (_, x) ->
             (match a with
              | AName y -> Some (pre, ((x, y) :: bs))
              | _ -> None)
           | PPtr (t, x) ->
             (match a with
              | AExp _ -> None
              | AName q -> Some (((IPtrCopy (t, ((^) pfx x), q)) :: pre), bs)
              | ANull -> Some (((IPtrNull (t, ((^) pfx x))) :: pre), bs))
           | PBuf (_, x) ->
             (match a with
              | AName y -> Some (pre, ((x, y) :: bs))
              | _ -> None)
           | PStruct (_, x) ->
             (match a with
              | AName y -> Some (pre, ((x, y) :: bs))
              | _ -> None)
           | PObjV (s, x) ->
             (match a with
              | AName y ->
                Some ((app (obj_copy ss s ((^) pfx x) y true) pre), bs)
              | _ -> None)
           | PFn (_, _, _) -> None
           | PPool (_, x) ->
             (match a with
              | AName y -> Some (pre, ((x, y) :: bs))
              | _ -> None))
        | None -> None))

(** val ret_items : sdecl list -> fn -> item list **)

let ret_items ss h =
  match h.fn_kind with
  | FVal t ->
    (match h.fn_ret with
     | AExp e -> (IVar (t, "$ret", e)) :: []
     | _ -> [])
  | FPtrT t ->
    (match h.fn_ret with
     | AExp _ -> []
     | AName p -> (IPtrCopy (t, "$ret", p)) :: []
     | ANull -> (IPtrNull (t, "$ret")) :: [])
  | FObj s ->
    (match h.fn_ret with
     | AName x -> obj_copy ss s "$ret" x true
     | _ -> [])
  | _ -> []

(** val zero_of : ety -> sx **)

let zero_of = function
| TyBool -> XBool false
| TyF32 -> XFlt (true, "0.0")
| TyF64 -> XFlt (false, "0.0")
| _ -> XNum Zbig.zero

(** val ret_pre : sdecl list -> fn -> item list **)

let ret_pre ss h =
  (IVar (TyInt, "$done", (XNum
    Zbig.zero))) :: (match h.fn_kind with
                     | FVal t -> (IVar (t, "$ret", (zero_of t))) :: []
                     | FPtrT t -> (IPtrNull (t, "$ret")) :: []
                     | FObj s ->
                       map (fun ft -> IVar ((snd ft), (dot "$ret" (fst ft)),
                         (zero_of (snd ft)))) (sleaves ss s)
                     | _ -> [])

(** val ret_post : sdecl list -> fn -> item list **)

let ret_post ss h =
  match h.fn_kind with
  | FVal _ ->
    (match h.fn_ret with
     | AExp e ->
       (IIf ((XNot (XVar "$done")), ((ISet ("$ret", e)) :: []), [])) :: []
     | _ -> [])
  | FPtrT t ->
    (match h.fn_ret with
     | AExp _ -> []
     | AName p ->
       (IIf ((XNot (XVar "$done")), ((IPtrSet (t, "$ret", p)) :: []),
         [])) :: []
     | ANull ->
       (IIf ((XNot (XVar "$done")), ((IPtrSetNull (t, "$ret")) :: []),
         [])) :: [])
  | FObj s ->
    (match h.fn_ret with
     | AName x ->
       (IIf ((XNot (XVar "$done")), (obj_copy ss s "$ret" x false), [])) :: []
     | _ -> [])
  | _ -> []

(** val body_items : sdecl list -> fn -> item list **)

let body_items ss h =
  if block_rets h.fn_body
  then app (ret_pre ss h) (app h.fn_body (ret_post ss h))
  else app h.fn_body (ret_items ss h)

(** val dst_items : sdecl list -> ety -> cdst -> string -> item list **)

let dst_items ss rt d rv =
  match d with
  | DVar (t, x) -> (IVar (t, x, (XVar rv))) :: []
  | DAuto x -> (IVar (rt, x, (XVar rv))) :: []
  | DSet x -> (ISet (x, (XVar rv))) :: []
  | DPtr (t, p) -> (IPtrCopy (t, p, rv)) :: []
  | DPtrSet (t, p) -> (IPtrSet (t, p, rv)) :: []
  | DObj (s, x) -> obj_copy ss s x rv true
  | DObjSet (s, x) -> obj_copy ss s x rv false
  | _ -> []

(** val fail_with : item list -> item list **)

let fail_with pend =
  app pend (IFail :: [])

(** val calls_g : string -> item -> bool **)

let rec calls_g g it =
  let cl =
    let rec cl = function
    | [] -> false
    | x :: r -> (||) (calls_g g x) (cl r)
    in cl
  in
  (match it with
   | IIf (_, t, f) -> (||) (cl t) (cl f)
   | IFor (_, _, _, b) -> cl b
   | IWhile (_, b) -> cl b
   | ICall (_, c, _, _) ->
     (match c with
      | CFree g' -> (=) g g'
      | CMeth (_, _, _) -> false)
   | IForEach (_, _, _, hs, dflt) ->
     (||)
       (let rec hb = function
        | [] -> false
        | p :: r -> let (_, b) = p in (||) (cl b) (hb r)
        in hb hs) (match dflt with
                   | Some b -> cl b
                   | None -> false)
   | _ -> false)

(** val is_rec : fn -> bool **)

let is_rec h =
  existsb (calls_g h.fn_name) h.fn_body

(** val fret_ty : fn -> ety **)

let fret_ty h =
  match h.fn_kind with
  | FVal t -> t
  | _ -> TyInt

(** val dtor_fn : item list -> fn **)

let dtor_fn body =
  { fn_name = "~"; fn_kind = FVoid; fn_params = []; fn_body = body; fn_ret =
    ANull }

(** val callees_item : item -> string list **)

let rec callees_item it =
  let cl =
    let rec cl = function
    | [] -> []
    | x :: r -> app (callees_item x) (cl r)
    in cl
  in
  (match it with
   | IIf (_, t, f) -> app (cl t) (cl f)
   | IFor (_, _, _, b) -> cl b
   | IWhile (_, b) -> cl b
   | ICall (_, c, _, _) ->
     (match c with
      | CFree g -> g :: []
      | CMeth (_, _, _) -> [])
   | IForEach (_, _, _, hs, dflt) ->
     app
       (let rec hb = function
        | [] -> []
        | p :: r -> let (_, b) = p in app (cl b) (hb r)
        in hb hs) (match dflt with
                   | Some b -> cl b
                   | None -> [])
   | _ -> [])

(** val fn_callees : fn list -> string -> string list **)

let fn_callees fs g =
  match find (fun h -> (=) h.fn_name g) fs with
  | Some h -> flat_map callees_item h.fn_body
  | None -> []

(** val closure : fn list -> int -> string list -> string list **)

let rec closure fs fuel acc =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> acc)
    (fun fu ->
    match filter (fun g -> negb (existsb ((=) g) acc))
            (flat_map (fn_callees fs) acc) with
    | [] -> acc
    | s :: l -> closure fs fu (app acc (s :: l)))
    fuel

(** val reaches : fn list -> string -> string -> bool **)

let reaches fs f g =
  existsb ((=) g) (closure fs (Stdlib.Int.succ (length fs)) (fn_callees fs f))

(** val in_group : fn list -> string -> string -> bool **)

let in_group fs f g =
  (&&) (reaches fs f g) (reaches fs g f)

(** val rec_group : fn list -> string -> fn list **)

let rec_group fs f =
  filter (fun h -> in_group fs f h.fn_name) fs

(** val calls_this : string -> item -> bool **)

let rec calls_this m it =
  let cl =
    let rec cl = function
    | [] -> false
    | x :: r -> (||) (calls_this m x) (cl r)
    in cl
  in
  (match it with
   | IIf (_, t, f) -> (||) (cl t) (cl f)
   | IFor (_, _, _, b) -> cl b
   | IWhile (_, b) -> cl b
   | ICall (_, c, _, _) ->
     (match c with
      | CFree _ -> false
      | CMeth (_, rv, m') -> (&&) ((=) rv "this") ((=) m m'))
   | IForEach (_, _, _, hs, dflt) ->
     (||)
       (let rec hb = function
        | [] -> false
        | p :: r -> let (_, b) = p in (||) (cl b) (hb r)
        in hb hs) (match dflt with
                   | Some b -> cl b
                   | None -> false)
   | _ -> false)

(** val recursive : fn list -> string option -> fn -> bool **)

let recursive fs this h =
  match this with
  | Some _ -> existsb (calls_this h.fn_name) h.fn_body
  | None -> reaches fs h.fn_name h.fn_name

(** val this_calls : item -> string list **)

let rec this_calls it =
  let cl =
    let rec cl = function
    | [] -> []
    | x :: r -> app (this_calls x) (cl r)
    in cl
  in
  (match it with
   | IIf (_, t, f) -> app (cl t) (cl f)
   | IFor (_, _, _, b) -> cl b
   | IWhile (_, b) -> cl b
   | ICall (_, c, _, _) ->
     (match c with
      | CFree _ -> []
      | CMeth (_, rv, m) -> if (=) rv "this" then m :: [] else [])
   | IForEach (_, _, _, hs, dflt) ->
     app
       (let rec hb = function
        | [] -> []
        | p :: r -> let (_, b) = p in app (cl b) (hb r)
        in hb hs) (match dflt with
                   | Some b -> cl b
                   | None -> [])
   | _ -> [])

(** val mcallees : fn list -> string -> string list **)

let mcallees ms m =
  match find (fun h -> (=) h.fn_name m) ms with
  | Some h -> flat_map this_calls h.fn_body
  | None -> []

(** val mclosure : fn list -> int -> string list -> string list **)

let rec mclosure ms fuel acc =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> acc)
    (fun fu ->
    match filter (fun g -> negb (existsb ((=) g) acc))
            (flat_map (mcallees ms) acc) with
    | [] -> acc
    | s :: l -> mclosure ms fu (app acc (s :: l)))
    fuel

(** val mreaches : fn list -> string -> string -> bool **)

let mreaches ms f g =
  existsb ((=) g) (mclosure ms (Stdlib.Int.succ (length ms)) (mcallees ms f))

(** val mrecursive : fn list -> fn -> bool **)

let mrecursive ms h =
  mreaches ms h.fn_name h.fn_name

(** val mrec_group : fn list -> string -> fn list **)

let mrec_group ms f =
  filter (fun h -> (&&) (mreaches ms f h.fn_name) (mreaches ms h.fn_name f))
    ms

(** val methods_of : sdecl list -> string -> fn list **)

let methods_of ss s =
  match find_struct ss s with
  | Some d -> d.sd_methods
  | None -> []

(** val mpfx : string -> int -> string **)

let mpfx pfx k =
  (^) pfx ((^) "m" ((^) (string_of_nat k) "/"))

(** val mark_g : string -> (int * fn) list -> bool -> item -> item list **)

let rec mark_g pfx grp meth it =
  let ml =
    let rec ml = function
    | [] -> []
    | x :: r -> app (mark_g pfx grp meth x) (ml r)
    in ml
  in
  (match it with
   | IIf (c, t, f) -> (IIf (c, (ml t), (ml f))) :: []
   | IFor (k, n0, p, b) -> (IFor (k, n0, p, (ml b))) :: []
   | IWhile (c, b) -> (IWhile (c, (ml b))) :: []
   | ICall (site, c, d, args) ->
     let tgt =
       match c with
       | CFree g' ->
         if meth then None else find (fun kh -> (=) (snd kh).fn_name g') grp
       | CMeth (_, rv, m) ->
         if (&&) meth ((=) rv "this")
         then find (fun kh -> (=) (snd kh).fn_name m) grp
         else None
     in
     (match tgt with
      | Some p ->
        let (k, g) = p in
        let tmp = (^) "$r" (string_of_nat site) in
        (IRecur ((fret_ty g), (((((^) "!" ((^) pfx "$tag")), TyInt), (XNum
        (Z.of_nat k))) :: (flat_map (fun pa ->
                            let (y, y0) = pa in
                            (match y with
                             | PVal (t, x) ->
                               (match y0 with
                                | AExp e ->
                                  ((((^) "!" ((^) (mpfx pfx k) x)), t),
                                    e) :: []
                                | _ -> [])
                             | _ -> [])) (combine g.fn_params args))),
        tmp)) :: (match d with
                  | DVar (t, x) -> (IVar (t, x, (XVar tmp))) :: []
                  | DSet x -> (ISet (x, (XVar tmp))) :: []
                  | _ -> [])
      | None -> it :: [])
   | _ -> it :: [])

(** val ref_params : param list -> string list **)

let ref_params ps =
  flat_map (fun p ->
    match p with
    | PRef (_, x) -> x :: []
    | PBuf (_, x) -> x :: []
    | _ -> []) ps

(** val str_pos : string -> string list -> int **)

let rec str_pos k = function
| [] -> 0
| x :: r -> if (=) x k then 0 else Stdlib.Int.succ (str_pos k r)

(** val kflds : file -> string -> fdecl list **)

let kflds f =
  let ss = f.fl_structs in
  (fun k -> match find_struct ss k with
            | Some d -> d.sd_fields
            | None -> [])

(** val cb : string -> int -> string -> string **)

let cb o i f =
  (^) o ((^) "$" ((^) (string_of_nat i) ((^) "$" f)))

(** val rec_decl :
    file -> (string -> string) -> string -> string list -> item list **)

let rec_decl f r o ks =
  (IBuf (TyInt, (r o))) :: ((IBuf (TyInt, (r ((^) o "$x")))) :: ((IBuf
    (TyChar,
    (r ((^) o "$c")))) :: (flat_map (fun ik ->
                            let (i, k) = ik in
                            (IVar (TyInt,
                            (r ((^) o ((^) "$n" (string_of_nat i)))), (XNum
                            Zbig.zero))) :: (flat_map (fun fd ->
                                              match fd with
                                              | FScalar (t, f0, _) ->
                                                (IBuf (t,
                                                  (r (cb o i f0)))) :: []
                                              | FText (_, f0) ->
                                                (IBuf (TyInt,
                                                  ((^) (r (cb o i f0)) "$s"))) :: ((IBuf
                                                  (TyInt,
                                                  ((^) (r (cb o i f0)) "$n"))) :: [])
                                              | FArrF (t, _, f0) ->
                                                (IBuf (TyInt,
                                                  ((^) (r (cb o i f0)) "$s"))) :: ((IBuf
                                                  (TyInt,
                                                  ((^) (r (cb o i f0)) "$n"))) :: ((IBuf
                                                  (t,
                                                  ((^) (r (cb o i f0)) "$e"))) :: []))
                                              | _ -> []) (kflds f k)))
                            (combine (seq 0 (length ks)) ks))))

(** val rec_push :
    file -> (string -> string) -> string -> string list -> string -> sx list
    -> item list **)

let rec_push f r o ks k es =
  let i = str_pos k ks in
  let n0 = r ((^) o ((^) "$n" (string_of_nat i))) in
  app ((IPush ((r o), ((XNum (Z.of_nat i)) :: []))) :: ((IPush
    ((r ((^) o "$x")), ((XVar n0) :: []))) :: ((ISet (n0, (XArith (AAdd,
    (XVar n0), (XNum Zbig.one))))) :: [])))
    (flat_map (fun fe ->
      match fst fe with
      | FScalar (_, f0, _) ->
        (IPush ((r (cb o i f0)), ((rn_sx r (snd fe)) :: []))) :: []
      | FText (_, f0) ->
        (match snd fe with
         | XStr t ->
           (IPush (((^) (r (cb o i f0)) "$s"), ((XCast (TyInt, (XSize
             (r ((^) o "$c"))))) :: []))) :: ((IPush
             (((^) (r (cb o i f0)) "$n"), ((XNum
             (Z.of_nat (length0 t))) :: []))) :: (map (fun c -> IPush
                                                   ((r ((^) o "$c")), ((XChr
                                                   (Z.of_nat (nat_of_ascii c))) :: [])))
                                                   ((fun s -> List.init (String.length s) (fun i -> s.[i]))
                                                     t)))
         | _ -> IFail :: [])
      | FArrF (_, _, f0) ->
        (match snd fe with
         | XCall (_, g, vs) ->
           ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

              (fun _ -> IFail :: [])
              (fun a s ->
              (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                (fun b b0 b1 b2 b3 b4 b5 b6 ->
                if b
                then IFail :: []
                else if b0
                     then IFail :: []
                     else if b1
                          then if b2
                               then IFail :: []
                               else if b3
                                    then IFail :: []
                                    else if b4
                                         then if b5
                                              then IFail :: []
                                              else if b6
                                                   then IFail :: []
                                                   else ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                           (fun _ ->
                                                           IFail :: [])
                                                           (fun a0 s0 ->
                                                           (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                             (fun b7 b8 b9 b10 b11 b12 b13 b14 ->
                                                             if b7
                                                             then IFail :: []
                                                             else if b8
                                                                  then 
                                                                    IFail :: []
                                                                  else 
                                                                    if b9
                                                                    then 
                                                                    if b10
                                                                    then 
                                                                    if b11
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    if b12
                                                                    then 
                                                                    if b13
                                                                    then 
                                                                    if b14
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    IFail :: [])
                                                                    (fun a1 s1 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b15 b16 b17 b18 b19 b20 b21 b22 ->
                                                                    if b15
                                                                    then 
                                                                    if b16
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    if b17
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    if b18
                                                                    then 
                                                                    if b19
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    if b20
                                                                    then 
                                                                    if b21
                                                                    then 
                                                                    if b22
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    IFail :: [])
                                                                    (fun a2 s2 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b23 b24 b25 b26 b27 b28 b29 b30 ->
                                                                    if b23
                                                                    then 
                                                                    if b24
                                                                    then 
                                                                    if b25
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    if b26
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    if b27
                                                                    then 
                                                                    if b28
                                                                    then 
                                                                    if b29
                                                                    then 
                                                                    if b30
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    IFail :: [])
                                                                    (fun a3 s3 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b31 b32 b33 b34 b35 b36 b37 b38 ->
                                                                    if b31
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    if b32
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    if b33
                                                                    then 
                                                                    if b34
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    if b35
                                                                    then 
                                                                    if b36
                                                                    then 
                                                                    if b37
                                                                    then 
                                                                    if b38
                                                                    then 
                                                                    IFail :: []
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    (IPush
                                                                    (((^)
                                                                    (r
                                                                    (cb o i
                                                                    f0)) "$s"),
                                                                    ((XCast
                                                                    (TyInt,
                                                                    (XSize
                                                                    ((^)
                                                                    (r
                                                                    (cb o i
                                                                    f0)) "$e")))) :: []))) :: ((IPush
                                                                    (((^)
                                                                    (r
                                                                    (cb o i
                                                                    f0)) "$n"),
                                                                    ((XNum
                                                                    (Z.of_nat
                                                                    (length
                                                                    vs))) :: []))) :: 
                                                                    (map
                                                                    (fun v ->
                                                                    IPush
                                                                    (((^)
                                                                    (r
                                                                    (cb o i
                                                                    f0)) "$e"),
                                                                    ((rn_sx r
                                                                    v) :: [])))
                                                                    vs)))
                                                                    (fun _ _ ->
                                                                    IFail :: [])
                                                                    s3)
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: [])
                                                                    a3)
                                                                    s2)
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: [])
                                                                    a2)
                                                                    s1)
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: [])
                                                                    a1)
                                                                    s0)
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: []
                                                                    else 
                                                                    IFail :: [])
                                                             a0)
                                                           s)
                                         else IFail :: []
                          else IFail :: [])
                a)
              g)
         | _ -> IFail :: [])
      | _ -> IFail :: []) (combine (kflds f k) es))

(** val rec_binds :
    file -> (string -> string) -> string -> int -> string -> string -> item
    list **)

let rec_binds f r o i k rb =
  let w = XVar (r ((^) o "$w")) in
  flat_map (fun fd ->
    match fd with
    | FScalar (t, f0, _) ->
      (IVar (t, (r (dot rb f0)), (XIndex ((r (cb o i f0)), w)))) :: []
    | FText (_, f0) ->
      (IVar (TyInt, ((^) (r (dot rb f0)) "$s"), (XIndex
        (((^) (r (cb o i f0)) "$s"), w)))) :: ((IVar (TyInt,
        ((^) (r (dot rb f0)) "$n"), (XIndex (((^) (r (cb o i f0)) "$n"),
        w)))) :: ((ITextView ((r (dot rb f0)), (r ((^) o "$c")),
        TyChar)) :: []))
    | FArrF (t, _, f0) ->
      (IVar (TyInt, ((^) (r (dot rb f0)) "$s"), (XIndex
        (((^) (r (cb o i f0)) "$s"), w)))) :: ((IVar (TyInt,
        ((^) (r (dot rb f0)) "$n"), (XIndex (((^) (r (cb o i f0)) "$n"),
        w)))) :: ((ITextView ((r (dot rb f0)), ((^) (r (cb o i f0)) "$e"),
        t)) :: []))
    | _ -> []) (kflds f k)

(** val rec_fbufs :
    file -> (string -> string) -> string -> string list -> (int * string) list **)

let rec_fbufs f r o ks =
  flat_map (fun ik ->
    let (i, k) = ik in
    flat_map (fun fd ->
      match fd with
      | FScalar (_, f0, _) -> (i, (r (cb o i f0))) :: []
      | FText (_, f0) ->
        (i, ((^) (r (cb o i f0)) "$s")) :: ((i,
          ((^) (r (cb o i f0)) "$n")) :: [])
      | FArrF (_, _, f0) ->
        (i, ((^) (r (cb o i f0)) "$s")) :: ((i,
          ((^) (r (cb o i f0)) "$n")) :: ((i,
          ((^) (r (cb o i f0)) "$e")) :: []))
      | _ -> []) (kflds f k)) (combine (seq 0 (length ks)) ks)

(** val rec_nums : string list -> int list **)

let rec_nums ks =
  seq 0 (length ks)

(** val rec_clear :
    file -> (string -> string) -> string -> string list -> item list **)

let rec_clear f r o ks =
  app ((IClear (r o)) :: ((IClear (r ((^) o "$x"))) :: ((IClear
    (r ((^) o "$c"))) :: [])))
    (app
      (map (fun i -> ISet ((r ((^) o ((^) "$n" (string_of_nat i)))), (XNum
        Zbig.zero))) (rec_nums ks))
      (map (fun ib -> IClear (snd ib)) (rec_fbufs f r o ks)))

(** val rec_mark :
    (string -> string) -> string -> string -> string list -> item list **)

let rec_mark r o m ks =
  app ((IVar (TyU64, (r ((^) m "$t")), (XSize (r o)))) :: ((IVar (TyU64,
    (r ((^) m "$c")), (XSize (r ((^) o "$c"))))) :: []))
    (map (fun i -> IVar (TyInt, (r ((^) m ((^) "$n" (string_of_nat i)))),
      (XVar (r ((^) o ((^) "$n" (string_of_nat i))))))) (rec_nums ks))

(** val rec_trunc :
    file -> (string -> string) -> string -> string -> string list -> item list **)

let rec_trunc f r o m ks =
  app ((ITrunc ((r o), (XVar (r ((^) m "$t"))))) :: ((ITrunc
    ((r ((^) o "$x")), (XVar (r ((^) m "$t"))))) :: ((ITrunc
    ((r ((^) o "$c")), (XVar (r ((^) m "$c"))))) :: [])))
    (app
      (map (fun ib -> ITrunc ((snd ib), (XVar
        (r ((^) m ((^) "$n" (string_of_nat (fst ib))))))))
        (rec_fbufs f r o ks))
      (map (fun i -> ISet ((r ((^) o ((^) "$n" (string_of_nat i)))), (XVar
        (r ((^) m ((^) "$n" (string_of_nat i))))))) (rec_nums ks)))

(** val rec_wb :
    file -> (string -> string) -> string -> int -> string -> string -> item
    list **)

let rec_wb f r o i k rb =
  flat_map (fun fd ->
    match fd with
    | FScalar (_, f0, _) ->
      (IWrite ((r (cb o i f0)), (XVar (r ((^) o "$w"))), (XVar
        (r (dot rb f0))))) :: []
    | _ -> []) (kflds f k)

(** val hren : (string -> string) -> string -> string -> string **)

let hren r tag0 x =
  if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
       "$" x
  then r ((^) tag0 x)
  else r x

(** val reads : item list -> string list -> item list **)

let reads pend vs =
  map (fun v ->
    if is_nil pend then IRead v else IReadOr (v, (fail_with pend))) vs

(** val inl :
    file -> int -> (string -> string) -> string -> item list -> fkind -> item
    list -> item list option **)

let inl f =
  let ss = f.fl_structs in
  let rec inl0 fuel r pfx pend k b =
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ -> None)
      (fun fu ->
      let callf = fun h thisb args pfx' pend0 ->
        match bind_args ss pfx' h.fn_params args with
        | Some p ->
          let (pre, bs) = p in
          let bs' = match thisb with
                    | Some t -> ("this", t) :: bs
                    | None -> bs
          in
          (match inl0 fu (rename_with bs' pfx') pfx' pend0 h.fn_kind
                   (hoist_items (body_items ss h)) with
           | Some body -> Some (app pre body)
           | None -> None)
        | None -> None
      in
      let init_obj =
        let rec init_obj fl s x args =
          (fun fO fS n -> if n=0 then fO () else fS (n-1))
            (fun _ -> None)
            (fun fl' ->
            match find_struct ss s with
            | Some d ->
              let fields =
                let rec fields = function
                | [] -> Some []
                | fd :: rest ->
                  let one0 =
                    match fd with
                    | FScalar (t, f0, e) ->
                      Some ((IVar (t, (dot x f0), e)) :: [])
                    | FPtr (t, f0) -> Some ((IPtrNull (t, (dot x f0))) :: [])
                    | FBuf (t, f0) -> Some ((IBuf (t, (dot x f0))) :: [])
                    | FStruct (s', f0) -> init_obj fl' s' (dot x f0) []
                    | FBase _ -> Some []
                    | _ -> None
                  in
                  (match one0 with
                   | Some a ->
                     (match fields rest with
                      | Some c -> Some (app a c)
                      | None -> None)
                   | None -> None)
                in fields
              in
              (match fields d.sd_fields with
               | Some its ->
                 (match d.sd_ctor with
                  | Some c ->
                    (match callf c (Some x) args ((^) x "#c/") [] with
                     | Some ci -> Some (app its ci)
                     | None -> None)
                  | None ->
                    (match args with
                     | [] -> Some its
                     | _ :: _ ->
                       if (&&) (agg_ok ss s)
                            ((=) (length args) (length (sleaves ss s)))
                       then Some
                              (flat_map (fun fa ->
                                match snd fa with
                                | AExp e ->
                                  (IVar ((snd (fst fa)),
                                    (dot x (fst (fst fa))), e)) :: []
                                | _ -> IFail :: [])
                                (combine (sleaves ss s) args))
                       else None))
               | None -> None)
            | None -> None)
            fl
        in init_obj
      in
      let drop_obj =
        let rec drop_obj fl s x =
          (fun fO fS n -> if n=0 then fO () else fS (n-1))
            (fun _ -> None)
            (fun fl' ->
            match find_struct ss s with
            | Some d ->
              let members =
                let rec members = function
                | [] -> Some []
                | f0 :: rest ->
                  (match f0 with
                   | FStruct (s', f1) ->
                     (match drop_obj fl' s' (dot x f1) with
                      | Some a ->
                        (match members rest with
                         | Some c -> Some (app c a)
                         | None -> None)
                      | None -> None)
                   | _ -> members rest)
                in members
              in
              let own =
                match d.sd_dtor with
                | Some body ->
                  callf (dtor_fn body) (Some x) [] ((^) x "#d/") []
                | None -> Some []
              in
              (match own with
               | Some a ->
                 (match members d.sd_fields with
                  | Some c -> Some (app a c)
                  | None -> None)
               | None -> None)
            | None -> None)
            fl
        in drop_obj
      in
      let alloc_guard = fun pend0 ->
        if is_nil pend0
        then []
        else (IReadOr ("$alloc", (fail_with pend0))) :: ((IGuard ((XEq ((XVar
               "$alloc"), (XNum Zbig.zero))), (fail_with pend0))) :: [])
      in
      let flags = fun dep ->
        (((^) "$brk" ((^) pfx ((^) "@" (string_of_nat dep)))),
        ((^) "$cnt" ((^) pfx ((^) "@" (string_of_nat dep)))))
      in
      let hr = block_rets b in
      let done0 = r "$done" in
      let guard = fun lp y rest ->
        let js =
          app
            (match lp with
             | Some p ->
               let (bk, ct) = p in if may_jump y then bk :: (ct :: []) else []
             | None -> []) (if (&&) hr (has_ret y) then done0 :: [] else [])
        in
        (match js with
         | [] -> rest
         | j :: js' ->
           (match rest with
            | [] -> rest
            | _ :: _ ->
              (IIf
                ((fold_left (fun c v -> XAnd (c, (XNot (XVar v)))) js' (XNot
                   (XVar j))), rest, [])) :: []))
      in
      let it_ =
        let rec it_ pend0 lp dep x =
          let li =
            let rec li pend1 lp0 dep0 = function
            | [] -> Some []
            | y :: rest ->
              (match y with
               | IScope _ ->
                 (match it_ pend1 lp0 dep0 y with
                  | Some a ->
                    (match li pend1 lp0 dep0 rest with
                     | Some c -> Some (app a (guard lp0 y c))
                     | None -> None)
                  | None -> None)
               | ILocal (s, v, args) ->
                 (match init_obj (sfuel ss) s (r v) (map (rn_arg r) args) with
                  | Some ini ->
                    (match drop_obj (sfuel ss) s (r v) with
                     | Some drp ->
                       (match li (app drp pend1) lp0 dep0 rest with
                        | Some rest' -> Some (app ini (app rest' drp))
                        | None -> None)
                     | None -> None)
                  | None -> None)
               | _ ->
                 (match it_ pend1 lp0 dep0 y with
                  | Some a ->
                    (match li pend1 lp0 dep0 rest with
                     | Some c -> Some (app a (guard lp0 y c))
                     | None -> None)
                  | None -> None))
            in li
          in
          (match x with
           | IRead y -> Some (reads pend0 ((r y) :: []))
           | IArith (op, y, a, b0) ->
             if is_nil pend0
             then Some ((rn_leaf r x) :: [])
             else Some ((IGuard ((XNot (XFits (op, (rn_sx r a),
                    (rn_sx r b0)))), (fail_with pend0))) :: ((ISet ((r y),
                    (XArith (op, (rn_sx r a), (rn_sx r b0))))) :: []))
           | IPtrMake (_, _, _, _) ->
             Some (app (alloc_guard pend0) ((rn_leaf r x) :: []))
           | IPush (_, _) ->
             Some (app (alloc_guard pend0) ((rn_leaf r x) :: []))
           | IIf (c, t, f0) ->
             (match li pend0 lp dep t with
              | Some t' ->
                (match li pend0 lp dep f0 with
                 | Some f' -> Some ((IIf ((rn_sx r c), t', f')) :: [])
                 | None -> None)
              | None -> None)
           | IFor (k0, n0, p, body) ->
             if (||) (block_jumps body) ((&&) hr (block_rets body))
             then let (bk, ct) = flags dep in
                  let stop =
                    if (&&) hr (block_rets body)
                    then XAnd ((XNot (XVar done0)), (XNot (XVar bk)))
                    else XNot (XVar bk)
                  in
                  (match li pend0 (Some (bk, ct)) (Stdlib.Int.succ dep) body with
                   | Some b' ->
                     Some ((IVar (TyInt, bk, (XNum Zbig.zero))) :: ((IVar
                       (TyInt, (r k0), (XNum Zbig.zero))) :: ((IWhile ((XAnd
                       (stop, (XLt ((XVar (r k0)), (rn_sx r n0))))), ((IVar
                       (TyInt, ct, (XNum
                       Zbig.zero))) :: (app b' ((IIf ((XNot (XVar bk)),
                                         ((ISet ((r k0), (XArith (AAdd, (XVar
                                         (r k0)), (XNum Zbig.one))))) :: []),
                                         [])) :: []))))) :: [])))
                   | None -> None)
             else (match li pend0 None (Stdlib.Int.succ dep) body with
                   | Some b' ->
                     Some ((IFor ((r k0), (rn_sx r n0), p, b')) :: [])
                   | None -> None)
           | IWhile (c, body) ->
             if (||) (block_jumps body) ((&&) hr (block_rets body))
             then let (bk, ct) = flags dep in
                  let stop =
                    if (&&) hr (block_rets body)
                    then XAnd ((XNot (XVar done0)), (XNot (XVar bk)))
                    else XNot (XVar bk)
                  in
                  (match li pend0 (Some (bk, ct)) (Stdlib.Int.succ dep) body with
                   | Some b' ->
                     Some ((IVar (TyInt, bk, (XNum Zbig.zero))) :: ((IWhile
                       ((XAnd (stop, (rn_sx r c))), ((IVar (TyInt, ct, (XNum
                       Zbig.zero))) :: b'))) :: []))
                   | None -> None)
             else (match li pend0 None (Stdlib.Int.succ dep) body with
                   | Some b' -> Some ((IWhile ((rn_sx r c), b')) :: [])
                   | None -> None)
           | ILocal (_, _, _) -> None
           | ICall (site, c, d, args) ->
             let pfx' = (^) pfx ((^) "#" ((^) (string_of_nat site) "/")) in
             let target =
               match c with
               | CFree g ->
                 (match find_fn f.fl_fns g with
                  | Some h -> Some (h, None)
                  | None -> None)
               | CMeth (s, rv, m) ->
                 (match find_method ss s m with
                  | Some h -> Some (h, (Some (r rv)))
                  | None -> None)
             in
             (match target with
              | Some p ->
                let (h, thisb) = p in
                let grp =
                  match thisb with
                  | Some _ ->
                    (match c with
                     | CFree _ -> []
                     | CMeth (s, _, _) ->
                       let ms = methods_of ss s in
                       if mrecursive ms h then mrec_group ms h.fn_name else [])
                  | None ->
                    if recursive f.fl_fns None h
                    then rec_group f.fl_fns h.fn_name
                    else []
                in
                (match grp with
                 | [] ->
                   (match callf h thisb (map (rn_arg r) args) pfx' pend0 with
                    | Some body ->
                      Some
                        (app body
                          (dst_items ss (fret_ty h) (rn_dst r d)
                            ((^) pfx' "$ret")))
                    | None -> None)
                 | _ :: _ ->
                   let ig = combine (seq 0 (length grp)) grp in
                   let j =
                     match find (fun kh -> (=) (snd kh).fn_name h.fn_name) ig with
                     | Some p0 -> let (k0, _) = p0 in k0
                     | None -> 0
                   in
                   (match bind_args ss (mpfx pfx' j) h.fn_params
                            (map (rn_arg r) args) with
                    | Some p0 ->
                      let (pre, bs) = p0 in
                      let outs =
                        map (fun x0 ->
                          match find (fun b0 -> (=) (fst b0) x0) bs with
                          | Some p1 -> let (_, y) = p1 in y
                          | None -> x0) (ref_params h.fn_params)
                      in
                      let thisbs =
                        match thisb with
                        | Some t -> ("this", t) :: []
                        | None -> []
                      in
                      let rk = fun k0 g n0 ->
                        (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                          (fun _ ->
                          rename_with
                            (app thisbs
                              (combine (ref_params g.fn_params) outs))
                            (mpfx pfx' k0) n0)
                          (fun a n' ->
                          (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                            (fun b0 b1 b2 b3 b4 b5 b6 b7 ->
                            if b0
                            then if b1
                                 then rename_with
                                        (app thisbs
                                          (combine (ref_params g.fn_params)
                                            outs)) (mpfx pfx' k0) n0
                                 else if b2
                                      then rename_with
                                             (app thisbs
                                               (combine
                                                 (ref_params g.fn_params)
                                                 outs)) (mpfx pfx' k0) n0
                                      else if b3
                                           then rename_with
                                                  (app thisbs
                                                    (combine
                                                      (ref_params g.fn_params)
                                                      outs)) (mpfx pfx' k0) n0
                                           else if b4
                                                then rename_with
                                                       (app thisbs
                                                         (combine
                                                           (ref_params
                                                             g.fn_params)
                                                           outs))
                                                       (mpfx pfx' k0) n0
                                                else if b5
                                                     then if b6
                                                          then rename_with
                                                                 (app thisbs
                                                                   (combine
                                                                    (ref_params
                                                                    g.fn_params)
                                                                    outs))
                                                                 (mpfx pfx'
                                                                   k0) n0
                                                          else if b7
                                                               then rename_with
                                                                    (app
                                                                    thisbs
                                                                    (combine
                                                                    (ref_params
                                                                    g.fn_params)
                                                                    outs))
                                                                    (mpfx
                                                                    pfx' k0)
                                                                    n0
                                                               else n'
                                                     else rename_with
                                                            (app thisbs
                                                              (combine
                                                                (ref_params
                                                                  g.fn_params)
                                                                outs))
                                                            (mpfx pfx' k0) n0
                            else rename_with
                                   (app thisbs
                                     (combine (ref_params g.fn_params) outs))
                                   (mpfx pfx' k0) n0)
                            a)
                          n0
                      in
                      let vals = ((((^) pfx' "$tag"), TyInt), (XNum
                        (Z.of_nat j))) :: (flat_map (fun y ->
                                            match y with
                                            | IScope _ -> []
                                            | IScratch _ -> []
                                            | IBuf (_, _) -> []
                                            | IVar (t, x0, e) ->
                                              ((x0, t), e) :: []
                                            | _ -> []) pre)
                      in
                      let out =
                        (^) pfx ((^) "#" ((^) (string_of_nat site) "$res"))
                      in
                      let meth =
                        match thisb with
                        | Some _ -> true
                        | None -> false
                      in
                      let bodies =
                        map (fun kg ->
                          match inl0 fu (rk (fst kg) (snd kg))
                                  (mpfx pfx' (fst kg)) pend0 (snd kg).fn_kind
                                  (hoist_items
                                    (flat_map (mark_g pfx' ig meth)
                                      (body_items ss (snd kg)))) with
                          | Some b0 ->
                            Some ((fst kg),
                              (app b0
                                (match (snd kg).fn_kind with
                                 | FRoot -> []
                                 | FBool -> []
                                 | FVoid -> []
                                 | FVal t ->
                                   (IVar (t, ((^) pfx' "$ret"), (XVar
                                     ((^) (mpfx pfx' (fst kg)) "$ret")))) :: []
                                 | _ -> [])))
                          | None -> None) ig
                      in
                      if forallb (fun o ->
                           match o with
                           | Some _ -> true
                           | None -> false) bodies
                      then let dispatch =
                             fold_right (fun o acc ->
                               match o with
                               | Some y ->
                                 let (k0, b0) = y in
                                 (IIf ((XEq ((XVar ((^) pfx' "$tag")), (XNum
                                 (Z.of_nat k0)))), b0, acc)) :: []
                               | None -> acc) [] bodies
                           in
                           Some ((IRec (pfx', (fret_ty h), vals,
                           ((^) pfx' "$ret"), out,
                           dispatch)) :: (dst_items ss (fret_ty h)
                                           (rn_dst r d) out))
                      else None
                    | None -> None))
              | None -> None)
           | IFail -> Some (fail_with pend0)
           | IDivCk (m, y, a, b0) ->
             Some ((IGuard ((XLe ((XVar (r b0)), (XNum Zbig.zero))),
               (fail_with pend0))) :: ((ISet ((r y), (XDiv (m, (rn_sx r a),
               (XVar (r b0)))))) :: []))
           | IReadOr (_, _) -> None
           | IGuard (_, _) -> None
           | IBreak ->
             (match lp with
              | Some p ->
                let (bk, _) = p in Some ((ISet (bk, (XNum Zbig.one))) :: [])
              | None -> None)
           | IContinue ->
             (match lp with
              | Some p ->
                let (_, ct) = p in Some ((ISet (ct, (XNum Zbig.one))) :: [])
              | None -> None)
           | IIsland (_, ds, os) ->
             let vs = app (map r ds) (map r os) in
             Some
             (app (map (fun d -> IVar (TyInt, (r d), (XNum Zbig.zero))) ds)
               (reads pend0 (match vs with
                             | [] -> "$isl" :: []
                             | _ :: _ -> vs)))
           | IRet a ->
             let set =
               match k with
               | FRoot -> IFail :: []
               | FVal _ ->
                 (match a with
                  | AExp e -> (ISet ((r "$ret"), (rn_sx r e))) :: []
                  | _ -> IFail :: [])
               | FPtrT t ->
                 (match a with
                  | AExp _ -> IFail :: []
                  | AName p -> (IPtrSet (t, (r "$ret"), (r p))) :: []
                  | ANull -> (IPtrSetNull (t, (r "$ret"))) :: [])
               | FObj st ->
                 (match a with
                  | AName x0 -> obj_copy ss st (r "$ret") (r x0) false
                  | _ -> IFail :: [])
               | FClos -> IFail :: []
               | _ -> (match a with
                       | ANull -> []
                       | _ -> IFail :: [])
             in
             Some (app set ((ISet (done0, (XNum Zbig.one))) :: []))
           | IObjCopy (st, a, b0) -> Some (obj_copy ss st (r a) (r b0) true)
           | IObjSet (st, a, b0) -> Some (obj_copy ss st (r a) (r b0) false)
           | IPoolMake (_, _, _, _) ->
             Some (app (alloc_guard pend0) ((rn_leaf r x) :: []))
           | IRecBuf (o, ks) -> Some (rec_decl f r o ks)
           | IRecPush (o, ks, k', es) -> Some (rec_push f r o ks k' es)
           | IForEach (site, o, ks, hs, dflt) ->
             let tag0 = fun j ->
               (^) o ((^) "#fe" ((^) (string_of_nat site) ((^) "_" j)))
             in
             let one0 = fun j b0 ->
               inl0 fu (hren r (tag0 j)) ((^) pfx ((^) (tag0 j) "/")) pend0
                 FVoid
                 (hoist_items
                   (if block_rets b0
                    then (IVar (TyInt, "$done", (XNum Zbig.zero))) :: b0
                    else b0))
             in
             let hand =
               let rec hand j = function
               | [] -> Some []
               | p :: rest ->
                 let (p0, b0) = p in
                 let (k', rb) = p0 in
                 (match one0 (string_of_nat j) b0 with
                  | Some b' ->
                    (match hand (Stdlib.Int.succ j) rest with
                     | Some r' -> Some (((k', rb), b') :: r')
                     | None -> None)
                  | None -> None)
               in hand
             in
             (match hand 0 hs with
              | Some hs' ->
                (match match dflt with
                       | Some b0 ->
                         option_map (fun x0 -> Some x0) (one0 "d" b0)
                       | None -> Some None with
                 | Some dflt' ->
                   let g = XVar (r ((^) o "$g")) in
                   let branch = fun i k' ->
                     match find (fun h -> (=) (fst (fst h)) k') hs' with
                     | Some p ->
                       let (p0, b') = p in
                       let (_, rb) = p0 in
                       app (rec_binds f r o i k' rb)
                         (app b'
                           (if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
                                 "#" rb
                            then rec_wb f r o i k' rb
                            else []))
                     | None -> (match dflt' with
                                | Some b' -> b'
                                | None -> [])
                   in
                   let dispatch =
                     fold_right (fun ik acc -> (IIf ((XEq (g, (XNum
                       (Z.of_nat (fst ik))))), (branch (fst ik) (snd ik)),
                       acc)) :: []) [] (combine (seq 0 (length ks)) ks)
                   in
                   let j = r ((^) o "$j") in
                   Some ((IFor (j, (XSize (r o)), false, ((IVar (TyInt,
                   (r ((^) o "$g")), (XIndex ((r o), (XVar j))))) :: ((IVar
                   (TyInt, (r ((^) o "$w")), (XIndex ((r ((^) o "$x")), (XVar
                   j))))) :: dispatch)))) :: [])
                 | None -> None)
              | None -> None)
           | IRecMark (o, m, ks) -> Some (rec_mark r o m ks)
           | IRecTrunc (o, m, ks) -> Some (rec_trunc f r o m ks)
           | IRecClear (o, ks) -> Some (rec_clear f r o ks)
           | _ -> Some ((rn_leaf r x) :: []))
        in it_
      in
      let rec li pend0 lp dep = function
      | [] -> Some []
      | y :: rest ->
        (match y with
         | IScope _ ->
           (match it_ pend0 lp dep y with
            | Some a ->
              (match li pend0 lp dep rest with
               | Some c -> Some (app a (guard lp y c))
               | None -> None)
            | None -> None)
         | ILocal (s, v, args) ->
           (match init_obj (sfuel ss) s (r v) (map (rn_arg r) args) with
            | Some ini ->
              (match drop_obj (sfuel ss) s (r v) with
               | Some drp ->
                 (match li (app drp pend0) lp dep rest with
                  | Some rest' -> Some (app ini (app rest' drp))
                  | None -> None)
               | None -> None)
            | None -> None)
         | _ ->
           (match it_ pend0 lp dep y with
            | Some a ->
              (match li pend0 lp dep rest with
               | Some c -> Some (app a (guard lp y c))
               | None -> None)
            | None -> None))
      in li pend None 0 b)
      fuel
  in inl0

(** val callables : file -> int **)

let callables f =
  add (length f.fl_fns)
    (fold_right (fun d n0 ->
      add (add (length d.sd_methods) (Stdlib.Int.succ (Stdlib.Int.succ 0))) n0)
      0 f.fl_structs)

(** val item_calls : item -> bool **)

let rec item_calls x =
  let ac = fun a -> match a with
                    | AExp e -> sx_calls e
                    | _ -> false in
  let items_calls0 =
    let rec items_calls0 = function
    | [] -> false
    | y :: r -> (||) (item_calls y) (items_calls0 r)
    in items_calls0
  in
  (match x with
   | IVar (_, _, e) -> sx_calls e
   | ISet (_, e) -> sx_calls e
   | IArith (_, _, a, c) -> (||) (sx_calls a) (sx_calls c)
   | IPtrMake (_, _, _, es) -> existsb sx_calls es
   | IPush (_, es) -> existsb sx_calls es
   | IPtrAddr (_, _, _, e) -> sx_calls e
   | IStore (_, e) -> sx_calls e
   | IWrite (_, a, c) -> (||) (sx_calls a) (sx_calls c)
   | ITrunc (_, e) -> sx_calls e
   | IIf (c, t, f) ->
     (||) ((||) (sx_calls c) (items_calls0 t)) (items_calls0 f)
   | IFor (_, n0, _, bd) -> (||) (sx_calls n0) (items_calls0 bd)
   | IWhile (c, bd) -> (||) (sx_calls c) (items_calls0 bd)
   | IArrowSet (_, _, e) -> sx_calls e
   | IWriteF (_, a, _, c) -> (||) (sx_calls a) (sx_calls c)
   | IPtrAddrF (_, _, _, e, _) -> sx_calls e
   | ILocal (_, _, args) -> existsb ac args
   | ICall (_, _, _, args) -> existsb ac args
   | IDivCk (_, _, e, _) -> sx_calls e
   | IPtrLoad (_, _, _, e) -> sx_calls e
   | IReadOr (_, bd) -> items_calls0 bd
   | IGuard (c, bd) -> (||) (sx_calls c) (items_calls0 bd)
   | IRec (_, _, vals, _, _, b) ->
     (||) (existsb (fun v -> sx_calls (snd v)) vals) (items_calls0 b)
   | IRecur (_, vals, _) -> existsb (fun v -> sx_calls (snd v)) vals
   | IPoolMake (_, _, _, es) -> existsb sx_calls es
   | IFree (_, a) -> (match a with
                      | AExp e -> sx_calls e
                      | _ -> false)
   | IRecPush (_, _, _, es) -> existsb sx_calls es
   | IForEach (_, _, _, hs, dflt) ->
     (||)
       (let rec hb = function
        | [] -> false
        | p :: r -> let (_, b) = p in (||) (items_calls0 b) (hb r)
        in hb hs) (match dflt with
                   | Some b -> items_calls0 b
                   | None -> false)
   | _ -> false)

(** val items_calls : item list -> bool **)

let items_calls b =
  existsb item_calls b

(** val inline_root : file -> fn -> item list option **)

let inline_root f rt =
  match inl f
          (add
            (mul (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0)))
              (callables f)) (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ 0)))) (fun n0 -> n0) "" [] FRoot
          (hoist_items rt.fn_body) with
  | Some b -> if items_calls b then None else Some b
  | None -> None

(** val param_names : param list -> string list **)

let param_names ps =
  map (fun p ->
    match p with
    | PVal (_, x) -> x
    | PRef (_, x) -> x
    | PPtr (_, x) -> x
    | PBuf (_, x) -> x
    | PStruct (_, x) -> x
    | PObjV (_, x) -> x
    | PFn (_, _, x) -> x
    | PPool (_, x) -> x) ps

(** val decls_item : sdecl list -> item -> string list **)

let rec decls_item ss it =
  let go =
    let rec go = function
    | [] -> []
    | x :: r -> app (decls_item ss x) (go r)
    in go
  in
  (match it with
   | IScope o -> o :: []
   | IScratch o -> o :: []
   | IBuf (_, o) -> o :: []
   | IVar (_, x, _) -> x :: []
   | IPtrNull (t, p) -> ptr_names ss t p
   | IPtrMake (t, p, _, _) -> ptr_names ss t p
   | IPtrAddr (t, p, _, _) -> ptr_names ss t p
   | IPtrCopy (t, p, _) -> ptr_names ss t p
   | IIf (_, t, f) -> app (go t) (go f)
   | IFor (k, _, _, b) -> k :: (go b)
   | IWhile (_, b) -> go b
   | IPtrField (t, q, _, _) -> ptr_names ss t q
   | IPtrAddrF (t, q, _, _, _) -> ptr_names ss t q
   | ILocal (_, x, _) -> x :: []
   | ICall (_, _, d, _) ->
     (match d with
      | DVar (_, x) -> x :: []
      | DAuto x -> x :: []
      | DPtr (t, p) -> ptr_names ss t p
      | DObj (_, x) -> x :: []
      | _ -> [])
   | ILit (o, _) -> o :: []
   | IArr (_, o, _, _) -> o :: []
   | IPtrLoad (t, decl, q, _) -> if decl then ptr_names ss t q else []
   | IReadOr (_, b) -> go b
   | IGuard (_, b) -> go b
   | IIsland (_, ds, _) -> ds
   | IRec (_, _, vals, resv, dst, b) ->
     app (map (fun v -> fst (fst v)) vals) (resv :: (dst :: (go b)))
   | IRecur (_, vals, dst) -> dst :: (map (fun v -> fst (fst v)) vals)
   | IObjCopy (_, x, _) -> x :: []
   | IPool (_, o) -> o :: (((^) o "$f") :: (((^) o "$j") :: []))
   | IPoolMake (t, p, _, _) -> app (ptr_names ss t p) (((^) p "$k") :: [])
   | _ -> [])

(** val decls_block : sdecl list -> item list -> string list **)

let decls_block ss b =
  flat_map (decls_item ss) b

(** val fors_item : item -> string list **)

let rec fors_item it =
  let go =
    let rec go = function
    | [] -> []
    | x :: r -> app (fors_item x) (go r)
    in go
  in
  (match it with
   | IIf (_, t, f) -> app (go t) (go f)
   | IFor (k, _, _, b) -> k :: (go b)
   | IWhile (_, b) -> go b
   | IReadOr (_, b) -> go b
   | IGuard (_, b) -> go b
   | _ -> [])

(** val fors_block : item list -> string list **)

let fors_block b =
  flat_map fors_item b

(** val remove_all : string -> string list -> string list **)

let rec remove_all x = function
| [] -> []
| h :: t -> if (=) h x then remove_all x t else h :: (remove_all x t)

(** val own_names : sdecl list -> fn -> string list **)

let own_names ss h =
  let ks = dedup (fors_block h.fn_body) in
  app (param_names h.fn_params)
    (app (fold_right remove_all (decls_block ss h.fn_body) ks) ks)

(** val max_arity : sdecl list -> int **)

let max_arity ss =
  fold_right (fun d m -> Nat.max (length (lvs ss (TyStruct d.sd_name))) m) 0
    ss

(** val temps : sdecl list -> string list **)

let temps ss =
  "$alloc" :: ("$isl" :: (map (fun k -> (^) "$" (string_of_nat k))
                           (seq 0 (max_arity ss))))

(** val root_body : file -> fn -> item list **)

let root_body f rt =
  match inline_root f rt with
  | Some b -> b
  | None -> []

(** val names : file -> fn -> string list **)

let names f rt =
  dedup
    (app (param_names rt.fn_params)
      (app (decls_block f.fl_structs (root_body f rt)) (temps f.fl_structs)))

type nk =
| NBuf of ety
| NPtr of ety
| NLit of int
| NVar of ety
| NOther
| NText of string * ety

(** val kinds_item : (string * nk) list -> item -> (string * nk) list **)

let rec kinds_item a it =
  let kl =
    let rec kl a0 = function
    | [] -> a0
    | x :: r -> kl (kinds_item a0 x) r
    in kl
  in
  (match it with
   | IBuf (t, o) -> (o, (NBuf t)) :: a
   | IVar (t, x, _) -> (x, (NVar t)) :: a
   | IPtrNull (t, p) -> (p, (NPtr t)) :: a
   | IPtrMake (t, p, _, _) -> (p, (NPtr t)) :: a
   | IPtrAddr (t, p, _, _) -> (p, (NPtr t)) :: a
   | IPtrCopy (t, p, _) -> (p, (NPtr t)) :: a
   | IIf (_, t, f) -> kl (kl a t) f
   | IFor (_, _, _, b) -> kl a b
   | IWhile (_, b) -> kl a b
   | IPtrField (t, q, _, _) -> (q, (NPtr t)) :: a
   | IPtrAddrF (t, q, _, _, _) -> (q, (NPtr t)) :: a
   | ILit (x, s) -> (x, (NLit (length0 s))) :: a
   | IArr (t, o, _, _) -> (o, (NBuf t)) :: a
   | IPtrLoad (t, decl, q, _) -> if decl then (q, (NPtr t)) :: a else a
   | IReadOr (_, b) -> kl a b
   | IGuard (_, b) -> kl a b
   | IRec (_, rt, vals, resv, dst, b) ->
     kl ((resv, (NVar rt)) :: ((dst, (NVar
       rt)) :: (app
                 (map (fun v -> ((fst (fst v)), (NVar (snd (fst v))))) vals)
                 a))) b
   | IRecur (rt, vals, dst) ->
     (dst, (NVar
       rt)) :: (app
                 (map (fun v -> ((fst (fst v)), (NVar (snd (fst v))))) vals)
                 a)
   | IPool (t, o) -> (o, (NBuf t)) :: a
   | IPoolMake (t, p, _, _) -> (p, (NPtr t)) :: a
   | ITextView (x, c, el0) -> (x, (NText (c, el0))) :: a
   | _ -> a)

(** val kinds_list : (string * nk) list -> item list -> (string * nk) list **)

let rec kinds_list a = function
| [] -> a
| x :: r -> kinds_list (kinds_item a x) r

(** val nk_of : (string * nk) list -> string -> nk **)

let nk_of a x =
  match assoc a x with
  | Some k -> k
  | None -> NOther

(** val seqs : stmt list -> stmt -> stmt **)

let seqs l rest =
  fold_right (fun x x0 -> SSeq (x, x0)) rest l

(** val sty : sdecl list -> (string * nk) list -> sx -> ety **)

let sty ss k =
  let buf_t = fun b -> match nk_of k b with
                       | NBuf t -> t
                       | _ -> TyInt in
  let ptr_t = fun p -> match nk_of k p with
                       | NPtr t -> t
                       | _ -> TyInt in
  let var_t = fun x -> match nk_of k x with
                       | NVar t -> t
                       | _ -> TyInt in
  let leaf_t = fun t f ->
    match leaf_of ss t f with
    | Some p -> let (_, l) = p in (match l with
                                   | LS ft -> ft
                                   | _ -> TyInt)
    | None -> TyInt
  in
  let rec sty0 = function
  | XNum _ -> TyInt
  | XChr _ -> TyChar
  | XVar x -> var_t x
  | XDeref p -> ptr_t p
  | XIndex (b, _) ->
    (match nk_of k b with
     | NBuf t -> t
     | NLit _ -> TyChar
     | NText (_, el0) -> el0
     | _ -> TyInt)
  | XArith (_, a, b) -> common_t (sty0 a) (sty0 b)
  | XArrow (p, f) -> leaf_t (ptr_t p) f
  | XIndexF (b, _, f) -> leaf_t (buf_t b) f
  | XDiv (_, a, b) -> common_t (sty0 a) (sty0 b)
  | XFits (_, _, _) -> TyInt
  | XPtrOf _ -> TyInt
  | XNull -> TyInt
  | XSizeof _ -> TyU64
  | XCall (_, _, _) -> TyInt
  | XGet _ -> TyInt
  | XNumT (t, _) -> t
  | XCast (t, _) -> t
  | XSize _ -> TyU64
  | XFlt (f, _) -> if f then TyF32 else TyF64
  | XBit (o, a, b) ->
    (match o with
     | SShl -> prom_t (sty0 a)
     | SShr -> prom_t (sty0 a)
     | _ -> common_t (sty0 a) (sty0 b))
  | XUn (neg, a) -> if neg then common_t TyInt (sty0 a) else prom_t (sty0 a)
  | XIdxOf (_, _) -> TyU64
  | XCond (t, _, _, _) -> t
  | _ -> TyBool
  in sty0

(** val cv : ety -> ety -> expr -> expr **)

let cv src dst e =
  if is_flt_t dst
  then if is_flt_t src
       then if ety_eqb src dst
            then e
            else EFl ((FCvt (f32_t dst)), e, (EConst Zbig.zero))
       else EFl ((FOfInt (f32_t dst)), e, (EConst Zbig.zero))
  else e

(** val fcmp : ety -> (bool -> fop) -> expr -> expr -> expr **)

let fcmp c o a b =
  EFl ((o (f32_t c)), a, b)

(** val stacks : string list -> phys list **)

let stacks n0 =
  app (0 :: ((Stdlib.Int.succ 0) :: ((Stdlib.Int.succ (Stdlib.Int.succ
    0)) :: [])))
    (map (fun n1 ->
      add (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
        0))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))
        n1) (seq 0 (length n0)))

(** val ex : sdecl list -> (string * nk) list -> string list -> sx -> expr **)

let ex ss k n0 =
  let id = fun s -> index_of n0 s in
  let buf_t = fun b -> match nk_of k b with
                       | NBuf t -> t
                       | _ -> TyInt in
  let ptr_t = fun p -> match nk_of k p with
                       | NPtr t -> t
                       | _ -> TyInt in
  let lit_n = fun s ->
    match nk_of k s with
    | NLit n1 -> Z.of_nat (Stdlib.Int.succ n1)
    | _ -> Zbig.zero
  in
  let ar = fun b -> Z.of_nat (arity ss (buf_t b)) in
  let fk = fun t f ->
    match leaf_of ss t f with
    | Some p -> let (k0, _) = p in Z.of_nat k0
    | None -> Zbig.zero
  in
  let first_ptr = fun p ->
    match ptr_t p with
    | TyStruct _ ->
      (match lvs ss (ptr_t p) with
       | [] -> p
       | p0 :: _ -> let (f, _) = p0 in arrow p f)
    | _ -> p
  in
  let rec ex0 e =
    let ca = fun a b ->
      let c = common_t (sty ss k a) (sty ss k b) in
      ((c, (cv (sty ss k a) c (ex0 a))), (cv (sty ss k b) c (ex0 b)))
    in
    (match e with
     | XNum z0 -> EConst z0
     | XChr z0 -> EConst z0
     | XVar x -> EVar (id x)
     | XLt (a, b) ->
       let (p, y) = ca a b in
       let (c, x) = p in
       if is_flt_t c
       then fcmp c (fun x0 -> FLt x0) x y
       else ELt ((ex0 a), (ex0 b))
     | XLe (a, b) ->
       let (p, y) = ca a b in
       let (c, x) = p in
       if is_flt_t c
       then fcmp c (fun x0 -> FLe x0) x y
       else ENot (ELt ((ex0 b), (ex0 a)))
     | XGt (a, b) ->
       let (p, y) = ca a b in
       let (c, x) = p in
       if is_flt_t c
       then fcmp c (fun x0 -> FLt x0) y x
       else ELt ((ex0 b), (ex0 a))
     | XGe (a, b) ->
       let (p, y) = ca a b in
       let (c, x) = p in
       if is_flt_t c
       then fcmp c (fun x0 -> FLe x0) y x
       else ENot (ELt ((ex0 a), (ex0 b)))
     | XEq (a, b) ->
       let (p, y) = ca a b in
       let (c, x) = p in
       if is_flt_t c
       then fcmp c (fun x0 -> FEq x0) x y
       else EAnd ((ENot (ELt ((ex0 a), (ex0 b)))), (ENot (ELt ((ex0 b),
              (ex0 a)))))
     | XNe (a, b) ->
       let (p, y) = ca a b in
       let (c, x) = p in
       if is_flt_t c
       then ENot (fcmp c (fun x0 -> FEq x0) x y)
       else ENot (EAnd ((ENot (ELt ((ex0 a), (ex0 b)))), (ENot (ELt (
              (ex0 b), (ex0 a))))))
     | XAnd (a, b) -> EAnd ((ex0 a), (ex0 b))
     | XNot a -> ENot (ex0 a)
     | XLtSize (a, b) ->
       (match nk_of k b with
        | NText (_, _) ->
          EAnd ((ENot (ELt ((ex0 a), (EConst Zbig.zero)))), (ELt ((ex0 a),
            (EVar (id ((^) b "$n"))))))
        | _ ->
          if is_scalar (buf_t b)
          then EAnd ((ENot (ELt ((ex0 a), (EConst Zbig.zero)))), (ELt
                 ((ex0 a), (ELen (id b)))))
          else EAnd ((ENot (ELt ((ex0 a), (EConst Zbig.zero)))), (ELt ((ELin
                 ((ar b), Zbig.zero, (ex0 a))), (ELen (id b))))))
     | XDeref p -> EDeref (id p)
     | XIndex (b, i) ->
       (match nk_of k b with
        | NText (c, _) ->
          EIndex ((id c), (EAdd ((EAdd ((EVar (id ((^) b "$s"))), (ex0 i))),
            (ELin (((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1)
            Zbig.one)))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))),
            Zbig.zero, (ENot (EAnd ((ENot (ELt ((ex0 i), (EConst
            Zbig.zero)))), (ELt ((ex0 i), (EVar (id ((^) b "$n")))))))))))))
        | _ -> EIndex ((id b), (ex0 i)))
     | XArith (o, a, b) ->
       let t = common_t (sty ss k a) (sty ss k b) in
       if is_flt_t t
       then let (p, y) = ca a b in
            let (c, x) = p in
            EFl
            ((let x0 = f32_t c in
              match o with
              | AAdd -> FAdd x0
              | ASub -> FSub x0
              | AMul -> FMul x0), x, y)
       else if ety_eqb t TyInt
            then EWrap (o, (ex0 a), (ex0 b))
            else EMod ((t_lo t), (t_mod t), (EBin (o, (ex0 a), (ex0 b))))
     | XArrow (p, f) -> EDeref (id (arrow p f))
     | XIndexF (b, i, f) ->
       EIndex ((id b), (ELin ((ar b), (fk (buf_t b) f), (ex0 i))))
     | XNotNull p -> ENotNull (id (first_ptr p))
     | XDiv (m, a, b) ->
       let (p, y) = ca a b in
       let (c, x) = p in
       if is_flt_t c
       then EFl ((FDiv (f32_t c)), x, y)
       else EQuot (m, (ex0 a), (ex0 b))
     | XFits (o, a, b) -> EFits (o, (ex0 a), (ex0 b))
     | XPtrOf p -> EPtrVal (id (first_ptr p))
     | XSizeof s -> EConst (lit_n s)
     | XLtSizeof (a, s) ->
       EAnd ((ENot (ELt ((ex0 a), (EConst Zbig.zero)))), (ELt ((ex0 a),
         (EConst (lit_n s)))))
     | XOr (a, b) -> ENot (EAnd ((ENot (ex0 a)), (ENot (ex0 b))))
     | XGet a -> ex0 a
     | XNumT (_, z0) -> EConst z0
     | XBool b -> EConst (if b then Zbig.one else Zbig.zero)
     | XCast (t, a) ->
       if is_flt_t t
       then cv (sty ss k a) t (ex0 a)
       else if is_flt_t (sty ss k a)
            then EFl ((FToInt ((f32_t (sty ss k a)), (t_lo t), (t_mod t))),
                   (ex0 a), (EConst Zbig.zero))
            else EMod ((t_lo t), (t_mod t), (ex0 a))
     | XSize b ->
       (match nk_of k b with
        | NText (_, _) -> EVar (id ((^) b "$n"))
        | _ ->
          if is_scalar (buf_t b)
          then ELen (id b)
          else EQuot (false, (ELen (id b)), (EConst (ar b))))
     | XFlt (f, t) ->
       EFl ((FLit (f, t)), (EConst Zbig.zero), (EConst Zbig.zero))
     | XBit (o, a, b) ->
       (match o with
        | SAnd -> EBits (BAnd, (ex0 a), (ex0 b))
        | SOr -> EBits (BOr, (ex0 a), (ex0 b))
        | SXor -> EBits (BXor, (ex0 a), (ex0 b))
        | SShl ->
          let t = prom_t (sty ss k a) in
          EMod ((t_lo t), (t_mod t), (EShift (true, (t_bits t), (ex0 a),
          (ex0 b))))
        | SShr ->
          EShift (false, (t_bits (prom_t (sty ss k a))), (ex0 a), (ex0 b)))
     | XUn (neg, a) ->
       if neg
       then let t = common_t TyInt (sty ss k a) in
            if is_flt_t t
            then EFl ((FNeg (f32_t t)), (ex0 a), (EConst Zbig.zero))
            else if ety_eqb t TyInt
                 then EWrap (ASub, (EConst Zbig.zero), (ex0 a))
                 else EMod ((t_lo t), (t_mod t), (EBin (ASub, (EConst
                        Zbig.zero), (ex0 a))))
       else let t = prom_t (sty ss k a) in
            EMod ((t_lo t), (t_mod t), (EBits (BNot, (ex0 a), (EConst
            Zbig.zero))))
     | XIdxOf (o, p) ->
       if Z.eqb (ar o) Zbig.one
       then EIdx ((id o), (id (first_ptr p)))
       else EQuot (false, (EIdx ((id o), (id (first_ptr p)))), (EConst
              (ar o)))
     | XEmpty o -> ENot (ELt ((EConst Zbig.zero), (ELen (id o))))
     | _ -> EConst Zbig.zero)
  in ex0

(** val exc :
    sdecl list -> (string * nk) list -> string list -> ety -> sx -> expr **)

let exc ss k n0 t e =
  cv (sty ss k e) t (ex ss k n0 e)

(** val scratch_phys : int -> phys **)

let scratch_phys d =
  add (Stdlib.Int.succ 0) (Nat.modulo d (Stdlib.Int.succ (Stdlib.Int.succ 0)))

(** val buf_phys : string list -> string -> phys **)

let buf_phys n0 =
  let id = fun s -> index_of n0 s in
  (fun o ->
  add (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    0))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))
    (id o))

(** val fresh_ptr : string list -> pvar **)

let fresh_ptr =
  length

(** val alloc_elem :
    sdecl list -> (string * nk) list -> string list -> ety -> pvar list ->
    string -> sx list -> stmt list **)

let alloc_elem ss k n0 =
  let id = fun s -> index_of n0 s in
  let ptr_t = fun p -> match nk_of k p with
                       | NPtr t -> t
                       | _ -> TyInt in
  let tmp = fun k0 -> id ((^) "$" (string_of_nat k0)) in
  let first_ptr = fun p ->
    match ptr_t p with
    | TyStruct _ ->
      (match lvs ss (ptr_t p) with
       | [] -> p
       | p0 :: _ -> let (f, _) = p0 in arrow p f)
    | _ -> p
  in
  (fun t dst o es ->
  if is_scalar t
  then (match es with
        | [] -> SStop :: []
        | e :: _ ->
          (match dst with
           | [] -> SStop :: []
           | p :: _ -> (SAlloc (p, (id o), (exc ss k n0 t e))) :: []))
  else let lks = map (fun pl -> is_link (snd pl)) (lvs ss t) in
       app
         (map (fun ke -> SAssign ((tmp (fst ke)),
           (if is_self (snd ke)
            then EConst Zbig.zero
            else (match nth_error (lvs ss t) (fst ke) with
                  | Some p ->
                    let (_, l) = p in
                    (match l with
                     | LS ft -> exc ss k n0 ft (snd ke)
                     | _ -> ex ss k n0 (snd ke))
                  | None -> ex ss k n0 (snd ke)))))
           (combine (seq 0 (length es)) es))
         (flat_map (fun kp ->
           let k0 = fst kp in
           (match nth_error lks k0 with
            | Some b ->
              if b
              then (match nth_error es k0 with
                    | Some e ->
                      (match e with
                       | XPtrOf q ->
                         (SAlloc ((snd kp), (id o), (EConst
                           Zbig.zero))) :: ((SLinkStore ((snd kp),
                           (id (first_ptr q)))) :: [])
                       | _ ->
                         if is_self e
                         then (match dst with
                               | [] -> SStop :: []
                               | p0 :: _ ->
                                 (SAlloc ((snd kp), (id o), (EConst
                                   Zbig.zero))) :: ((SLinkStore ((snd kp),
                                   p0)) :: []))
                         else (SAlloc ((snd kp), (id o), (EVar
                                (tmp k0)))) :: [])
                    | None ->
                      (SAlloc ((snd kp), (id o), (EVar (tmp k0)))) :: [])
              else (SAlloc ((snd kp), (id o), (EVar (tmp k0)))) :: []
            | None -> (SAlloc ((snd kp), (id o), (EVar (tmp k0)))) :: []))
           (combine (seq 0 (length dst)) dst)))

(** val pids : sdecl list -> string list -> ety -> string -> pvar list **)

let pids ss n0 =
  let id = fun s -> index_of n0 s in (fun t p -> map id (ptr_names ss t p))

(** val fresh_ids : sdecl list -> string list -> ety -> pvar list **)

let fresh_ids ss n0 t =
  repeat (fresh_ptr n0) (arity ss t)

(** val load : sdecl list -> string list -> ety -> string -> expr -> stmt **)

let load ss n0 =
  let id = fun s -> index_of n0 s in
  (fun t q src ->
  if is_scalar t
  then SPtrLoad ((id q), src, (stacks n0))
  else SIf (src,
         (seqs
           (map (fun kp -> SPtrLoad ((snd kp), (EAdd (src, (EConst
             (Z.of_nat (fst kp))))), (stacks n0)))
             (combine (seq 0 (arity ss t)) (pids ss n0 t q))) SSkip),
         (seqs (map (fun x -> SNull x) (pids ss n0 t q)) SSkip)))

(** val el_item :
    sdecl list -> (string * nk) list -> string list -> int -> item -> (int ->
    stmt) -> stmt **)

let el_item ss k n0 =
  let id = fun s -> index_of n0 s in
  let buf_t = fun b -> match nk_of k b with
                       | NBuf t -> t
                       | _ -> TyInt in
  let ptr_t = fun p -> match nk_of k p with
                       | NPtr t -> t
                       | _ -> TyInt in
  let ar = fun b -> Z.of_nat (arity ss (buf_t b)) in
  let fk = fun t f ->
    match leaf_of ss t f with
    | Some p -> let (k0, _) = p in Z.of_nat k0
    | None -> Zbig.zero
  in
  let tmp = fun k0 -> id ((^) "$" (string_of_nat k0)) in
  let var_t = fun x -> match nk_of k x with
                       | NVar t -> t
                       | _ -> TyInt in
  let leaf_t = fun t f ->
    match leaf_of ss t f with
    | Some p -> let (_, l) = p in (match l with
                                   | LS ft -> ft
                                   | _ -> TyInt)
    | None -> TyInt
  in
  let first_ptr = fun p ->
    match ptr_t p with
    | TyStruct _ ->
      (match lvs ss (ptr_t p) with
       | [] -> p
       | p0 :: _ -> let (f, _) = p0 in arrow p f)
    | _ -> p
  in
  let link_leaf = fun t f ->
    match leaf_of ss t f with
    | Some p ->
      let (_, l) = p in (match l with
                         | LL (_, _, _) -> true
                         | _ -> false)
    | None -> false
  in
  let rec el_item0 d it rest =
    let el_list =
      let rec el_list d0 = function
      | [] -> SSkip
      | x :: r -> el_item0 d0 x (fun d' -> el_list d' r)
      in el_list
    in
    (match it with
     | IScope o -> SOwner ((id o), KRegion, 0, (rest d))
     | IScratch o ->
       SOwner ((id o), KRegion, (scratch_phys (Stdlib.Int.succ d)),
         (rest (Stdlib.Int.succ d)))
     | IBuf (_, o) -> SOwner ((id o), KBuffer, (buf_phys n0 o), (rest d))
     | IVar (t, x, e) ->
       SSeq ((SAssign ((id x), (exc ss k n0 t e))), (rest d))
     | ISet (x, e) ->
       SSeq ((SAssign ((id x), (exc ss k n0 (var_t x) e))), (rest d))
     | IRead x ->
       SSeq ((SInput (id x)), (seqs (rnorm (var_t x) (id x)) (rest d)))
     | IArith (op, x, a, b) ->
       SSeq ((SAssign ((id x), (EArith (op, (ex ss k n0 a),
         (ex ss k n0 b))))), (rest d))
     | IPtrNull (t, p) ->
       seqs (map (fun x -> SNull x) (pids ss n0 t p)) (rest d)
     | IPtrMake (t, p, o, es) ->
       seqs (alloc_elem ss k n0 t (pids ss n0 t p) o es) (rest d)
     | IPush (o, es) ->
       seqs (alloc_elem ss k n0 (buf_t o) (fresh_ids ss n0 (buf_t o)) o es)
         (rest d)
     | IPtrAddr (t, p, o, i) ->
       if is_scalar t
       then SSeq ((SAddr ((id p), (id o), (ex ss k n0 i))), (rest d))
       else seqs
              (map (fun kp -> SAddr ((snd kp), (id o), (ELin ((ar o),
                (Z.of_nat (fst kp)), (ex ss k n0 i)))))
                (combine (seq 0 (arity ss t)) (pids ss n0 t p))) (rest d)
     | IPtrCopy (t, p, q) ->
       seqs
         (map (fun pq -> SCopy ((fst pq), (snd pq)))
           (combine (pids ss n0 t p) (pids ss n0 t q))) (rest d)
     | IPtrSet (t, p, q) ->
       seqs
         (map (fun pq -> SCopy ((fst pq), (snd pq)))
           (combine (pids ss n0 t p) (pids ss n0 t q))) (rest d)
     | IPtrSetNull (t, p) ->
       seqs (map (fun x -> SNull x) (pids ss n0 t p)) (rest d)
     | IStore (p, e) ->
       SSeq ((SStore ((id p), (exc ss k n0 (ptr_t p) e))), (rest d))
     | IWrite (o, i, e) ->
       (match nk_of k o with
        | NText (c, el0) ->
          SSeq ((SWriteIdx ((id c), (EAdd ((EAdd ((EVar (id ((^) o "$s"))),
            (ex ss k n0 i))), (ELin (((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1)
            Zbig.one)))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))),
            Zbig.zero, (ENot (EAnd ((ENot (ELt ((ex ss k n0 i), (EConst
            Zbig.zero)))), (ELt ((ex ss k n0 i), (EVar
            (id ((^) o "$n")))))))))))), (exc ss k n0 el0 e))), (rest d))
        | _ ->
          SSeq ((SWriteIdx ((id o), (ex ss k n0 i),
            (exc ss k n0 (buf_t o) e))), (rest d)))
     | ITrunc (o, n1) ->
       if is_scalar (buf_t o)
       then SSeq ((STruncate ((id o), (ex ss k n0 n1))), (rest d))
       else SSeq ((STruncate ((id o), (ELin ((ar o), Zbig.zero,
              (ex ss k n0 n1))))), (rest d))
     | IClear o -> SSeq ((STruncate ((id o), (EConst Zbig.zero))), (rest d))
     | IIf (c, t, f) ->
       SSeq ((SIf ((ex ss k n0 c), (el_list d t), (el_list d f))), (rest d))
     | IFor (k0, n1, _, body) ->
       SSeq ((SSeq ((SAssign ((id k0), (EConst Zbig.zero))), (SWhile ((ELt
         ((EVar (id k0)), (ex ss k n0 n1))), (SSeq ((el_list d body),
         (SAssign ((id k0), (EAdd ((EVar (id k0)), (EConst
         Zbig.one))))))))))), (rest d))
     | IWhile (c, body) ->
       SSeq ((SWhile ((ex ss k n0 c), (el_list d body))), (rest d))
     | IArrowSet (p, f, e) ->
       (match e with
        | XPtrOf q ->
          if link_leaf (ptr_t p) f
          then SSeq ((SLinkStore ((id (arrow p f)), (id (first_ptr q)))),
                 (rest d))
          else SSeq ((SStore ((id (arrow p f)), (ex ss k n0 e))), (rest d))
        | _ ->
          SSeq ((SStore ((id (arrow p f)),
            (exc ss k n0 (leaf_t (ptr_t p) f) e))), (rest d)))
     | IWriteF (o, i, f, e) ->
       (match e with
        | XPtrOf q ->
          if link_leaf (buf_t o) f
          then SSeq ((SAddr ((fresh_ptr n0), (id o), (ELin ((ar o),
                 (fk (buf_t o) f), (ex ss k n0 i))))), (SSeq ((SLinkStore
                 ((fresh_ptr n0), (id (first_ptr q)))), (rest d))))
          else SSeq ((SWriteIdx ((id o), (ELin ((ar o), (fk (buf_t o) f),
                 (ex ss k n0 i))), (ex ss k n0 e))), (rest d))
        | _ ->
          SSeq ((SWriteIdx ((id o), (ELin ((ar o), (fk (buf_t o) f),
            (ex ss k n0 i))), (exc ss k n0 (leaf_t (buf_t o) f) e))),
            (rest d)))
     | IPtrField (t, q, p, f) ->
       if is_scalar t
       then SSeq ((SIf ((EDeref (id (arrow p f))), SSkip, SSkip)), (SSeq
              ((SCopy ((id q), (id (arrow p f)))), (rest d))))
       else let subs = sub_leaves (lvs ss (ptr_t p)) f 0 in
            seqs
              (map (fun ks -> SIf ((EDeref
                (id (arrow p ((^) f ((^) "." (snd ks)))))), SSkip, SSkip))
                subs)
              (seqs
                (map (fun ks -> SCopy ((id (arrow q (snd ks))),
                  (id (arrow p ((^) f ((^) "." (snd ks))))))) subs) (rest d))
     | IPtrAddrF (t, q, o, i, f) ->
       if is_scalar t
       then SSeq ((SAddr ((id q), (id o), (ELin ((ar o), (fk (buf_t o) f),
              (ex ss k n0 i))))), (rest d))
       else let subs = sub_leaves (lvs ss (buf_t o)) f 0 in
            seqs
              (map (fun ks -> SAddr ((id (arrow q (snd ks))), (id o), (ELin
                ((ar o), (Z.of_nat (fst ks)), (ex ss k n0 i))))) subs)
              (rest d)
     | ILit (x, s) ->
       SOwner ((id x), KBuffer, (buf_phys n0 x),
         (seqs
           (map (fun z0 -> SAlloc ((fresh_ptr n0), (id x), (EConst z0)))
             (app (codes s) (Zbig.zero :: []))) (rest d)))
     | IArr (t, x, n1, es) ->
       SOwner ((id x), KBuffer, (buf_phys n0 x),
         (seqs
           (map (fun e -> SAlloc ((fresh_ptr n0), (id x), (exc ss k n0 t e)))
             (app es (repeat (zero_of t) (sub n1 (length es))))) (rest d)))
     | IPtrLoad (t, _, q, src) ->
       SSeq ((load ss n0 t q (ex ss k n0 src)), (rest d))
     | IReadOr (x, fb) ->
       SSeq ((SInputOr ((id x), (el_list d fb))),
         (seqs (rnorm (var_t x) (id x)) (rest d)))
     | IGuard (c, fb) ->
       SSeq ((SIf ((ex ss k n0 c), (el_list d fb), SSkip)), (rest d))
     | IRec (pfx, _, vals, resv, dst, body) ->
       SSeq ((SCallF
         ((map id
            (filter
              ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
                pfx) n0)),
         (map (fun v -> ((id (fst (fst v))),
           (exc ss k n0 (snd (fst v)) (snd v)))) vals), (id resv), (id dst),
         (el_list d body))), (rest d))
     | IRecur (_, vals, dst) ->
       SSeq ((SRecur
         ((map (fun v -> ((id (fst (fst v))),
            (exc ss k n0 (snd (fst v)) (snd v)))) vals), (id dst))), 
         (rest d))
     | IPool (_, o) ->
       SOwner ((id o), KBuffer, (buf_phys n0 o), (SOwner ((id ((^) o "$f")),
         KBuffer, (buf_phys n0 ((^) o "$f")), (rest d))))
     | IPoolMake (t, p, o, es) ->
       let f = id ((^) o "$f") in
       let k0 = id ((^) p "$k") in
       let lk0 = lvs ss t in
       let leafk = fun j ->
         if is_scalar t then Some (LS t) else option_map snd (nth_error lk0 j)
       in
       let top = EAdd ((ELen f), (EConst (Zbig.neg Zbig.one))) in
       let inr = EAnd ((ENot (ELt ((EVar k0), (EConst Zbig.zero)))), (ELt
         ((ELin ((ar o), (Z.sub (ar o) Zbig.one), (EVar k0))), (ELen
         (id o)))))
       in
       let tmps =
         map (fun je -> SAssign ((tmp (fst je)),
           (match leafk (fst je) with
            | Some l ->
              (match l with
               | LS ft -> exc ss k n0 ft (snd je)
               | _ -> ex ss k n0 (snd je))
            | None -> ex ss k n0 (snd je)))) (combine (seq 0 (length es)) es)
       in
       let ps = pids ss n0 t p in
       let addrs =
         if is_scalar t
         then (SAddr ((id p), (id o), (EVar k0))) :: []
         else map (fun jp -> SAddr ((snd jp), (id o), (ELin ((ar o),
                (Z.of_nat (fst jp)), (EVar k0)))))
                (combine (seq 0 (arity ss t)) ps)
       in
       let writes0 =
         map (fun jp ->
           match leafk (fst jp) with
           | Some l ->
             (match l with
              | LL (_, _, _) ->
                (match nth_error es (fst jp) with
                 | Some s ->
                   (match s with
                    | XPtrOf q -> SLinkStore ((snd jp), (id (first_ptr q)))
                    | _ -> SStore ((snd jp), (EVar (tmp (fst jp)))))
                 | None -> SStore ((snd jp), (EVar (tmp (fst jp)))))
              | _ -> SStore ((snd jp), (EVar (tmp (fst jp)))))
           | None -> SStore ((snd jp), (EVar (tmp (fst jp)))))
           (combine (seq 0 (length ps)) ps)
       in
       SSeq ((SIf ((ELt ((EConst Zbig.zero), (ELen f))),
       (seqs ((SAssign (k0, (EIndex (f, top)))) :: ((STruncate (f,
         top)) :: (app tmps ((SIf (inr, SSkip,
                    SStop)) :: (app addrs writes0))))) SSkip),
       (seqs (alloc_elem ss k n0 t ps o es) SSkip))), (rest d))
     | IFree (o, a) ->
       let j = id ((^) o "$j") in
       let v =
         match a with
         | AExp e -> ex ss k n0 e
         | AName p -> ex ss k n0 (XIdxOf (o, p))
         | ANull -> EConst (Zbig.neg Zbig.one)
       in
       let inr = EAnd ((ENot (ELt ((EVar j), (EConst Zbig.zero)))), (ELt
         ((ELin ((ar o), (Z.sub (ar o) Zbig.one), (EVar j))), (ELen (id o)))))
       in
       SSeq ((SAssign (j, v)), (SSeq ((SIf (inr, SSkip, SStop)), (SSeq
       ((SAlloc ((fresh_ptr n0), (id ((^) o "$f")), (EVar j))), (rest d))))))
     | ITextView (_, _, _) -> rest d
     | ICheck c -> SSeq ((SIf ((ex ss k n0 c), SSkip, SStop)), (rest d))
     | _ -> SStop)
  in el_item0

(** val el :
    sdecl list -> (string * nk) list -> string list -> int -> item list ->
    stmt **)

let rec el ss k n0 d = function
| [] -> SSkip
| x :: r -> el_item ss k n0 d x (fun d' -> el ss k n0 d' r)

(** val elab_root : file -> fn -> stmt **)

let elab_root f rt =
  match inline_root f rt with
  | Some b ->
    let n0 = names f rt in
    let ps =
      flat_map (fun p -> match p with
                         | PVal (t, x) -> (x, t) :: []
                         | _ -> []) rt.fn_params
    in
    let k = kinds_list (map (fun xt -> ((fst xt), (NVar (snd xt)))) ps) b in
    fold_right (fun p s -> SSeq ((SInput (index_of n0 (fst p))),
      (seqs (rnorm (snd p) (index_of n0 (fst p))) s)))
      (el f.fl_structs k n0 0 b) ps
  | None -> SStop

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

type env = (string * tag) list

(** val lookup_tag : env -> string -> tag option **)

let lookup_tag =
  assoc

(** val int_max : Zbig.t **)

let int_max =
  ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    ((fun p -> Zbig.succ (Zbig.shift_left p 1))
    Zbig.one))))))))))))))))))))))))))))))

(** val is_int : env -> string -> bool **)

let is_int g x =
  match lookup_tag g x with
  | Some t ->
    (match t with
     | TVar t0 -> (match t0 with
                   | TyInt -> true
                   | _ -> false)
     | TLoop -> true
     | _ -> false)
  | None -> false

(** val var_ty : env -> string -> ety option **)

let var_ty g x =
  match lookup_tag g x with
  | Some t0 -> (match t0 with
                | TVar t -> Some t
                | _ -> None)
  | None -> None

(** val buf_ty : env -> string -> ety option **)

let buf_ty g o =
  match lookup_tag g o with
  | Some t0 ->
    (match t0 with
     | TOwn (k, t) -> (match k with
                       | KRegion -> None
                       | KBuffer -> Some t)
     | _ -> None)
  | None -> None

(** val is_buf_name : env -> string -> bool **)

let is_buf_name g o =
  match buf_ty g o with
  | Some _ -> true
  | None -> false

(** val is_text : env -> string -> bool **)

let is_text g x =
  match lookup_tag g x with
  | Some t -> (match t with
               | TText _ -> true
               | _ -> false)
  | None -> false

(** val pool_ty : env -> string -> ety option **)

let pool_ty g o =
  match lookup_tag g o with
  | Some t0 -> (match t0 with
                | TPool t -> Some t
                | _ -> None)
  | None -> None

(** val is_region : env -> string -> bool **)

let is_region g o =
  match lookup_tag g o with
  | Some t ->
    (match t with
     | TOwn (k, _) -> (match k with
                       | KRegion -> true
                       | KBuffer -> false)
     | _ -> false)
  | None -> false

(** val ptr_tag : env -> string -> ((bool * bool) * ety) option **)

let ptr_tag g p =
  match lookup_tag g p with
  | Some t0 ->
    (match t0 with
     | TPtr (nn, ro, t) -> Some ((nn, ro), t)
     | _ -> None)
  | None -> None

(** val is_lit : env -> string -> bool **)

let is_lit g s =
  match lookup_tag g s with
  | Some t -> (match t with
               | TLit _ -> true
               | _ -> false)
  | None -> false

(** val slots_ty : env -> string -> ety option **)

let slots_ty g o =
  match lookup_tag g o with
  | Some t0 -> (match t0 with
                | TPool t -> Some t
                | _ -> buf_ty g o)
  | None -> buf_ty g o

(** val char_ok : Zbig.t -> bool **)

let char_ok z0 =
  (&&)
    ((&&)
      ((&&)
        (Z.leb ((fun p -> Zbig.shift_left p 1)
          ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
          ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
          Zbig.one))))) z0)
        (Z.leb z0 ((fun p -> Zbig.shift_left p 1)
          ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.succ (Zbig.shift_left p 1)) Zbig.one))))))))
      (negb
        (Z.eqb z0 ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
          Zbig.one))))))))
    (negb
      (Z.eqb z0 ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.succ (Zbig.shift_left p 1))
        ((fun p -> Zbig.succ (Zbig.shift_left p 1))
        ((fun p -> Zbig.succ (Zbig.shift_left p 1))
        ((fun p -> Zbig.shift_left p 1) Zbig.one))))))))

(** val str_ok : string -> bool **)

let str_ok s =
  forallb (fun z0 ->
    (&&)
      ((&&)
        ((&&)
          ((&&)
            (Z.leb ((fun p -> Zbig.shift_left p 1)
              ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
              ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
              Zbig.one))))) z0)
            (Z.leb z0 ((fun p -> Zbig.shift_left p 1)
              ((fun p -> Zbig.succ (Zbig.shift_left p 1))
              ((fun p -> Zbig.succ (Zbig.shift_left p 1))
              ((fun p -> Zbig.succ (Zbig.shift_left p 1))
              ((fun p -> Zbig.succ (Zbig.shift_left p 1))
              ((fun p -> Zbig.succ (Zbig.shift_left p 1)) Zbig.one))))))))
          (negb
            (Z.eqb z0 ((fun p -> Zbig.shift_left p 1)
              ((fun p -> Zbig.succ (Zbig.shift_left p 1))
              ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
              ((fun p -> Zbig.shift_left p 1) Zbig.one))))))))
        (negb
          (Z.eqb z0 ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.succ (Zbig.shift_left p 1))
            ((fun p -> Zbig.succ (Zbig.shift_left p 1))
            ((fun p -> Zbig.succ (Zbig.shift_left p 1))
            ((fun p -> Zbig.shift_left p 1) Zbig.one)))))))))
      (negb
        (Z.eqb z0 ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.succ (Zbig.shift_left p 1))
          ((fun p -> Zbig.succ (Zbig.shift_left p 1)) Zbig.one))))))))
    (codes s)

(** val numeric : ety option -> bool **)

let numeric = function
| Some t -> is_num_t t
| None -> false

(** val flt_exact : Zbig.t -> bool **)

let flt_exact z0 =
  let a = Z.abs z0 in
  (||)
    (Z.leb a ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
      Zbig.one)))))))))))))))))))))))))
    ((&&)
      (Z.leb a ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
        ((fun p -> Zbig.shift_left p 1)
        Zbig.one)))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))
      (Z.eqb a (Z.pow ((fun p -> Zbig.shift_left p 1) Zbig.one) (Z.log2 a))))

(** val fin_fits : ety -> Zbig.t -> Zbig.t -> bool **)

let fin_fits t lo hi =
  (&&)
    ((&&) ((&&) (is_num_t t) (negb (ety_eqb t TyChar))) (Z.leb (t_lo t) lo))
    (if Z.ltb Zbig.zero hi
     then Z.leb (Z.sub hi Zbig.one)
            (Z.sub (Z.add (t_lo t) (t_mod t)) Zbig.one)
     else true)

(** val bound_val : sx -> Zbig.t option **)

let bound_val = function
| XNum z0 -> Some z0
| XNumT (_, z0) -> Some z0
| XFlt (_, t) -> int_of_flit t
| _ -> None

(** val calls_of_sx : sx -> string list **)

let rec calls_of_sx = function
| XLt (a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XLe (a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XGt (a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XGe (a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XEq (a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XNe (a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XAnd (a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XNot a -> calls_of_sx a
| XLtSize (a, _) -> calls_of_sx a
| XIndex (_, a) -> calls_of_sx a
| XArith (_, a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XIndexF (_, a, _) -> calls_of_sx a
| XDiv (_, a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XFits (_, a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XLtSizeof (a, _) -> calls_of_sx a
| XOr (a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XCall (_, g, args) ->
  app (if (||) ((=) g "$list") ((=) g "$recat") then [] else g :: [])
    (flat_map calls_of_sx args)
| XGet a -> calls_of_sx a
| XCast (_, a) -> calls_of_sx a
| XBit (_, a, b) -> app (calls_of_sx a) (calls_of_sx b)
| XUn (_, a) -> calls_of_sx a
| XCond (_, c, a, b) ->
  app (calls_of_sx c) (app (calls_of_sx a) (calls_of_sx b))
| _ -> []

(** val calls_of_arg : arg -> string list **)

let calls_of_arg = function
| AExp e -> calls_of_sx e
| _ -> []

(** val uses_item :
    item -> ((string list * (string * string) list) * string list) option **)

let rec uses_item x =
  let ul =
    let rec ul = function
    | [] -> Some (([], []), [])
    | y :: r ->
      (match uses_item y with
       | Some p ->
         let (p0, c1) = p in
         let (a1, b1) = p0 in
         (match ul r with
          | Some p1 ->
            let (p2, c2) = p1 in
            let (a2, b2) = p2 in
            Some (((app a1 a2), (app b1 b2)), (app c1 c2))
          | None -> None)
       | None -> None)
    in ul
  in
  let ex0 = fun l -> Some (((flat_map calls_of_sx l), []), []) in
  let plus = fun u fs ->
    match u with
    | Some p ->
      let (p0, c) = p in let (a, b) = p0 in Some (((app fs a), b), c)
    | None -> None
  in
  (match x with
   | IVar (_, _, e) -> ex0 (e :: [])
   | ISet (_, e) -> ex0 (e :: [])
   | IArith (_, _, a, c) -> ex0 (a :: (c :: []))
   | IPtrMake (_, _, _, es) -> ex0 es
   | IPush (_, es) -> ex0 es
   | IPtrAddr (_, _, _, e) -> ex0 (e :: [])
   | IStore (_, e) -> ex0 (e :: [])
   | IWrite (_, a, c) -> ex0 (a :: (c :: []))
   | ITrunc (_, e) -> ex0 (e :: [])
   | IIf (c, t, f) ->
     plus
       (match ul t with
        | Some p ->
          let (p0, c1) = p in
          let (a1, b1) = p0 in
          (match ul f with
           | Some p1 ->
             let (p2, c2) = p1 in
             let (a2, b2) = p2 in
             Some (((app a1 a2), (app b1 b2)), (app c1 c2))
           | None -> None)
        | None -> None) (calls_of_sx c)
   | IFor (_, n0, _, bd) -> plus (ul bd) (calls_of_sx n0)
   | IWhile (_, _) -> None
   | IArrowSet (_, _, e) -> ex0 (e :: [])
   | IWriteF (_, a, _, c) -> ex0 (a :: (c :: []))
   | IPtrAddrF (_, _, _, e, _) -> ex0 (e :: [])
   | ILocal (st, _, args) ->
     Some (((flat_map calls_of_arg args), []), (st :: []))
   | ICall (_, c, _, args) ->
     (match c with
      | CFree g -> Some (((g :: (flat_map calls_of_arg args)), []), [])
      | CMeth (st, _, m) ->
        Some (((flat_map calls_of_arg args), ((st, m) :: [])), []))
   | IDivCk (_, _, e, _) -> ex0 (e :: [])
   | IPtrLoad (_, _, _, e) -> ex0 (e :: [])
   | IIsland (_, _, _) -> None
   | IPool (_, _) -> None
   | IPoolMake (_, _, _, es) -> ex0 es
   | IFree (_, a) ->
     (match a with
      | AExp e -> ex0 (e :: [])
      | _ -> Some (([], []), []))
   | IRecBuf (_, _) -> None
   | IRecPush (_, _, _, _) -> None
   | IForEach (_, _, _, _, _) -> None
   | _ -> Some (([], []), []))

(** val uses_block :
    item list -> ((string list * (string * string) list) * string list) option **)

let uses_block b =
  uses_item (IIf ((XNum Zbig.one), b, []))

(** val terminates : sdecl list -> fn list -> int -> item list -> bool **)

let rec terminates ss fs fuel b =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> false)
    (fun fu ->
    match uses_block b with
    | Some p ->
      let (p0, sts) = p in
      let (fs0, ms) = p0 in
      (&&)
        ((&&)
          (forallb (fun g ->
            match find_fn fs g with
            | Some h -> terminates ss fs fu (app h.fn_body (ret_items ss h))
            | None -> false) fs0)
          (forallb (fun sm ->
            match find_method ss (fst sm) (snd sm) with
            | Some h -> terminates ss fs fu (app h.fn_body (ret_items ss h))
            | None -> false) ms))
        (forallb (fun st ->
          forallb (fun so ->
            match find_struct ss (snd so) with
            | Some d ->
              (&&)
                (match d.sd_ctor with
                 | Some c -> terminates ss fs fu c.fn_body
                 | None -> true)
                (match d.sd_dtor with
                 | Some bd -> terminates ss fs fu bd
                 | None -> true)
            | None -> false) (("", st) :: (objs (sfuel ss) ss st))) sts)
    | None -> false)
    fuel

(** val pure_fn :
    sdecl list -> fn list -> string -> (ety list * ety) option **)

let pure_fn ss fs g =
  match find_fn fs g with
  | Some h ->
    let pts =
      map (fun p -> match p with
                    | PVal (t, _) -> Some t
                    | _ -> None) h.fn_params
    in
    if (&&)
         (forallb (fun o -> match o with
                            | Some _ -> true
                            | None -> false) pts)
         (terminates ss fs
           (add
             (mul (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0)))
               (add (length fs) (length ss))) (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ 0))))
           (app h.fn_body (ret_items ss h)))
    then (match h.fn_kind with
          | FVal t ->
            if (||) (is_arith_t t) (ety_eqb t TyBool)
            then Some
                   ((flat_map (fun o ->
                      match o with
                      | Some t0 -> t0 :: []
                      | None -> []) pts), t)
            else None
          | _ -> None)
    else None
  | None -> None

(** val rec_args_ok2 : param list -> param list -> arg list -> bool **)

let rec_args_ok2 cps ps args =
  let passed =
    flat_map (fun pa ->
      let (y0, y1) = pa in
      (match y0 with
       | PVal (_, _) -> []
       | PRef (_, _) ->
         (match y1 with
          | AExp _ -> []
          | AName y -> y :: []
          | ANull -> [])
       | PBuf (_, _) -> (match y1 with
                         | AName y -> y :: []
                         | _ -> [])
       | PPool (_, _) -> (match y1 with
                          | AName y -> y :: []
                          | _ -> [])
       | _ -> [])) (combine ps args)
  in
  (&&)
    ((&&) ((=) (length passed) (length (ref_params cps)))
      (forallb (fun xy -> (=) (fst xy) (snd xy))
        (combine passed (ref_params cps))))
    (forallb (fun pa ->
      let (y, y0) = pa in
      (match y with
       | PVal (_, _) -> (match y0 with
                         | AExp _ -> true
                         | _ -> false)
       | PRef (_, _) -> (match y0 with
                         | AName _ -> true
                         | _ -> false)
       | PBuf (_, _) -> (match y0 with
                         | AName _ -> true
                         | _ -> false)
       | PPool (_, _) -> (match y0 with
                          | AName _ -> true
                          | _ -> false)
       | _ -> false)) (combine ps args))

(** val rec_args_ok : param list -> arg list -> bool **)

let rec_args_ok ps args =
  forallb (fun pa ->
    match fst pa with
    | PVal (_, _) -> (match snd pa with
                      | AExp _ -> true
                      | _ -> false)
    | PRef (_, x) -> (match snd pa with
                      | AName y -> (=) x y
                      | _ -> false)
    | PBuf (_, x) -> (match snd pa with
                      | AName y -> (=) x y
                      | _ -> false)
    | PPool (_, x) -> (match snd pa with
                       | AName y -> (=) x y
                       | _ -> false)
    | _ -> false) (combine ps args)

(** val no_open_owner : (string * tag) list -> bool **)

let rec no_open_owner = function
| [] -> true
| p :: r ->
  let (x, t) = p in
  if (=) x "$fn"
  then true
  else (match t with
        | TOwn (_, _) -> false
        | TLit _ -> false
        | _ -> no_open_owner r)

(** val str_list_eqb : string list -> string list -> bool **)

let rec str_list_eqb a b =
  match a with
  | [] -> (match b with
           | [] -> true
           | _ :: _ -> false)
  | x :: a' ->
    (match b with
     | [] -> false
     | y :: b' -> (&&) ((=) x y) (str_list_eqb a' b'))

(** val handler_ok : item -> bool **)

let rec handler_ok it =
  let hl =
    let rec hl = function
    | [] -> true
    | x :: r -> (&&) (handler_ok x) (hl r)
    in hl
  in
  (match it with
   | IScope _ -> false
   | IScratch _ -> false
   | IRead _ -> false
   | IArith (_, _, _, _) -> false
   | IPtrMake (_, _, _, _) -> false
   | IPush (_, _) -> false
   | IIf (_, t, f) -> (&&) (hl t) (hl f)
   | IFor (_, _, _, b) -> hl b
   | IWhile (_, b) -> hl b
   | ILocal (_, _, _) -> false
   | ICall (_, _, d, _) -> (match d with
                            | DBool -> false
                            | _ -> true)
   | IFail -> false
   | IDivCk (_, _, _, _) -> false
   | ILit (_, _) -> false
   | IArr (_, _, _, _) -> false
   | IReadOr (_, _) -> false
   | IGuard (_, b) -> hl b
   | IIsland (_, _, _) -> false
   | IRec (_, _, _, _, _, _) -> false
   | IRecur (_, _, _) -> false
   | IPool (_, _) -> false
   | IPoolMake (_, _, _, _) -> false
   | IRecBuf (_, _) -> false
   | IRecPush (_, _, _, _) -> false
   | IForEach (_, _, _, _, _) -> false
   | ITextView (_, _, _) -> false
   | _ -> true)

(** val rec_item_ok : item -> bool **)

let rec rec_item_ok it =
  let rl =
    let rec rl = function
    | [] -> true
    | x :: r -> (&&) (rec_item_ok x) (rl r)
    in rl
  in
  (match it with
   | IPtrNull (_, _) -> false
   | IPtrMake (_, _, _, _) -> false
   | IPtrAddr (_, _, _, _) -> false
   | IPtrCopy (_, _, _) -> false
   | IPtrSet (_, _, _) -> false
   | IPtrSetNull (_, _) -> false
   | IIf (_, t, f) -> (&&) (rl t) (rl f)
   | IFor (_, _, _, b) -> rl b
   | IWhile (_, b) -> rl b
   | IPtrField (_, _, _, _) -> false
   | IPtrAddrF (_, _, _, _, _) -> false
   | ILocal (_, _, _) -> false
   | ICall (_, _, d, _) ->
     (match d with
      | DPtr (_, _) -> false
      | DPtrSet (_, _) -> false
      | DObj (_, _) -> false
      | DObjSet (_, _) -> false
      | _ -> true)
   | IPtrLoad (_, _, _, _) -> false
   | IObjCopy (_, _, _) -> false
   | IObjSet (_, _, _) -> false
   | IPool (_, _) -> false
   | IPoolMake (_, _, _, _) -> false
   | IFree (_, _) -> false
   | IRecBuf (_, _) -> false
   | IRecPush (_, _, _, _) -> false
   | IForEach (_, _, _, _, _) -> false
   | _ -> true)

(** val writes : string -> item -> bool **)

let rec writes x it =
  let wl =
    let rec wl = function
    | [] -> false
    | y :: r -> (||) (writes x y) (wl r)
    in wl
  in
  let named = fun args ->
    existsb (fun a -> match a with
                      | AName y -> (=) x y
                      | _ -> false) args
  in
  (match it with
   | IVar (_, y, _) -> (=) x y
   | ISet (y, _) -> (=) x y
   | IRead y -> (=) x y
   | IArith (_, y, _, _) -> (=) x y
   | IIf (_, t, f) -> (||) (wl t) (wl f)
   | IFor (_, _, _, b) -> wl b
   | IWhile (_, b) -> wl b
   | ILocal (_, _, args) -> named args
   | ICall (_, _, d, args) ->
     (||) (named args)
       (match d with
        | DVar (_, y) -> (=) x y
        | DAuto y -> (=) x y
        | DSet y -> (=) x y
        | _ -> false)
   | IDivCk (_, y, _, _) -> (=) x y
   | IReadOr (y, _) -> (=) x y
   | IGuard (_, b) -> wl b
   | IIsland (_, ds, os) -> existsb ((=) x) (app ds os)
   | IRec (_, _, _, _, _, b) -> wl b
   | IRecur (_, _, y) -> (=) x y
   | IForEach (_, _, _, hs, dflt) ->
     (||)
       (let rec hb = function
        | [] -> false
        | p :: r -> let (_, b) = p in (||) (wl b) (hb r)
        in hb hs) (match dflt with
                   | Some b -> wl b
                   | None -> false)
   | _ -> false)

(** val has_dot : string -> bool **)

let has_dot x =
  match index 0 "." x with
  | Some _ -> true
  | None -> false

(** val ty : sdecl list -> fn list -> env -> sx -> ety option **)

let ty ss fs =
  let leafv = fun t f ->
    match leaf_of ss t f with
    | Some p -> let (_, l) = p in (match l with
                                   | LS ft -> Some ft
                                   | _ -> None)
    | None -> None
  in
  let rec ty0 g e =
    let bin = fun a b res0 ->
      match ty0 g a with
      | Some ta ->
        (match ty0 g b with
         | Some tb ->
           if (&&) (is_arith_t ta) (is_arith_t tb)
           then let c = common_t ta tb in
                if (&&) (opnd_ok ta a c) (opnd_ok tb b c)
                then Some (res0 c)
                else None
           else None
         | None -> None)
      | None -> None
    in
    let ints = fun a b ->
      match ty0 g a with
      | Some ta ->
        (match ty0 g b with
         | Some tb ->
           if (&&) (is_num_t ta) (is_num_t tb)
           then bin a b (fun c -> c)
           else None
         | None -> None)
      | None -> None
    in
    let cnd = fun a ->
      match ty0 g a with
      | Some t -> negb (is_flt_t t)
      | None -> false
    in
    (match e with
     | XNum z0 -> if Z.leb (Z.abs z0) int_max then Some TyInt else None
     | XChr z0 -> if char_ok z0 then Some TyChar else None
     | XVar x -> if is_int g x then Some TyInt else var_ty g x
     | XLt (a, b) -> bin a b (fun _ -> TyBool)
     | XLe (a, b) -> bin a b (fun _ -> TyBool)
     | XGt (a, b) -> bin a b (fun _ -> TyBool)
     | XGe (a, b) -> bin a b (fun _ -> TyBool)
     | XEq (a, b) ->
       (match ty0 g a with
        | Some e0 ->
          (match e0 with
           | TyBool ->
             (match ty0 g b with
              | Some e1 ->
                (match e1 with
                 | TyBool -> Some TyBool
                 | _ -> bin a b (fun _ -> TyBool))
              | None -> bin a b (fun _ -> TyBool))
           | _ -> bin a b (fun _ -> TyBool))
        | None -> bin a b (fun _ -> TyBool))
     | XNe (a, b) ->
       (match ty0 g a with
        | Some e0 ->
          (match e0 with
           | TyBool ->
             (match ty0 g b with
              | Some e1 ->
                (match e1 with
                 | TyBool -> Some TyBool
                 | _ -> bin a b (fun _ -> TyBool))
              | None -> bin a b (fun _ -> TyBool))
           | _ -> bin a b (fun _ -> TyBool))
        | None -> bin a b (fun _ -> TyBool))
     | XAnd (a, b) ->
       if sx_calls b
       then None
       else if (&&) (cnd a) (cnd b) then Some TyBool else None
     | XNot a -> if cnd a then Some TyBool else None
     | XLtSize (a, b) ->
       if (&&) ((||) (is_buf_name g b) (is_text g b)) (numeric (ty0 g a))
       then Some TyBool
       else None
     | XDeref p ->
       (match ptr_tag g p with
        | Some p0 ->
          let (p1, t) = p0 in
          let (b, _) = p1 in
          if b then if is_scalar t then Some t else None else None
        | None -> None)
     | XIndex (b, i) ->
       if numeric (ty0 g i)
       then if is_lit g b
            then Some TyChar
            else if is_text g b
                 then (match lookup_tag g b with
                       | Some t ->
                         (match t with
                          | TText el0 -> Some el0
                          | _ -> None)
                       | None -> None)
                 else (match slots_ty g b with
                       | Some t -> if is_scalar t then Some t else None
                       | None -> None)
       else None
     | XArith (_, a, b) -> bin a b (fun c -> c)
     | XArrow (p, f) ->
       (match ptr_tag g p with
        | Some p0 ->
          let (p1, t) = p0 in let (b, _) = p1 in if b then leafv t f else None
        | None -> None)
     | XIndexF (b, i, f) ->
       (match buf_ty g b with
        | Some t -> if numeric (ty0 g i) then leafv t f else None
        | None -> None)
     | XNotNull p ->
       (match ptr_tag g p with
        | Some _ -> Some TyBool
        | None -> None)
     | XDiv (m, a, d) ->
       (match ty0 g a with
        | Some ta ->
          (match ty0 g d with
           | Some td ->
             if is_flt_t (common_t ta td)
             then if m then None else bin a d (fun c -> c)
             else (match lit_val d with
                   | Some z0 ->
                     if (&&) (negb (Z.eqb z0 Zbig.zero))
                          (negb (Z.eqb z0 (Zbig.neg Zbig.one)))
                     then bin a d (fun c -> c)
                     else None
                   | None ->
                     (match d with
                      | XVar y ->
                        (match lookup_tag g ((^) y "%pos") with
                         | Some t ->
                           (match t with
                            | TFin (_, _) -> bin a d (fun c -> c)
                            | _ -> None)
                         | None -> None)
                      | _ -> None))
           | None -> None)
        | None -> None)
     | XLtSizeof (a, s) ->
       if (&&) (is_lit g s) (numeric (ty0 g a)) then Some TyBool else None
     | XOr (a, b) ->
       if sx_calls b
       then None
       else if (&&) (cnd a) (cnd b) then Some TyBool else None
     | XCall (_, g0, args) ->
       let tys =
         let rec tys = function
         | [] -> []
         | x :: r -> (ty0 g x) :: (tys r)
         in tys
       in
       (match pure_fn ss fs g0 with
        | Some p ->
          let (pts, rt) = p in
          if (&&) ((=) (length pts) (length args))
               (forallb (fun pa ->
                 let (y, a) = snd pa in
                 (match y with
                  | Some ta -> conv_ok ta a (fst pa)
                  | None -> false)) (combine pts (combine (tys args) args)))
          then Some rt
          else None
        | None -> None)
     | XNumT (t, z0) -> if lit_ok t z0 then Some t else None
     | XBool _ -> Some TyBool
     | XCast (t, a) ->
       (match ty0 g a with
        | Some ta ->
          if is_flt_t t
          then if is_arith_t ta then Some t else None
          else if (&&) (is_num_t t) (negb (ety_eqb t TyChar))
               then if is_num_t ta
                    then Some t
                    else if is_flt_t ta
                         then (match a with
                               | XVar x ->
                                 (match lookup_tag g ((^) x "%fin") with
                                  | Some t0 ->
                                    (match t0 with
                                     | TFin (lo, hi) ->
                                       if fin_fits t lo hi
                                       then Some t
                                       else None
                                     | _ -> None)
                                  | None -> None)
                               | _ -> None)
                         else None
               else None
        | None -> None)
     | XSize b ->
       if (||) (is_buf_name g b) (is_text g b)
       then Some TyU64
       else (match lookup_tag g b with
             | Some t -> (match t with
                          | TRec _ -> Some TyU64
                          | _ -> None)
             | None -> None)
     | XFlt (f, t) ->
       if flit_ok t then Some (if f then TyF32 else TyF64) else None
     | XBit (o, a, b) ->
       (match o with
        | SShl ->
          (match ty0 g a with
           | Some ta ->
             (match ty0 g b with
              | Some tb ->
                let w = t_bits (prom_t ta) in
                let in_w = fun z0 -> (&&) (Z.leb Zbig.zero z0) (Z.ltb z0 w) in
                if (&&) ((&&) (is_num_t ta) (is_num_t tb))
                     (match b with
                      | XNum z0 -> in_w z0
                      | XNumT (_, z0) -> in_w z0
                      | XBit (o0, _, m) ->
                        (match o0 with
                         | SAnd ->
                           (match lit_val m with
                            | Some z0 -> in_w z0
                            | None -> false)
                         | _ -> false)
                      | _ -> false)
                then Some (prom_t ta)
                else None
              | None -> None)
           | None -> None)
        | SShr ->
          (match ty0 g a with
           | Some ta ->
             (match ty0 g b with
              | Some tb ->
                let w = t_bits (prom_t ta) in
                let in_w = fun z0 -> (&&) (Z.leb Zbig.zero z0) (Z.ltb z0 w) in
                if (&&) ((&&) (is_num_t ta) (is_num_t tb))
                     (match b with
                      | XNum z0 -> in_w z0
                      | XNumT (_, z0) -> in_w z0
                      | XBit (o0, _, m) ->
                        (match o0 with
                         | SAnd ->
                           (match lit_val m with
                            | Some z0 -> in_w z0
                            | None -> false)
                         | _ -> false)
                      | _ -> false)
                then Some (prom_t ta)
                else None
              | None -> None)
           | None -> None)
        | _ -> ints a b)
     | XUn (neg, a) ->
       if neg
       then (match ty0 g a with
             | Some ta ->
               if is_num_t ta
               then Some (common_t TyInt ta)
               else if is_flt_t ta then Some ta else None
             | None -> None)
       else (match ty0 g a with
             | Some ta -> if is_num_t ta then Some (prom_t ta) else None
             | None -> None)
     | XIdxOf (o, p) ->
       (match pool_ty g o with
        | Some t ->
          (match ptr_tag g p with
           | Some p0 ->
             let (p1, t') = p0 in
             let (b, _) = p1 in
             if b then if ety_eqb t t' then Some TyU64 else None else None
           | None -> None)
        | None -> None)
     | XEmpty o ->
       (match lookup_tag g o with
        | Some t -> (match t with
                     | TRec _ -> Some TyBool
                     | _ -> None)
        | None -> None)
     | _ -> None)
  in ty0

(** val fits : sdecl list -> fn list -> env -> ety -> sx -> bool **)

let fits ss fs g t e = match e with
| XSizeof s -> (&&) (is_lit g s) (match t with
                                  | TyInt -> true
                                  | _ -> false)
| _ -> (match ty ss fs g e with
        | Some te -> conv_ok te e t
        | None -> false)

(** val is_num : sdecl list -> fn list -> env -> sx -> bool **)

let is_num ss fs g e =
  numeric (ty ss fs g e)

(** val int_like : sdecl list -> fn list -> env -> sx -> bool **)

let int_like ss fs g e =
  match ty ss fs g e with
  | Some e0 -> (match e0 with
                | TyInt -> true
                | TyChar -> true
                | _ -> false)
  | None -> false

(** val is_cond : sdecl list -> fn list -> env -> sx -> bool **)

let is_cond ss fs g e =
  match ty ss fs g e with
  | Some t -> negb (is_flt_t t)
  | None -> false

(** val ptrval_ok : env -> ety -> sx -> bool **)

let ptrval_ok g t = function
| XPtrOf q ->
  (match ptr_tag g q with
   | Some p -> let (_, t') = p in ety_eqb t t'
   | None -> false)
| XNull -> true
| _ -> false

(** val leaf_ok : sdecl list -> fn list -> env -> leaf -> sx -> bool **)

let leaf_ok ss fs g lf e =
  match lf with
  | LS t -> fits ss fs g t e
  | LP t -> ptrval_ok g t e
  | LL (_, opt, t) ->
    if opt
    then ptrval_ok g t e
    else (match e with
          | XPtrOf q ->
            (match ptr_tag g q with
             | Some p ->
               let (p0, t') = p in
               let (b, _) = p0 in if b then ety_eqb t t' else false
             | None -> false)
          | _ -> false)

(** val store_ok : sdecl list -> fn list -> env -> leaf -> sx -> bool **)

let store_ok ss fs g lf e =
  match lf with
  | LL (w, _, _) -> (match w with
                     | W8 -> false
                     | _ -> leaf_ok ss fs g lf e)
  | _ -> leaf_ok ss fs g lf e

(** val init_ok : sdecl list -> fn list -> env -> ety -> sx list -> bool **)

let init_ok ss fs g t es =
  match t with
  | TyStruct s ->
    let sf = self_fields ss s in
    (&&)
      ((&&) ((&&) (elem_ok ss t) ((=) (length es) (length (lvs ss t))))
        (self_suffix es))
      (forallb (fun le ->
        if is_self (snd le)
        then existsb ((=) (fst (fst le))) sf
        else leaf_ok ss fs g (snd (fst le)) (snd le)) (combine (lvs ss t) es))
  | _ ->
    (match es with
     | [] -> false
     | e :: l -> (match l with
                  | [] -> fits ss fs g t e
                  | _ :: _ -> false))

(** val struct_tags : sdecl list -> bool -> string -> string -> env **)

let struct_tags ss ro s x =
  (x, (TStr
    s)) :: (app
             (map (fun pl ->
               match snd pl with
               | KScal t -> ((dot x (fst pl)), (TVar t))
               | KPtr t -> ((dot x (fst pl)), (TPtr (false, ro, t)))
               | KBufk t -> ((dot x (fst pl)), (TOwn (KBuffer, t))))
               (lfs ss s))
             (map (fun p -> ((dot x (fst p)), (TStr (snd p))))
               (objs (sfuel ss) ss s)))

(** val param_tags : sdecl list -> param list -> env **)

let param_tags ss ps =
  flat_map (fun p ->
    match p with
    | PVal (t, x) -> (x, (TVar t)) :: []
    | PRef (t, x) -> (x, (TVar t)) :: []
    | PPtr (t, x) -> (x, (TPtr (false, false, t))) :: []
    | PBuf (t, x) -> (x, (TOwn (KBuffer, t))) :: []
    | PStruct (s, x) -> struct_tags ss true s x
    | PObjV (s, x) -> struct_tags ss false s x
    | PFn (_, _, _) -> []
    | PPool (t, x) -> (x, (TPool t)) :: []) ps

(** val param_ok : sdecl list -> param -> bool **)

let param_ok ss = function
| PVal (t, _) -> is_scalar t
| PRef (t, _) -> is_scalar t
| PPtr (t, _) -> elem_ok ss t
| PBuf (t, _) -> elem_ok ss t
| PStruct (s, _) ->
  (match find_struct ss s with
   | Some _ -> negb (has_links ss (TyStruct s))
   | None -> false)
| PObjV (s, _) -> vplain (sfuel ss) ss s
| PFn (_, _, _) -> false
| PPool (t, _) -> (&&) (elem_ok ss t) (negb (has_links ss t))

(** val arg_ok : sdecl list -> fn list -> env -> param -> arg -> bool **)

let arg_ok ss fs g p a =
  match p with
  | PVal (t, _) -> (match a with
                    | AExp e -> fits ss fs g t e
                    | _ -> false)
  | PRef (t, _) ->
    (match a with
     | AName y ->
       (match lookup_tag g y with
        | Some t0 -> (match t0 with
                      | TVar t' -> ety_eqb t t'
                      | _ -> false)
        | None -> false)
     | _ -> false)
  | PPtr (t, _) ->
    (match a with
     | AExp _ -> false
     | AName q ->
       (match ptr_tag g q with
        | Some p0 -> let (_, t') = p0 in ety_eqb t t'
        | None -> false)
     | ANull -> true)
  | PBuf (t, _) ->
    (match a with
     | AName y ->
       (match buf_ty g y with
        | Some t' -> ety_eqb t t'
        | None -> false)
     | _ -> false)
  | PStruct (s, _) ->
    (match a with
     | AName y ->
       (match lookup_tag g y with
        | Some t -> (match t with
                     | TStr s' -> derives ss s s'
                     | _ -> false)
        | None -> false)
     | _ -> false)
  | PObjV (s, _) ->
    (match a with
     | AName y ->
       (match lookup_tag g y with
        | Some t -> (match t with
                     | TStr s' -> derives ss s s'
                     | _ -> false)
        | None -> false)
     | _ -> false)
  | PFn (_, _, _) -> false
  | PPool (t, _) ->
    (match a with
     | AName y ->
       (match lookup_tag g y with
        | Some t0 -> (match t0 with
                      | TPool t' -> ety_eqb t t'
                      | _ -> false)
        | None -> false)
     | _ -> false)

(** val ref_names : param list -> arg list -> string list **)

let ref_names ps args =
  flat_map (fun pa ->
    match fst pa with
    | PVal (_, _) -> []
    | PPtr (_, _) -> []
    | PObjV (_, _) -> []
    | PFn (_, _, _) -> []
    | _ -> (match snd pa with
            | AName y -> y :: []
            | _ -> [])) (combine ps args)

(** val alias_free : string list -> bool **)

let rec alias_free = function
| [] -> true
| x :: r ->
  (&&)
    (forallb (fun y ->
      negb
        ((||)
          ((||) ((=) x y)
            ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
              ((^) x ".") y))
          ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
            ((^) y ".") x))) r) (alias_free r)

(** val args_ok :
    sdecl list -> fn list -> env -> param list -> arg list -> bool **)

let args_ok ss fs g ps args =
  (&&) ((=) (length args) (length ps))
    (forallb (fun pa -> arg_ok ss fs g (fst pa) (snd pa)) (combine ps args))

(** val kind_fields : sdecl list -> string -> fdecl list option **)

let kind_fields ss k =
  match find_struct ss k with
  | Some d ->
    if (&&)
         ((&&) (is_nil d.sd_methods)
           (match d.sd_ctor with
            | Some _ -> false
            | None -> (match d.sd_dtor with
                       | Some _ -> false
                       | None -> true)))
         (forallb (fun fd ->
           match fd with
           | FScalar (t, _, _) -> is_scalar t
           | FText (lt, _) -> text_len_t lt
           | FArrF (t, lt, _) ->
             (&&) ((&&) (is_scalar t) (negb (is_flt_t t))) (text_len_t lt)
           | _ -> false) d.sd_fields)
    then Some d.sd_fields
    else None
  | None -> None

(** val text_ok : ety -> string -> bool **)

let text_ok lt t =
  (&&)
    (forallb (fun c ->
      let z0 = Z.of_nat (nat_of_ascii c) in
      (&&) (char_ok z0)
        (negb
          (Z.eqb z0 ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.succ (Zbig.shift_left p 1))
            ((fun p -> Zbig.shift_left p 1) ((fun p -> Zbig.shift_left p 1)
            ((fun p -> Zbig.shift_left p 1) Zbig.one))))))))
      ((fun s -> List.init (String.length s) (fun i -> s.[i])) t))
    (Z.ltb (Z.of_nat (length0 t)) (t_mod lt))

(** val rec_vals_ok :
    sdecl list -> fn list -> env -> fdecl list -> sx list -> bool **)

let rec_vals_ok ss fs g fs0 es =
  (&&) ((=) (length fs0) (length es))
    (forallb (fun fe ->
      match fst fe with
      | FScalar (t, _, _) ->
        (match snd fe with
         | XStr _ -> false
         | x -> fits ss fs g t x)
      | FText (lt, _) ->
        (match snd fe with
         | XStr t -> text_ok lt t
         | _ -> false)
      | FArrF (t, lt, _) ->
        (match snd fe with
         | XCall (_, g0, vs) ->
           ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

              (fun _ -> false)
              (fun a s ->
              (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                (fun b b0 b1 b2 b3 b4 b5 b6 ->
                if b
                then false
                else if b0
                     then false
                     else if b1
                          then if b2
                               then false
                               else if b3
                                    then false
                                    else if b4
                                         then if b5
                                              then false
                                              else if b6
                                                   then false
                                                   else ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                           (fun _ ->
                                                           false)
                                                           (fun a0 s0 ->
                                                           (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                             (fun b7 b8 b9 b10 b11 b12 b13 b14 ->
                                                             if b7
                                                             then false
                                                             else if b8
                                                                  then false
                                                                  else 
                                                                    if b9
                                                                    then 
                                                                    if b10
                                                                    then 
                                                                    if b11
                                                                    then false
                                                                    else 
                                                                    if b12
                                                                    then 
                                                                    if b13
                                                                    then 
                                                                    if b14
                                                                    then false
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    false)
                                                                    (fun a1 s1 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b15 b16 b17 b18 b19 b20 b21 b22 ->
                                                                    if b15
                                                                    then 
                                                                    if b16
                                                                    then false
                                                                    else 
                                                                    if b17
                                                                    then false
                                                                    else 
                                                                    if b18
                                                                    then 
                                                                    if b19
                                                                    then false
                                                                    else 
                                                                    if b20
                                                                    then 
                                                                    if b21
                                                                    then 
                                                                    if b22
                                                                    then false
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    false)
                                                                    (fun a2 s2 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b23 b24 b25 b26 b27 b28 b29 b30 ->
                                                                    if b23
                                                                    then 
                                                                    if b24
                                                                    then 
                                                                    if b25
                                                                    then false
                                                                    else 
                                                                    if b26
                                                                    then false
                                                                    else 
                                                                    if b27
                                                                    then 
                                                                    if b28
                                                                    then 
                                                                    if b29
                                                                    then 
                                                                    if b30
                                                                    then false
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    false)
                                                                    (fun a3 s3 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b31 b32 b33 b34 b35 b36 b37 b38 ->
                                                                    if b31
                                                                    then false
                                                                    else 
                                                                    if b32
                                                                    then false
                                                                    else 
                                                                    if b33
                                                                    then 
                                                                    if b34
                                                                    then false
                                                                    else 
                                                                    if b35
                                                                    then 
                                                                    if b36
                                                                    then 
                                                                    if b37
                                                                    then 
                                                                    if b38
                                                                    then false
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    (&&)
                                                                    (forallb
                                                                    (fits ss
                                                                    fs g t)
                                                                    vs)
                                                                    (Z.ltb
                                                                    (Z.of_nat
                                                                    (length
                                                                    vs))
                                                                    (t_mod lt)))
                                                                    (fun _ _ ->
                                                                    false)
                                                                    s3)
                                                                    else false
                                                                    else false
                                                                    else false
                                                                    else false)
                                                                    a3)
                                                                    s2)
                                                                    else false
                                                                    else false
                                                                    else false
                                                                    else false
                                                                    else false)
                                                                    a2)
                                                                    s1)
                                                                    else false
                                                                    else false
                                                                    else false
                                                                    else false)
                                                                    a1)
                                                                    s0)
                                                                    else false
                                                                    else false
                                                                    else false
                                                                    else false)
                                                             a0)
                                                           s)
                                         else false
                          else false)
                a)
              g0)
         | _ -> false)
      | _ -> false) (combine fs0 es))

(** val binder_tags : string -> fdecl list -> env **)

let binder_tags r fs =
  flat_map (fun fd ->
    match fd with
    | FScalar (t, f, _) -> ((dot r f), (TVar t)) :: []
    | FText (_, f) -> ((dot r f), (TText TyChar)) :: []
    | FArrF (t, _, f) -> ((dot r f), (TText t)) :: []
    | _ -> []) fs

(** val dst_ok : sdecl list -> bool -> env -> fkind -> cdst -> env option **)

let dst_ok ss nofail g k = function
| DBool -> (match k with
            | FBool -> if nofail then None else Some g
            | _ -> None)
| DNone ->
  (match k with
   | FRoot -> None
   | FBool -> None
   | FClos -> None
   | _ -> Some g)
| DVar (t, x) ->
  (match k with
   | FVal t' ->
     if (&&) (is_scalar t)
          (if ety_eqb t' TyBool
           then ety_eqb t TyBool
           else (||)
                  (widens_t (if ety_eqb t TyChar then t' else prom_t t') t)
                  (small_widens t' t))
     then Some ((x, (TVar t)) :: g)
     else None
   | _ -> None)
| DAuto _ -> None
| DSet x ->
  (match k with
   | FVal t' ->
     (match var_ty g x with
      | Some t ->
        if if ety_eqb t' TyBool
           then ety_eqb t TyBool
           else (||)
                  (widens_t (if ety_eqb t TyChar then t' else prom_t t') t)
                  (small_widens t' t)
        then Some g
        else None
      | None -> None)
   | _ -> None)
| DPtr (t, p) ->
  (match k with
   | FPtrT t' ->
     if ety_eqb t t' then Some ((p, (TPtr (false, false, t))) :: g) else None
   | _ -> None)
| DPtrSet (t, p) ->
  (match k with
   | FPtrT t' ->
     (match ptr_tag g p with
      | Some p0 ->
        let (p1, t2) = p0 in
        let (_, b0) = p1 in
        if b0
        then None
        else if (&&) (ety_eqb t t') (ety_eqb t t2)
             then Some ((p, (TPtr (false, false, t))) :: g)
             else None
      | None -> None)
   | _ -> None)
| DObj (s, x) ->
  (match k with
   | FObj s' ->
     if (=) s s' then Some (app (struct_tags ss false s x) g) else None
   | _ -> None)
| DObjSet (s, x) ->
  (match k with
   | FObj s' ->
     (match lookup_tag g x with
      | Some t ->
        (match t with
         | TStr s2 -> if (&&) ((=) s s') ((=) s s2) then Some g else None
         | _ -> None)
      | None -> None)
   | _ -> None)

(** val target_of : sdecl list -> fn list -> env -> callee -> fn option **)

let target_of ss fs g = function
| CFree g0 -> find_fn fs g0
| CMeth (s, rv, m) ->
  (match lookup_tag g rv with
   | Some t ->
     (match t with
      | TStr s' -> if derives ss s s' then find_method ss s m else None
      | _ -> None)
   | None -> None)

(** val ptrfield_ty_ok : sdecl list -> ety -> ety -> string -> bool **)

let ptrfield_ty_ok ss t owner f =
  match t with
  | TyStruct s' ->
    (match owner with
     | TyStruct os ->
       (match field_struct ss os f with
        | Some s2 -> (=) s' s2
        | None -> false)
     | _ -> false)
  | _ ->
    (match leaf_of ss owner f with
     | Some p ->
       let (_, l) = p in (match l with
                          | LS ft -> ety_eqb t ft
                          | _ -> false)
     | None -> false)

(** val chk_item :
    sdecl list -> fn list -> bool -> env -> item -> (env -> bool) -> bool **)

let rec chk_item ss fs nofail g it rest =
  let chk_list =
    let rec chk_list g0 = function
    | [] -> true
    | x :: r -> chk_item ss fs nofail g0 x (fun g' -> chk_list g' r)
    in chk_list
  in
  let narrowed = fun c ->
    match c with
    | XNotNull p ->
      (match ptr_tag g p with
       | Some p0 ->
         let (p1, t) = p0 in
         let (_, ro) = p1 in (p, (TPtr (true, ro, t))) :: g
       | None -> g)
    | _ -> g
  in
  (match it with
   | IScope o -> rest ((o, (TOwn (KRegion, TyInt))) :: g)
   | IScratch o -> rest ((o, (TOwn (KRegion, TyInt))) :: g)
   | IBuf (t, o) -> (&&) (elem_ok ss t) (rest ((o, (TOwn (KBuffer, t))) :: g))
   | IVar (t, x, e) ->
     (&&) ((&&) (is_scalar t) (fits ss fs g t e)) (rest ((x, (TVar t)) :: g))
   | ISet (x, e) ->
     (match var_ty g x with
      | Some t -> (&&) (fits ss fs g t e) (rest g)
      | None -> false)
   | IRead x ->
     (&&) (negb nofail)
       (match var_ty g x with
        | Some e ->
          (match e with
           | TyInt -> rest g
           | TyU32 -> rest g
           | TyI64 -> rest g
           | TyU64 -> rest g
           | _ -> false)
        | None -> false)
   | IArith (_, x, a, b) ->
     (&&) (negb nofail)
       (match var_ty g x with
        | Some e ->
          (match e with
           | TyInt ->
             (&&) ((&&) (int_like ss fs g a) (int_like ss fs g b)) (rest g)
           | _ -> false)
        | None -> false)
   | IPtrNull (t, p) ->
     (&&) (elem_ok ss t) (rest ((p, (TPtr (false, false, t))) :: g))
   | IPtrMake (t, p, o, es) ->
     (&&)
       ((&&)
         ((&&) (negb nofail)
           ((||) (is_region g o)
             (match buf_ty g o with
              | Some t' -> ety_eqb t t'
              | None -> false))) (init_ok ss fs g t es))
       (rest ((p, (TPtr (true, false, t))) :: g))
   | IPush (o, es) ->
     (&&) (negb nofail)
       (match buf_ty g o with
        | Some t -> (&&) (init_ok ss fs g t es) (rest g)
        | None -> false)
   | IPtrAddr (t, p, o, i) ->
     (match buf_ty g o with
      | Some t' ->
        (&&) ((&&) (ety_eqb t t') (is_num ss fs g i))
          (rest ((p, (TPtr (true, false, t))) :: g))
      | None -> false)
   | IPtrCopy (t, p, q) ->
     (match ptr_tag g q with
      | Some p0 ->
        let (p1, t') = p0 in
        let (nn, _) = p1 in
        (&&) (ety_eqb t t') (rest ((p, (TPtr (nn, false, t))) :: g))
      | None -> false)
   | IPtrSet (t, p, q) ->
     (match ptr_tag g p with
      | Some p0 ->
        let (p1, t1) = p0 in
        let (b, b0) = p1 in
        if b
        then if b0
             then false
             else (match ptr_tag g q with
                   | Some p2 ->
                     let (p3, t2) = p2 in
                     let (b1, _) = p3 in
                     if b1
                     then (&&) ((&&) (ety_eqb t t1) (ety_eqb t1 t2)) (rest g)
                     else false
                   | None -> false)
        else if b0
             then false
             else (match ptr_tag g q with
                   | Some p2 ->
                     let (_, t2) = p2 in
                     (&&) ((&&) (ety_eqb t t1) (ety_eqb t1 t2)) (rest g)
                   | None -> false)
      | None -> false)
   | IPtrSetNull (t, p) ->
     (match ptr_tag g p with
      | Some p0 ->
        let (p1, t') = p0 in
        let (_, b0) = p1 in
        if b0
        then false
        else (&&) (ety_eqb t t') (rest ((p, (TPtr (false, false, t))) :: g))
      | None -> false)
   | IStore (p, e) ->
     (match ptr_tag g p with
      | Some p0 ->
        let (p1, t) = p0 in
        let (b, _) = p1 in
        if b
        then (&&) ((&&) (is_scalar t) (fits ss fs g t e)) (rest g)
        else false
      | None -> false)
   | IWrite (o, i, e) ->
     (match lookup_tag g o with
      | Some t ->
        (match t with
         | TText el0 ->
           (&&) ((&&) (is_num ss fs g i) (fits ss fs g el0 e)) (rest g)
         | _ ->
           (match slots_ty g o with
            | Some t0 ->
              (&&)
                ((&&) ((&&) (is_scalar t0) (is_num ss fs g i))
                  (fits ss fs g t0 e)) (rest g)
            | None -> false))
      | None ->
        (match slots_ty g o with
         | Some t ->
           (&&)
             ((&&) ((&&) (is_scalar t) (is_num ss fs g i)) (fits ss fs g t e))
             (rest g)
         | None -> false))
   | ITrunc (o, n0) ->
     (match buf_ty g o with
      | Some t ->
        (&&) ((&&) (negb (holds_ptrs ss t)) (is_num ss fs g n0)) (rest g)
      | None -> false)
   | IClear o ->
     (match buf_ty g o with
      | Some t -> (&&) (negb (holds_ptrs ss t)) (rest g)
      | None -> false)
   | IIf (c, t, f) ->
     let guard =
       match c with
       | XNum _ -> []
       | XChr _ -> []
       | XVar _ -> []
       | XLt (_, _) -> []
       | XLe (_, _) -> []
       | XGt (_, _) -> []
       | XGe (_, _) -> []
       | XEq (_, _) -> []
       | XNe (_, _) -> []
       | XAnd (a, b) ->
         (match a with
          | XNum _ -> []
          | XChr _ -> []
          | XVar _ -> []
          | XLt (_, _) -> []
          | XLe (_, _) -> []
          | XGt (_, _) -> []
          | XGe (a0, l) ->
            (match a0 with
             | XNum _ -> []
             | XChr _ -> []
             | XVar x ->
               (match b with
                | XNum _ -> []
                | XChr _ -> []
                | XVar _ -> []
                | XLt (a1, h) ->
                  (match a1 with
                   | XNum _ -> []
                   | XChr _ -> []
                   | XVar x' ->
                     (match var_ty g x with
                      | Some ft ->
                        (match bound_val l with
                         | Some lo ->
                           (match bound_val h with
                            | Some hi ->
                              if (&&)
                                   ((&&)
                                     ((&&)
                                       ((&&) ((&&) ((=) x x') (is_flt_t ft))
                                         (flt_exact lo)) (flt_exact hi))
                                     (negb (has_dot x)))
                                   (negb (existsb (writes x) t))
                              then (((^) x "%fin"), (TFin (lo, hi))) :: []
                              else []
                            | None -> [])
                         | None -> [])
                      | None -> [])
                   | _ -> [])
                | _ -> [])
             | _ -> [])
          | XAnd (a0, b0) ->
            (match a0 with
             | XGe (a1, l) ->
               (match a1 with
                | XVar x ->
                  (match b0 with
                   | XLt (a2, h) ->
                     (match a2 with
                      | XVar x' ->
                        (match var_ty g x with
                         | Some ft ->
                           (match bound_val l with
                            | Some lo ->
                              (match bound_val h with
                               | Some hi ->
                                 if (&&)
                                      ((&&)
                                        ((&&)
                                          ((&&)
                                            ((&&) ((=) x x') (is_flt_t ft))
                                            (flt_exact lo)) (flt_exact hi))
                                        (negb (has_dot x)))
                                      (negb (existsb (writes x) t))
                                 then (((^) x "%fin"), (TFin (lo, hi))) :: []
                                 else []
                               | None -> [])
                            | None -> [])
                         | None -> [])
                      | _ -> [])
                   | _ -> [])
                | _ -> [])
             | _ -> [])
          | _ -> [])
       | _ -> []
     in
     let pos =
       match c with
       | XNum _ -> []
       | XChr _ -> []
       | XVar _ -> []
       | XLt (_, _) -> []
       | XLe (_, _) -> []
       | XGt (a, b) ->
         (match a with
          | XNum _ -> []
          | XChr _ -> []
          | XVar y ->
            (match b with
             | XNum z0 ->
               ((fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
                  (fun _ ->
                  if (&&)
                       ((&&)
                         ((||) (is_int g y)
                           (match var_ty g y with
                            | Some yt -> is_num_t yt
                            | None -> false)) (negb (has_dot y)))
                       (negb (existsb (writes y) t))
                  then (((^) y "%pos"), (TFin (Zbig.one, Zbig.zero))) :: []
                  else [])
                  (fun _ -> [])
                  (fun _ -> [])
                  z0)
             | _ -> [])
          | _ -> [])
       | XAnd (a, _) ->
         (match a with
          | XGt (a0, b0) ->
            (match a0 with
             | XVar y ->
               (match b0 with
                | XNum z0 ->
                  ((fun f0 fp fn z -> let s = Zbig.sign z in if s = 0 then f0 () else if s > 0 then fp z else fn (Zbig.neg z))
                     (fun _ ->
                     if (&&)
                          ((&&)
                            ((||) (is_int g y)
                              (match var_ty g y with
                               | Some yt -> is_num_t yt
                               | None -> false)) (negb (has_dot y)))
                          (negb (existsb (writes y) t))
                     then (((^) y "%pos"), (TFin (Zbig.one, Zbig.zero))) :: []
                     else [])
                     (fun _ -> [])
                     (fun _ -> [])
                     z0)
                | _ -> [])
             | _ -> [])
          | _ -> [])
       | _ -> []
     in
     (&&)
       ((&&)
         ((&&) (is_cond ss fs g c)
           (chk_list (app pos (app guard (narrowed c))) t)) (chk_list g f))
       (rest g)
   | IFor (k, n0, _, body) ->
     let g' = match n0 with
              | XVar v -> (v, TLoop) :: g
              | _ -> g in
     (&&)
       ((&&)
         ((&&) (match lookup_tag g k with
                | Some _ -> false
                | None -> true)
           (match n0 with
            | XNum z0 -> (&&) (Z.leb Zbig.zero z0) (Z.leb z0 int_max)
            | XVar v -> is_int g v
            | _ -> false))
         (chk_list (("$loop", TLoop) :: ((k, TLoop) :: g')) body)) (rest g)
   | IWhile (c, body) ->
     (&&)
       ((&&) ((&&) (negb (sx_calls c)) (is_cond ss fs g c))
         (chk_list (("$loop", TLoop) :: (narrowed c)) body)) (rest g)
   | IArrowSet (p, f, e) ->
     (match ptr_tag g p with
      | Some p0 ->
        let (p1, t) = p0 in
        let (b, _) = p1 in
        if b
        then (match leaf_of ss t f with
              | Some p2 ->
                let (_, lf) = p2 in (&&) (store_ok ss fs g lf e) (rest g)
              | None -> false)
        else false
      | None -> false)
   | IWriteF (o, i, f, e) ->
     (match buf_ty g o with
      | Some t ->
        (&&) (is_num ss fs g i)
          (match leaf_of ss t f with
           | Some p ->
             let (_, lf) = p in (&&) (store_ok ss fs g lf e) (rest g)
           | None -> false)
      | None -> false)
   | IPtrField (t, q, p, f) ->
     (match ptr_tag g p with
      | Some p0 ->
        let (p1, pt0) = p0 in
        let (b, _) = p1 in
        if b
        then (&&) (ptrfield_ty_ok ss t pt0 f)
               (rest ((q, (TPtr (true, false, t))) :: g))
        else false
      | None -> false)
   | IPtrAddrF (t, q, o, i, f) ->
     (match buf_ty g o with
      | Some bt ->
        (&&) ((&&) (is_num ss fs g i) (ptrfield_ty_ok ss t bt f))
          (rest ((q, (TPtr (true, false, t))) :: g))
      | None -> false)
   | ILocal (s, x, args) ->
     (match find_struct ss s with
      | Some d ->
        (&&)
          ((&&) (negb (has_links ss (TyStruct s)))
            (match d.sd_ctor with
             | Some c ->
               (&&) (args_ok ss fs g c.fn_params args)
                 (alias_free (ref_names c.fn_params args))
             | None ->
               (||) (is_nil args)
                 ((&&)
                   ((&&) (agg_ok ss s)
                     ((=) (length args) (length (sleaves ss s))))
                   (forallb (fun fa ->
                     match snd fa with
                     | AExp e -> fits ss fs g (snd (fst fa)) e
                     | _ -> false) (combine (sleaves ss s) args)))))
          (rest (app (struct_tags ss false s x) g))
      | None -> false)
   | ICall (_, c, d, args) ->
     (match target_of ss fs g c with
      | Some h ->
        (&&)
          ((&&)
            ((&&)
              ((&&) (match h.fn_kind with
                     | FRoot -> false
                     | _ -> true) (args_ok ss fs g h.fn_params args))
              (match c with
               | CFree g0 ->
                 (match lookup_tag g "$fn" with
                  | Some t ->
                    (match t with
                     | TStr f ->
                       if (&&) (negb ((=) f "")) (in_group fs f g0)
                       then (match find (fun k -> (=) k.fn_name f) fs with
                             | Some cf ->
                               (&&)
                                 (rec_args_ok2 cf.fn_params h.fn_params args)
                                 (no_open_owner g)
                             | None -> false)
                       else true
                     | _ -> true)
                  | None -> true)
               | CMeth (s, rv, m) ->
                 (match lookup_tag g "$fn" with
                  | Some t ->
                    (match t with
                     | TStr f ->
                       if (&&) ((=) rv "this") ((=) f ((^) "." m))
                       then (&&) (rec_args_ok h.fn_params args)
                              (no_open_owner g)
                       else if (&&) ((=) rv "this")
                                 ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
                                   "." f)
                            then let caller =
                                   substring (Stdlib.Int.succ 0)
                                     (sub (length0 f) (Stdlib.Int.succ 0)) f
                                 in
                                 if existsb (fun g0 -> (=) g0.fn_name m)
                                      (mrec_group (methods_of ss s) caller)
                                 then (match find_method ss s caller with
                                       | Some cf ->
                                         (&&)
                                           (rec_args_ok2 cf.fn_params
                                             h.fn_params args)
                                           (no_open_owner g)
                                       | None -> false)
                                 else true
                            else true
                     | _ -> true)
                  | None -> true)))
            (alias_free
              (app (match c with
                    | CFree _ -> []
                    | CMeth (_, r, _) -> r :: [])
                (ref_names h.fn_params args))))
          (match dst_ok ss nofail g h.fn_kind d with
           | Some g' -> rest g'
           | None -> false)
      | None -> false)
   | IFail -> (&&) (negb nofail) (rest g)
   | IDivCk (_, x, a, b) ->
     (&&) (negb nofail)
       (match var_ty g x with
        | Some tx ->
          (match ty ss fs g a with
           | Some ta ->
             (match ty ss fs g (XVar b) with
              | Some tb ->
                (&&)
                  ((&&) ((&&) (is_num_t ta) (is_num_t tb))
                    (let c = common_t ta tb in
                     (&&) ((&&) (opnd_ok ta a c) (opnd_ok tb (XVar b) c))
                       (widens_t c tx))) (rest g)
              | None -> false)
           | None -> false)
        | None -> false)
   | ILit (x, s) -> (&&) (str_ok s) (rest ((x, (TLit (length0 s))) :: g))
   | IArr (t, x, n0, es) ->
     (&&)
       ((&&)
         ((&&)
           ((&&) ((&&) (is_scalar t) (Nat.ltb 0 n0))
             ((<=) n0 (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
               (Stdlib.Int.succ
               0))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))
           ((<=) (length es) n0)) (forallb (fits ss fs g t) es))
       (rest ((x, (TOwn (KBuffer, t))) :: g))
   | IPtrLoad (t, decl, q, src) ->
     let leaf_at0 = fun s0 ->
       match s0 with
       | XNum _ -> None
       | XChr _ -> None
       | XVar _ -> None
       | XLt (_, _) -> None
       | XLe (_, _) -> None
       | XGt (_, _) -> None
       | XGe (_, _) -> None
       | XEq (_, _) -> None
       | XNe (_, _) -> None
       | XAnd (_, _) -> None
       | XNot _ -> None
       | XLtSize (_, _) -> None
       | XDeref _ -> None
       | XIndex (_, _) -> None
       | XArith (_, _, _) -> None
       | XArrow (p, f) ->
         (match ptr_tag g p with
          | Some p0 ->
            let (p1, pt0) = p0 in
            let (b, _) = p1 in
            if b
            then (match leaf_of ss pt0 f with
                  | Some p2 -> let (_, lf) = p2 in Some lf
                  | None -> None)
            else None
          | None -> None)
       | XIndexF (b, i, f) ->
         (match buf_ty g b with
          | Some bt ->
            if is_num ss fs g i
            then (match leaf_of ss bt f with
                  | Some p -> let (_, lf) = p in Some lf
                  | None -> None)
            else None
          | None -> None)
       | _ -> None
     in
     let srct =
       match src with
       | XNum _ ->
         (match leaf_at0 src with
          | Some l ->
            (match l with
             | LS _ -> None
             | LP lt -> Some (false, lt)
             | LL (_, _, _) -> None)
          | None -> None)
       | XGet s0 ->
         (match leaf_at0 s0 with
          | Some l ->
            (match l with
             | LL (_, o, lt) -> Some ((negb o), lt)
             | _ -> None)
          | None -> None)
       | _ ->
         (match leaf_at0 src with
          | Some l -> (match l with
                       | LP lt -> Some (false, lt)
                       | _ -> None)
          | None -> None)
     in
     (match srct with
      | Some p ->
        let (nn, lt) = p in
        (&&) (ety_eqb t lt)
          (if decl
           then rest ((q, (TPtr (nn, false, t))) :: g)
           else (match ptr_tag g q with
                 | Some p0 ->
                   let (p1, t2) = p0 in
                   let (_, b0) = p1 in
                   if b0
                   then false
                   else (&&) (ety_eqb t t2)
                          (rest ((q, (TPtr (nn, false, t))) :: g))
                 | None -> false))
      | None -> false)
   | IBreak ->
     (match lookup_tag g "$loop" with
      | Some t -> (match t with
                   | TLoop -> rest g
                   | _ -> false)
      | None -> false)
   | IContinue ->
     (match lookup_tag g "$loop" with
      | Some t -> (match t with
                   | TLoop -> rest g
                   | _ -> false)
      | None -> false)
   | IIsland (_, ds, os) ->
     (&&)
       ((&&)
         ((&&) ((&&) (negb nofail) (nodup_str ds))
           (forallb (fun d ->
             match lookup_tag g d with
             | Some _ -> false
             | None -> true) ds))
         (forallb (fun o ->
           match var_ty g o with
           | Some e -> (match e with
                        | TyInt -> true
                        | _ -> false)
           | None -> false) os))
       (rest (app (map (fun d -> (d, (TVar TyInt))) ds) g))
   | IRet a ->
     (match lookup_tag g "$rk" with
      | Some t0 ->
        (match t0 with
         | TVar t ->
           (match a with
            | AExp e -> (&&) (fits ss fs g t e) (rest g)
            | _ -> false)
         | TPtr (_, _, t) ->
           (match a with
            | AExp _ -> false
            | AName p ->
              (match ptr_tag g p with
               | Some p0 -> let (_, t') = p0 in (&&) (ety_eqb t t') (rest g)
               | None -> false)
            | ANull -> rest g)
         | TStr s ->
           ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

              (fun _ ->
              match a with
              | AExp _ -> false
              | AName x ->
                (match lookup_tag g x with
                 | Some t ->
                   (match t with
                    | TStr s' ->
                      (&&) ((&&) (negb ((=) s "")) ((=) s s')) (rest g)
                    | _ -> false)
                 | None -> false)
              | ANull -> rest g)
              (fun _ _ ->
              match a with
              | AName x ->
                (match lookup_tag g x with
                 | Some t ->
                   (match t with
                    | TStr s' ->
                      (&&) ((&&) (negb ((=) s "")) ((=) s s')) (rest g)
                    | _ -> false)
                 | None -> false)
              | _ -> false)
              s)
         | _ -> false)
      | None -> false)
   | IObjCopy (st, a, b) ->
     (&&) (vplain (sfuel ss) ss st)
       (match lookup_tag g b with
        | Some t ->
          (match t with
           | TStr s' ->
             (&&) ((=) st s') (rest (app (struct_tags ss false st a) g))
           | _ -> false)
        | None -> false)
   | IObjSet (st, a, b) ->
     (&&) (vplain (sfuel ss) ss st)
       (match lookup_tag g a with
        | Some t ->
          (match t with
           | TStr s1 ->
             (match lookup_tag g b with
              | Some t0 ->
                (match t0 with
                 | TStr s2 -> (&&) ((&&) ((=) st s1) ((=) st s2)) (rest g)
                 | _ -> false)
              | None -> false)
           | _ -> false)
        | None -> false)
   | IPool (t, o) ->
     (&&) ((&&) (elem_ok ss t) (negb (has_links ss t)))
       (rest ((o, (TPool t)) :: g))
   | IPoolMake (t, p, o, es) ->
     (&&)
       ((&&)
         ((&&) (negb nofail)
           (match pool_ty g o with
            | Some t' -> ety_eqb t t'
            | None -> false)) (init_ok ss fs g t es))
       (rest ((p, (TPtr (true, false, t))) :: g))
   | IFree (o, a) ->
     (match pool_ty g o with
      | Some t ->
        (&&)
          (match a with
           | AExp e -> is_num ss fs g e
           | AName p ->
             (match ptr_tag g p with
              | Some p0 ->
                let (p1, t') = p0 in
                let (b, _) = p1 in if b then ety_eqb t t' else false
              | None -> false)
           | ANull -> false) (rest g)
      | None -> false)
   | IRecBuf (o, ks) ->
     (&&)
       ((&&)
         ((&&) ((&&) (negb (is_nil ks)) (nodup_str ks))
           ((<=) (length ks) (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ
             0))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))))
         (forallb (fun k ->
           match kind_fields ss k with
           | Some _ -> true
           | None -> false) ks)) (rest ((o, (TRec ks)) :: g))
   | IRecPush (o, ks, k, es) ->
     (&&)
       (match lookup_tag g o with
        | Some t ->
          (match t with
           | TRec ks' ->
             (&&) ((&&) (str_list_eqb ks ks') (existsb ((=) k) ks))
               (match kind_fields ss k with
                | Some fs0 -> rec_vals_ok ss fs g fs0 es
                | None -> false)
           | _ -> false)
        | None -> false) (rest g)
   | IForEach (_, o, ks, hs, dflt) ->
     let hide = ("$rk", (TStr "")) :: (("$loop", (TStr "")) :: ((o, (TStr
       "")) :: ((((^) o "$j"), TLoop) :: g)))
     in
     (&&)
       (match lookup_tag g o with
        | Some t ->
          (match t with
           | TRec ks' ->
             (&&)
               ((&&)
                 ((&&)
                   ((&&) (str_list_eqb ks ks')
                     (nodup_str (map (fun h -> fst (fst h)) hs)))
                   (forallb (fun h -> existsb ((=) (fst (fst h))) ks) hs))
                 (match dflt with
                  | Some b -> (&&) (forallb handler_ok b) (chk_list hide b)
                  | None ->
                    forallb (fun k ->
                      existsb (fun h -> (=) (fst (fst h)) k) hs) ks))
               (let rec chs = function
                | [] -> true
                | p :: r ->
                  let (p0, b) = p in
                  let (k, rb) = p0 in
                  (&&)
                    (match kind_fields ss k with
                     | Some fs0 ->
                       (&&) (forallb handler_ok b)
                         (chk_list (app (binder_tags rb fs0) hide) b)
                     | None -> false) (chs r)
                in chs hs)
           | _ -> false)
        | None -> false) (rest g)
   | IRecMark (o, m, ks) ->
     (match lookup_tag g o with
      | Some t ->
        (match t with
         | TRec ks' ->
           (match lookup_tag g m with
            | Some _ -> false
            | None ->
              (&&) ((&&) (str_list_eqb ks ks') (rec_fixed ss ks))
                (rest ((m, (TStr ((^) "#mark" o))) :: g)))
         | _ -> false)
      | None -> false)
   | IRecTrunc (o, m, ks) ->
     (match lookup_tag g o with
      | Some t ->
        (match t with
         | TRec ks' ->
           (match lookup_tag g m with
            | Some t0 ->
              (match t0 with
               | TStr mk0 ->
                 (&&) ((&&) (str_list_eqb ks ks') ((=) mk0 ((^) "#mark" o)))
                   (rest g)
               | _ -> false)
            | None -> false)
         | _ -> false)
      | None -> false)
   | IRecClear (o, ks) ->
     (match lookup_tag g o with
      | Some t ->
        (match t with
         | TRec ks' -> (&&) (str_list_eqb ks ks') (rest g)
         | _ -> false)
      | None -> false)
   | ICheck c -> (&&) ((&&) (is_cond ss fs g c) (negb (sx_calls c))) (rest g)
   | _ -> false)

(** val chk_k :
    sdecl list -> fn list -> bool -> env -> item list -> (env -> bool) -> bool **)

let rec chk_k ss fs nofail g b k =
  match b with
  | [] -> k g
  | x :: r -> chk_item ss fs nofail g x (fun g' -> chk_k ss fs nofail g' r k)

(** val fkind_eqb : fkind -> fkind -> bool **)

let fkind_eqb a b =
  match a with
  | FRoot -> (match b with
              | FRoot -> true
              | _ -> false)
  | FBool -> (match b with
              | FBool -> true
              | _ -> false)
  | FVoid -> (match b with
              | FVoid -> true
              | _ -> false)
  | FVal t -> (match b with
               | FVal t' -> ety_eqb t t'
               | _ -> false)
  | FPtrT t -> (match b with
                | FPtrT t' -> ety_eqb t t'
                | _ -> false)
  | FObj s -> (match b with
               | FObj s' -> (=) s s'
               | _ -> false)
  | FClos -> false

(** val ref_sig_eqb : param list -> param list -> bool **)

let ref_sig_eqb a b =
  let sg = fun ps ->
    flat_map (fun p ->
      match p with
      | PVal (_, _) -> []
      | PRef (t, _) -> (false, t) :: []
      | PBuf (t, _) -> (true, t) :: []
      | _ -> []) ps
  in
  (&&) ((=) (length (sg a)) (length (sg b)))
    (forallb (fun xy ->
      (&&) (eqb (fst (fst xy)) (fst (snd xy)))
        (ety_eqb (snd (fst xy)) (snd (snd xy)))) (combine (sg a) (sg b)))

(** val fkind_nofail : fkind -> bool **)

let fkind_nofail = function
| FRoot -> false
| FBool -> false
| _ -> true

(** val ret_ok : sdecl list -> fn list -> fn -> env -> bool **)

let ret_ok ss fs h g =
  match h.fn_kind with
  | FVal t -> (match h.fn_ret with
               | AExp e -> fits ss fs g t e
               | _ -> false)
  | FPtrT t ->
    (match h.fn_ret with
     | AExp _ -> false
     | AName p ->
       (match ptr_tag g p with
        | Some p0 -> let (_, t') = p0 in ety_eqb t t'
        | None -> false)
     | ANull -> true)
  | FObj s ->
    (match h.fn_ret with
     | AName x ->
       (match lookup_tag g x with
        | Some t -> (match t with
                     | TStr s' -> (=) s s'
                     | _ -> false)
        | None -> false)
     | _ -> false)
  | FClos -> false
  | _ -> true

(** val fn_env : sdecl list -> string option -> fn -> env **)

let fn_env ss this h =
  let g0 = rev (param_tags ss h.fn_params) in
  ("$fn", (TStr
  (match this with
   | Some _ -> (^) "." h.fn_name
   | None -> h.fn_name))) :: (app
                               (match h.fn_kind with
                                | FRoot -> []
                                | FVal t -> ("$rk", (TVar t)) :: []
                                | FPtrT t ->
                                  ("$rk", (TPtr (false, false, t))) :: []
                                | FObj s -> ("$rk", (TStr s)) :: []
                                | FClos -> []
                                | _ -> ("$rk", (TStr "")) :: [])
                               (match this with
                                | Some s ->
                                  app g0 (rev (struct_tags ss true s "this"))
                                | None -> g0))

(** val chk_fn : sdecl list -> fn list -> string option -> fn -> bool **)

let chk_fn ss fs this h =
  let own = own_names ss h in
  let member_names =
    match this with
    | Some s ->
      (match find_struct ss s with
       | Some d ->
         app (map fd_name d.sd_fields) (map (fun f -> f.fn_name) d.sd_methods)
       | None -> [])
    | None -> []
  in
  (&&)
    ((&&)
      ((&&)
        ((&&)
          ((&&) (forallb (param_ok ss) h.fn_params)
            (match h.fn_kind with
             | FRoot ->
               forallb (fun p ->
                 match p with
                 | PVal (t, _) ->
                   (match t with
                    | TyChar -> false
                    | TyStruct _ -> false
                    | TyF32 -> false
                    | TyF64 -> false
                    | _ -> true)
                 | _ -> false) h.fn_params
             | FVal t -> (||) (is_arith_t t) (ety_eqb t TyBool)
             | FPtrT t -> elem_ok ss t
             | FObj s -> vplain (sfuel ss) ss s
             | _ -> true)) (nodup_str own))
        (forallb (fun n0 ->
          (&&) (negb (existsb ((=) n0) member_names)) (negb ((=) n0 "this")))
          own))
      (if match this with
          | Some s -> mrecursive (methods_of ss s) h
          | None -> recursive fs None h
       then (&&)
              ((&&)
                ((&&)
                  (match h.fn_kind with
                   | FBool -> true
                   | FVoid -> true
                   | FVal t -> (||) (is_arith_t t) (ety_eqb t TyBool)
                   | _ -> false)
                  (forallb (fun p ->
                    match p with
                    | PVal (_, _) -> true
                    | PRef (_, _) -> true
                    | PBuf (_, _) -> true
                    | _ -> false) h.fn_params))
                (forallb rec_item_ok h.fn_body))
              (forallb (fun g ->
                (&&) (fkind_eqb g.fn_kind h.fn_kind)
                  (ref_sig_eqb g.fn_params h.fn_params))
                (match this with
                 | Some s -> mrec_group (methods_of ss s) h.fn_name
                 | None -> rec_group fs h.fn_name))
       else true))
    (chk_k ss fs (fkind_nofail h.fn_kind) (fn_env ss this h) h.fn_body
      (ret_ok ss fs h))

(** val sdecl_ok : sdecl list -> fn list -> string list -> sdecl -> bool **)

let sdecl_ok ss fs earlier d =
  let s = d.sd_name in
  (&&)
    ((&&)
      ((&&)
        ((&&)
          ((&&)
            (nodup_str
              (app (map fd_name d.sd_fields)
                (map (fun f -> f.fn_name) d.sd_methods)))
            ((||) (negb (is_nil d.sd_fields))
              ((&&) (is_nil d.sd_methods)
                (match d.sd_ctor with
                 | Some _ -> false
                 | None ->
                   (match d.sd_dtor with
                    | Some _ -> false
                    | None -> true)))))
          (forallb (fun fd ->
            match fd with
            | FScalar (t0, _, init) ->
              (match t0 with
               | TyInt ->
                 (match init with
                  | XNum z0 -> Z.leb (Z.abs z0) int_max
                  | _ -> false)
               | TyChar ->
                 (match init with
                  | XChr z0 -> char_ok z0
                  | _ -> false)
               | TyStruct _ -> false
               | TyU32 ->
                 (match init with
                  | XNum z0 ->
                    (&&) (Z.leb (Z.abs z0) int_max)
                      (in_t
                        (match fd with
                         | FScalar (t, _, _) -> t
                         | _ -> TyInt) z0)
                  | XNumT (t', z0) ->
                    (&&) (lit_ok t' z0)
                      (in_t
                        (match fd with
                         | FScalar (t, _, _) -> t
                         | _ -> TyInt) z0)
                  | _ -> false)
               | TyI64 ->
                 (match init with
                  | XNum z0 ->
                    (&&) (Z.leb (Z.abs z0) int_max)
                      (in_t
                        (match fd with
                         | FScalar (t, _, _) -> t
                         | _ -> TyInt) z0)
                  | XNumT (t', z0) ->
                    (&&) (lit_ok t' z0)
                      (in_t
                        (match fd with
                         | FScalar (t, _, _) -> t
                         | _ -> TyInt) z0)
                  | _ -> false)
               | TyU64 ->
                 (match init with
                  | XNum z0 ->
                    (&&) (Z.leb (Z.abs z0) int_max)
                      (in_t
                        (match fd with
                         | FScalar (t, _, _) -> t
                         | _ -> TyInt) z0)
                  | XNumT (t', z0) ->
                    (&&) (lit_ok t' z0)
                      (in_t
                        (match fd with
                         | FScalar (t, _, _) -> t
                         | _ -> TyInt) z0)
                  | _ -> false)
               | TyBool -> (match init with
                            | XBool _ -> true
                            | _ -> false)
               | TyF32 ->
                 (match init with
                  | XFlt (f32, t) -> if f32 then flit_ok t else false
                  | _ -> false)
               | TyF64 ->
                 (match init with
                  | XFlt (f32, t) -> if f32 then false else flit_ok t
                  | _ -> false)
               | _ ->
                 (match init with
                  | XNum z0 ->
                    (&&) (Z.leb (Z.abs z0) int_max)
                      (in_t
                        (match fd with
                         | FScalar (t, _, _) -> t
                         | _ -> TyInt) z0)
                  | _ -> false))
            | FPtr (t, _) ->
              (match t with
               | TyStruct s' -> (||) ((=) s' s) (elem_ok ss (TyStruct s'))
               | _ -> elem_ok ss t)
            | FBuf (t, _) -> elem_ok ss t
            | FStruct (s', _) ->
              (&&) ((&&) (existsb ((=) s') earlier) (link_free ss s'))
                (match find_struct ss s' with
                 | Some d' ->
                   (match d'.sd_ctor with
                    | Some c -> is_nil c.fn_params
                    | None -> true)
                 | None -> false)
            | FLink (_, _, _, _, _) -> plain (sfuel ss) ss s
            | FText (lt, _) -> text_len_t lt
            | FArrF (t, lt, _) ->
              (&&) ((&&) (is_scalar t) (negb (is_flt_t t))) (text_len_t lt)
            | FFn (_, _, _, _) -> false
            | FBase b -> existsb ((=) b) earlier) d.sd_fields))
        (match d.sd_ctor with
         | Some c ->
           (match c.fn_kind with
            | FVoid ->
              (&&)
                (forallb (fun p ->
                  match p with
                  | PStruct (_, _) -> false
                  | _ -> true) c.fn_params) (chk_fn ss fs (Some s) c)
            | _ -> false)
         | None -> true))
      (match d.sd_dtor with
       | Some b ->
         (&&)
           (forallb (fun pl -> match snd pl with
                               | KPtr _ -> false
                               | _ -> true) (lfs ss s))
           (chk_fn ss fs (Some s) (dtor_fn b))
       | None -> true))
    (forallb (fun m ->
      match m.fn_kind with
      | FRoot -> false
      | _ -> chk_fn ss fs (Some s) m) d.sd_methods)

(** val structs_ok :
    sdecl list -> fn list -> string list -> sdecl list -> bool **)

let rec structs_ok ss fs earlier = function
| [] -> true
| d :: r ->
  (&&) (sdecl_ok ss fs earlier d)
    (structs_ok ss fs (app earlier (d.sd_name :: [])) r)

(** val root_ok : file -> fn -> bool **)

let root_ok f rt =
  match rt.fn_kind with
  | FRoot ->
    (&&) (match inline_root f rt with
          | Some _ -> true
          | None -> false) (wf [] (elab_root f rt))
  | _ -> true

(** val check_file0 : file -> bool **)

let check_file0 f =
  let ss = f.fl_structs in
  (&&)
    ((&&)
      ((&&)
        ((&&)
          ((&&) (nodup_str (map (fun s -> s.sd_name) ss))
            (nodup_str (map (fun f0 -> f0.fn_name) f.fl_fns)))
          (forallb (fun d ->
            forallb (fun n0 ->
              negb (existsb ((=) n0) (map (fun f0 -> f0.fn_name) f.fl_fns)))
              (app (map (fun f0 -> f0.fn_name) d.sd_methods)
                (map fd_name d.sd_fields))) ss))
        (structs_ok ss f.fl_fns [] ss))
      (forallb (chk_fn ss f.fl_fns None) f.fl_fns))
    (forallb (root_ok f) f.fl_fns)

(** val concat_map : ('a1 -> string) -> 'a1 list -> string **)

let rec concat_map f = function
| [] -> ""
| x :: r -> (^) (f x) (concat_map f r)

(** val sep : ('a1 -> string) -> 'a1 list -> string **)

let rec sep f = function
| [] -> ""
| x :: r ->
  (match r with
   | [] -> f x
   | _ :: _ -> (^) (f x) ((^) ", " (sep f r)))

(** val sepj : string list -> string **)

let sepj l =
  sep (fun z0 -> z0) l

(** val nl : string **)

let nl =
  (* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

    ((ascii_of_nat (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))))))))))), "")

(** val quote : string **)

let quote =
  (* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

    ((ascii_of_nat (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       0))))))))))))))))))))))))))))))))))), "")

(** val char_lit : Zbig.t -> string **)

let char_lit z0 =
  (^) "'"
    ((^)
      ((* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

      ((ascii_of_nat (Z.to_nat z0)), "")) "'")

(** val split_on : char -> string -> string list **)

let rec split_on c s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> "" :: [])
    (fun d r ->
    if (=) c d
    then "" :: (split_on c r)
    else (match split_on c r with
          | [] ->
            ((* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

              (d, "")) :: []
          | x :: xs ->
            ((* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

              (d, x)) :: xs))
    s

(** val trim_sp : string -> string **)

let rec trim_sp s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> s)
    (fun a r ->
    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
      (fun b b0 b1 b2 b3 b4 b5 b6 ->
      if b
      then s
      else if b0
           then s
           else if b1
                then s
                else if b2
                     then s
                     else if b3
                          then s
                          else if b4
                               then if b5
                                    then s
                                    else if b6 then s else trim_sp r
                               else s)
      a)
    s

(** val has_dollar : string -> bool **)

let rec has_dollar s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> false)
    (fun c r -> (||) ((=) c '$') (has_dollar r))
    s

(** val last_dseg : string -> string -> string **)

let rec last_dseg s acc =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> acc)
    (fun c r ->
    if (=) c '$'
    then last_dseg r ""
    else last_dseg r
           ((^) acc
             ((* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

             (c, ""))))
    s

(** val lam_targ_text : string -> string **)

let lam_targ_text a =
  if has_dollar a then (^) "decltype(" ((^) (last_dseg a "") ")") else a

(** val nm : string -> string **)

let nm x0 =
  let x =
    if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
         "this." x0
    then substring (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ 0)))))
           (sub (length0 x0) (Stdlib.Int.succ (Stdlib.Int.succ
             (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0)))))) x0
    else x0
  in
  (match index 0 "<" x with
   | Some i ->
     if has_dollar x
     then (^) (substring 0 i x)
            ((^) "<"
              ((^)
                (sepj
                  (map (fun a -> lam_targ_text (trim_sp a))
                    (split_on ','
                      (substring (Stdlib.Int.succ i)
                        (sub (sub (length0 x) (Stdlib.Int.succ i))
                          (Stdlib.Int.succ 0)) x)))) ">"))
     else x
   | None -> x)

(** val prec : sx -> int **)

let rec prec = function
| XNum z0 ->
  if Z.ltb z0 Zbig.zero
  then Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))
  else 0
| XLt (_, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ 0))))))))
| XLe (_, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ 0))))))))
| XGt (_, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ 0))))))))
| XGe (_, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ 0))))))))
| XEq (_, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ 0)))))))))
| XNe (_, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ 0)))))))))
| XAnd (_, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ 0)))))))))))))
| XNot _ -> Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))
| XLtSize (_, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ 0))))))))
| XDeref _ -> Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))
| XArith (o, _, _) ->
  (match o with
   | AMul ->
     Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ 0))))
   | _ ->
     Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ 0))))))
| XNotNull _ ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ 0)))))))))
| XDiv (_, _, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ 0))))
| XLtSizeof (_, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ 0))))))))
| XOr (_, _) ->
  Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))))))))))))))
| XNumT (_, z0) ->
  if Z.ltb z0 Zbig.zero
  then Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))
  else 0
| XFlt (_, t) ->
  ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

     (fun _ -> 0)
     (fun a _ ->
     (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
       (fun b b0 b1 b2 b3 b4 b5 b6 ->
       if b
       then if b0
            then 0
            else if b1
                 then if b2
                      then if b3
                           then 0
                           else if b4
                                then if b5
                                     then 0
                                     else if b6
                                          then 0
                                          else Stdlib.Int.succ
                                                 (Stdlib.Int.succ
                                                 (Stdlib.Int.succ 0))
                                else 0
                      else 0
                 else 0
       else 0)
       a)
     t)
| XBit (o, _, _) ->
  (match o with
   | SAnd ->
     Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))))))))))
   | SOr ->
     Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ 0))))))))))))
   | SXor ->
     Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       0)))))))))))
   | _ ->
     Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0)))))))
| XUn (_, _) -> Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))
| XSDeref _ -> Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))
| XPAt (tr, _, _) ->
  if tr then Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0)) else 0
| _ -> 0

(** val pc : sx -> string **)

let rec pc e =
  let sub0 = fun lvl x ->
    if (<=) (prec x) lvl then pc x else (^) "(" ((^) (pc x) ")")
  in
  let bin = fun lvl a op b ->
    (^) (sub0 lvl a)
      ((^) " " ((^) op ((^) " " (sub0 (sub lvl (Stdlib.Int.succ 0)) b))))
  in
  (match e with
   | XNum z0 -> string_of_Z z0
   | XChr z0 -> char_lit z0
   | XVar x -> nm x
   | XLt (a, b) ->
     bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ 0))))))))) a "<" b
   | XLe (a, b) ->
     bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ 0))))))))) a "<=" b
   | XGt (a, b) ->
     bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ 0))))))))) a ">" b
   | XGe (a, b) ->
     bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ 0))))))))) a ">=" b
   | XEq (a, b) ->
     bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ 0)))))))))) a "==" b
   | XNe (a, b) ->
     bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ 0)))))))))) a "!=" b
   | XAnd (a, b) ->
     bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ 0)))))))))))))) a "&&" b
   | XNot a ->
     (^) "!" (sub0 (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))) a)
   | XLtSize (a, b) ->
     (^)
       (sub0 (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ 0)))))))) a) ((^) " < " ((^) (nm b) ".size()"))
   | XDeref p -> (^) "*" (nm p)
   | XIndex (b, i) -> (^) (nm b) ((^) "[" ((^) (pc i) "]"))
   | XArith (o, a, b) ->
     (match o with
      | AAdd ->
        bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0)))))) a "+" b
      | ASub ->
        bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0)))))) a "-" b
      | AMul ->
        bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ 0))))) a "*" b)
   | XArrow (p, f) -> (^) (nm p) ((^) "->" f)
   | XIndexF (b, i, f) -> (^) (nm b) ((^) "[" ((^) (pc i) ((^) "]." f)))
   | XNotNull p -> (^) (nm p) " != nullptr"
   | XDiv (rem0, a, b) ->
     if rem0
     then bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ 0))))) a "%" b
     else bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ 0))))) a "/" b
   | XFits (_, _, _) -> ""
   | XPtrOf p -> nm p
   | XNull -> "nullptr"
   | XSizeof s -> (^) "sizeof(" ((^) (nm s) ")")
   | XLtSizeof (a, s) ->
     (^)
       (sub0 (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
         (Stdlib.Int.succ 0)))))))) a) ((^) " < sizeof(" ((^) (nm s) ")"))
   | XOr (a, b) ->
     bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))))))))))))))) a
       "||" b
   | XCall (_, g, args) ->
     (match args with
      | [] ->
        (^) (if (=) g "$list" then "" else nm g)
          ((^) (if (=) g "$list" then "{" else "(")
            ((^)
              (let rec ps = function
               | [] -> ""
               | x :: r ->
                 (match r with
                  | [] -> pc x
                  | _ :: _ -> (^) (pc x) ((^) ", " (ps r)))
               in ps args) (if (=) g "$list" then "}" else ")")))
      | s :: l ->
        (match s with
         | XVar o ->
           (match l with
            | [] ->
              if (=) g "$recat"
              then (^) (nm o) ".bytes()"
              else if (=) g "$list"
                   then (^) "{" ((^) (nm o) "}")
                   else (^) (nm g) ((^) "(" ((^) (nm o) ")"))
            | _ :: _ ->
              (^) (if (=) g "$list" then "" else nm g)
                ((^) (if (=) g "$list" then "{" else "(")
                  ((^)
                    (let rec ps = function
                     | [] -> ""
                     | x :: r ->
                       (match r with
                        | [] -> pc x
                        | _ :: _ -> (^) (pc x) ((^) ", " (ps r)))
                     in ps args) (if (=) g "$list" then "}" else ")"))))
         | _ ->
           (^) (if (=) g "$list" then "" else nm g)
             ((^) (if (=) g "$list" then "{" else "(")
               ((^)
                 (let rec ps = function
                  | [] -> ""
                  | x :: r ->
                    (match r with
                     | [] -> pc x
                     | _ :: _ -> (^) (pc x) ((^) ", " (ps r)))
                  in ps args) (if (=) g "$list" then "}" else ")")))))
   | XGet a -> (^) (pc a) ".get()"
   | XNumT (t, z0) ->
     (^) (string_of_Z z0)
       (match t with
        | TyU32 -> "u"
        | TyI64 -> "ll"
        | _ -> "ull")
   | XBool b -> if b then "true" else "false"
   | XCast (t, a) ->
     (^) "static_cast<"
       ((^)
         (match t with
          | TyInt -> "int"
          | TyChar -> "char"
          | TyStruct s -> s
          | TyU32 -> "unsigned"
          | TyI64 -> "long long"
          | TyU64 -> "unsigned long long"
          | TyBool -> "bool"
          | TyF32 -> "float"
          | TyF64 -> "double"
          | TyI8 -> "signed char"
          | TyU8 -> "unsigned char"
          | TyI16 -> "short"
          | TyU16 -> "unsigned short") ((^) ">(" ((^) (pc a) ")")))
   | XSize b -> (^) (nm b) ".size()"
   | XFlt (f, t) -> (^) t (if f then "f" else "")
   | XBit (o, a, b) ->
     (match o with
      | SAnd ->
        bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          0))))))))))) a "&" b
      | SOr ->
        bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ 0))))))))))))) a "|" b
      | SXor ->
        bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ 0)))))))))))) a "^" b
      | SShl ->
        bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          0))))))) a "<<" b
      | SShr ->
        bin (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          0))))))) a ">>" b)
   | XUn (neg, a) ->
     if neg
     then (^) "-"
            (match a with
             | XUn (neg0, _) ->
               if neg0
               then (^) "(" ((^) (pc a) ")")
               else ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                       (fun _ ->
                       sub0 (Stdlib.Int.succ (Stdlib.Int.succ
                         (Stdlib.Int.succ 0))) a)
                       (fun a0 _ ->
                       (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                         (fun b b0 b1 b2 b3 b4 b5 b6 ->
                         if b
                         then if b0
                              then sub0 (Stdlib.Int.succ (Stdlib.Int.succ
                                     (Stdlib.Int.succ 0))) a
                              else if b1
                                   then if b2
                                        then if b3
                                             then sub0 (Stdlib.Int.succ
                                                    (Stdlib.Int.succ
                                                    (Stdlib.Int.succ 0))) a
                                             else if b4
                                                  then if b5
                                                       then sub0
                                                              (Stdlib.Int.succ
                                                              (Stdlib.Int.succ
                                                              (Stdlib.Int.succ
                                                              0))) a
                                                       else if b6
                                                            then sub0
                                                                   (Stdlib.Int.succ
                                                                   (Stdlib.Int.succ
                                                                   (Stdlib.Int.succ
                                                                   0))) a
                                                            else (^) "("
                                                                   ((^)
                                                                    (pc a)
                                                                    ")")
                                                  else sub0 (Stdlib.Int.succ
                                                         (Stdlib.Int.succ
                                                         (Stdlib.Int.succ
                                                         0))) a
                                        else sub0 (Stdlib.Int.succ
                                               (Stdlib.Int.succ
                                               (Stdlib.Int.succ 0))) a
                                   else sub0 (Stdlib.Int.succ
                                          (Stdlib.Int.succ (Stdlib.Int.succ
                                          0))) a
                         else sub0 (Stdlib.Int.succ (Stdlib.Int.succ
                                (Stdlib.Int.succ 0))) a)
                         a0)
                       (pc a))
             | _ ->
               ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                  (fun _ ->
                  sub0 (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                    0))) a)
                  (fun a0 _ ->
                  (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                    (fun b b0 b1 b2 b3 b4 b5 b6 ->
                    if b
                    then if b0
                         then sub0 (Stdlib.Int.succ (Stdlib.Int.succ
                                (Stdlib.Int.succ 0))) a
                         else if b1
                              then if b2
                                   then if b3
                                        then sub0 (Stdlib.Int.succ
                                               (Stdlib.Int.succ
                                               (Stdlib.Int.succ 0))) a
                                        else if b4
                                             then if b5
                                                  then sub0 (Stdlib.Int.succ
                                                         (Stdlib.Int.succ
                                                         (Stdlib.Int.succ
                                                         0))) a
                                                  else if b6
                                                       then sub0
                                                              (Stdlib.Int.succ
                                                              (Stdlib.Int.succ
                                                              (Stdlib.Int.succ
                                                              0))) a
                                                       else (^) "("
                                                              ((^) (pc a) ")")
                                             else sub0 (Stdlib.Int.succ
                                                    (Stdlib.Int.succ
                                                    (Stdlib.Int.succ 0))) a
                                   else sub0 (Stdlib.Int.succ
                                          (Stdlib.Int.succ (Stdlib.Int.succ
                                          0))) a
                              else sub0 (Stdlib.Int.succ (Stdlib.Int.succ
                                     (Stdlib.Int.succ 0))) a
                    else sub0 (Stdlib.Int.succ (Stdlib.Int.succ
                           (Stdlib.Int.succ 0))) a)
                    a0)
                  (pc a)))
     else (^) "~"
            (sub0 (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))) a)
   | XIdxOf (o, p) -> (^) (nm o) ((^) ".index_of(" ((^) (nm p) ")"))
   | XStr t ->
     (* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

       ((ascii_of_nat (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
          0))))))))))))))))))))))))))))))))))),
       ((^) t
         ((* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

         ((ascii_of_nat (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
            (Stdlib.Int.succ 0))))))))))))))))))))))))))))))))))), ""))))
   | XSDeref p -> (^) "*" (nm p)
   | XAlive p -> (^) (nm p) ".alive()"
   | XPAt (tr, o, i) ->
     (^) (if tr then "*" else "") ((^) (nm o) ((^) "[" ((^) (pc i) "]")))
   | XEmpty o -> (^) (nm o) ".empty()"
   | XCond (_, c, a, b) ->
     (^) "("
       ((^)
         (sub0 (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
           0))))))))))))))) c)
         ((^) " ? " ((^) (pc a) ((^) " : " ((^) (pc b) ")"))))))

(** val cty : ety -> string **)

let cty = function
| TyInt -> "int"
| TyChar -> "char"
| TyStruct s -> s
| TyU32 -> "unsigned"
| TyI64 -> "long long"
| TyU64 -> "unsigned long long"
| TyBool -> "bool"
| TyF32 -> "float"
| TyF64 -> "double"
| TyI8 -> "signed char"
| TyU8 -> "unsigned char"
| TyI16 -> "short"
| TyU16 -> "unsigned short"

(** val aop_name : aop -> string **)

let aop_name = function
| AAdd -> "add"
| ASub -> "sub"
| AMul -> "mul"

(** val mx :
    (ety -> ety) -> (string -> sx) -> (string -> string) -> (string ->
    string) -> (int -> string -> sx list -> sx) -> (sx -> sx) -> sx -> sx **)

let rec mx ft fv fnm fg fxc fsp = function
| XVar x -> fv x
| XLt (a, b) -> XLt ((mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XLe (a, b) -> XLe ((mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XGt (a, b) -> XGt ((mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XGe (a, b) -> XGe ((mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XEq (a, b) -> XEq ((mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XNe (a, b) -> XNe ((mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XAnd (a, b) ->
  XAnd ((mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XNot a -> XNot (mx ft fv fnm fg fxc fsp a)
| XLtSize (a, b) -> XLtSize ((mx ft fv fnm fg fxc fsp a), (fnm b))
| XDeref p -> fsp (XDeref (fnm p))
| XIndex (b, i) -> XIndex ((fnm b), (mx ft fv fnm fg fxc fsp i))
| XArith (o, a, b) ->
  XArith (o, (mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XArrow (p, f) -> fsp (XArrow ((fnm p), f))
| XIndexF (b, i, f) -> XIndexF ((fnm b), (mx ft fv fnm fg fxc fsp i), f)
| XNotNull p -> fsp (XNotNull (fnm p))
| XDiv (m, a, b) ->
  XDiv (m, (mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XFits (o, a, b) ->
  XFits (o, (mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XPtrOf p -> XPtrOf (fnm p)
| XSizeof s -> XSizeof (fnm s)
| XLtSizeof (a, s) -> XLtSizeof ((mx ft fv fnm fg fxc fsp a), (fnm s))
| XOr (a, b) -> XOr ((mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XCall (site, g, args) ->
  fxc site (fg g) (map (mx ft fv fnm fg fxc fsp) args)
| XGet a -> XGet (mx ft fv fnm fg fxc fsp a)
| XNumT (t, z0) -> XNumT ((ft t), z0)
| XCast (t, a) -> XCast ((ft t), (mx ft fv fnm fg fxc fsp a))
| XSize b -> XSize (fnm b)
| XBit (o, a, b) ->
  XBit (o, (mx ft fv fnm fg fxc fsp a), (mx ft fv fnm fg fxc fsp b))
| XUn (n0, a) -> XUn (n0, (mx ft fv fnm fg fxc fsp a))
| XIdxOf (o, p) -> XIdxOf ((fnm o), (fnm p))
| XSDeref p -> fsp (XSDeref (fnm p))
| XAlive p -> fsp (XAlive (fnm p))
| XPAt (tr, o, i) -> fsp (XPAt (tr, (fnm o), (mx ft fv fnm fg fxc fsp i)))
| XEmpty o -> XEmpty (fnm o)
| XCond (t, c, a, b) ->
  XCond ((ft t), (mx ft fv fnm fg fxc fsp c), (mx ft fv fnm fg fxc fsp a),
    (mx ft fv fnm fg fxc fsp b))
| x -> x

(** val ma :
    (ety -> ety) -> (string -> sx) -> (string -> string) -> (string ->
    string) -> (int -> string -> sx list -> sx) -> (sx -> sx) -> arg -> arg **)

let ma ft fv fnm fg fxc fsp = function
| AExp e -> AExp (mx ft fv fnm fg fxc fsp e)
| AName x -> AName (fnm x)
| ANull -> ANull

(** val md : (ety -> ety) -> (string -> string) -> cdst -> cdst **)

let md ft fnm = function
| DVar (t, x) -> DVar ((ft t), (fnm x))
| DAuto x -> DAuto (fnm x)
| DSet x -> DSet (fnm x)
| DPtr (t, p) -> DPtr ((ft t), (fnm p))
| DPtrSet (t, p) -> DPtrSet ((ft t), (fnm p))
| DObj (s, x) -> DObj (s, (fnm x))
| DObjSet (s, x) -> DObjSet (s, (fnm x))
| x -> x

(** val mc : (string -> string) -> (string -> string) -> callee -> callee **)

let mc fnm fg = function
| CFree g -> CFree (fg g)
| CMeth (s, r, m) -> CMeth (s, (fnm r), m)

(** val mp : (ety -> ety) -> (string -> string) -> param -> param **)

let mp ft fnm = function
| PVal (t, x) -> PVal ((ft t), (fnm x))
| PRef (t, x) -> PRef ((ft t), (fnm x))
| PPtr (t, x) -> PPtr ((ft t), (fnm x))
| PBuf (t, x) -> PBuf ((ft t), (fnm x))
| PStruct (s, x) -> PStruct (s, (fnm x))
| PObjV (s, x) -> PObjV (s, (fnm x))
| PFn (rk, pts, x) ->
  PFn ((match rk with
        | FVal t -> FVal (ft t)
        | _ -> rk), (map ft pts), (fnm x))
| PPool (t, x) -> PPool ((ft t), (fnm x))

(** val mk : (ety -> ety) -> fkind -> fkind **)

let mk ft k = match k with
| FVal t -> FVal (ft t)
| FPtrT t -> FPtrT (ft t)
| _ -> k

(** val mfp :
    (ety -> ety) -> (string -> sx) -> (string -> string) -> (string ->
    string) -> (int -> string -> sx list -> sx) -> (sx -> sx) -> fpinit ->
    fpinit **)

let mfp ft fv fnm fg fxc fsp = function
| FPName g -> FPName (fg g)
| FPCond (c, g1, g2) -> FPCond ((mx ft fv fnm fg fxc fsp c), (fg g1), (fg g2))

(** val mi :
    (ety -> ety) -> (string -> sx) -> (string -> string) -> (string ->
    string) -> (int -> string -> sx list -> sx) -> (callee -> arg list -> arg
    list) -> (sx -> sx) -> (item -> item) -> item -> item **)

let rec mi ft fv fnm fg fxc fca fsp fit it =
  let ml =
    let rec ml = function
    | [] -> []
    | x :: r -> (mi ft fv fnm fg fxc fca fsp fit x) :: (ml r)
    in ml
  in
  let mh =
    let rec mh = function
    | [] -> []
    | p :: r ->
      let (p0, b) = p in let (k, rb) = p0 in ((k, (fnm rb)), (ml b)) :: (mh r)
    in mh
  in
  fit
    (match it with
     | IScope o -> IScope (fnm o)
     | IScratch o -> IScratch (fnm o)
     | IBuf (t, o) -> IBuf ((ft t), (fnm o))
     | IVar (t, x, e) -> IVar ((ft t), (fnm x), (mx ft fv fnm fg fxc fsp e))
     | ISet (x, e) -> ISet ((fnm x), (mx ft fv fnm fg fxc fsp e))
     | IRead x -> IRead (fnm x)
     | IArith (op, x, a, b) ->
       IArith (op, (fnm x), (mx ft fv fnm fg fxc fsp a),
         (mx ft fv fnm fg fxc fsp b))
     | IPtrNull (t, p) -> IPtrNull ((ft t), (fnm p))
     | IPtrMake (t, p, o, es) ->
       IPtrMake ((ft t), (fnm p), (fnm o), (map (mx ft fv fnm fg fxc fsp) es))
     | IPush (o, es) -> IPush ((fnm o), (map (mx ft fv fnm fg fxc fsp) es))
     | IPtrAddr (t, p, o, i) ->
       IPtrAddr ((ft t), (fnm p), (fnm o), (mx ft fv fnm fg fxc fsp i))
     | IPtrCopy (t, p, q) -> IPtrCopy ((ft t), (fnm p), (fnm q))
     | IPtrSet (t, p, q) -> IPtrSet ((ft t), (fnm p), (fnm q))
     | IPtrSetNull (t, p) -> IPtrSetNull ((ft t), (fnm p))
     | IStore (p, e) -> IStore ((fnm p), (mx ft fv fnm fg fxc fsp e))
     | IWrite (o, i, e) ->
       IWrite ((fnm o), (mx ft fv fnm fg fxc fsp i),
         (mx ft fv fnm fg fxc fsp e))
     | ITrunc (o, n0) -> ITrunc ((fnm o), (mx ft fv fnm fg fxc fsp n0))
     | IClear o -> IClear (fnm o)
     | IIf (c, t, f) -> IIf ((mx ft fv fnm fg fxc fsp c), (ml t), (ml f))
     | IFor (k, n0, post, b) ->
       IFor ((fnm k), (mx ft fv fnm fg fxc fsp n0), post, (ml b))
     | IWhile (c, b) -> IWhile ((mx ft fv fnm fg fxc fsp c), (ml b))
     | IArrowSet (p, f, e) ->
       IArrowSet ((fnm p), f, (mx ft fv fnm fg fxc fsp e))
     | IWriteF (o, i, f, e) ->
       IWriteF ((fnm o), (mx ft fv fnm fg fxc fsp i), f,
         (mx ft fv fnm fg fxc fsp e))
     | IPtrField (t, q, p, f) -> IPtrField ((ft t), (fnm q), (fnm p), f)
     | IPtrAddrF (t, q, o, i, f) ->
       IPtrAddrF ((ft t), (fnm q), (fnm o), (mx ft fv fnm fg fxc fsp i), f)
     | ILocal (s, x, args) ->
       ILocal (s, (fnm x), (map (ma ft fv fnm fg fxc fsp) args))
     | ICall (site, c, d, args) ->
       ICall (site, (mc fnm fg c), (md ft fnm d),
         (fca (mc fnm fg c) (map (ma ft fv fnm fg fxc fsp) args)))
     | IDivCk (m, x, a, b) ->
       IDivCk (m, (fnm x), (mx ft fv fnm fg fxc fsp a), (fnm b))
     | ILit (x, t) -> ILit ((fnm x), t)
     | IArr (t, x, n0, es) ->
       IArr ((ft t), (fnm x), n0, (map (mx ft fv fnm fg fxc fsp) es))
     | IPtrLoad (t, d, q, src) ->
       IPtrLoad ((ft t), d, (fnm q), (mx ft fv fnm fg fxc fsp src))
     | IReadOr (x, fb) -> IReadOr ((fnm x), (ml fb))
     | IGuard (c, fb) -> IGuard ((mx ft fv fnm fg fxc fsp c), (ml fb))
     | IIsland (k, ds, os) -> IIsland (k, (map fnm ds), (map fnm os))
     | IRec (pfx, rt, vals, rv, dst, b) ->
       IRec (pfx, (ft rt),
         (map (fun v -> (((fnm (fst (fst v))), (ft (snd (fst v)))),
           (mx ft fv fnm fg fxc fsp (snd v)))) vals), (fnm rv), (fnm dst),
         (ml b))
     | IRecur (rt, vals, dst) ->
       IRecur ((ft rt),
         (map (fun v -> (((fnm (fst (fst v))), (ft (snd (fst v)))),
           (mx ft fv fnm fg fxc fsp (snd v)))) vals), (fnm dst))
     | IRet a -> IRet (ma ft fv fnm fg fxc fsp a)
     | IObjCopy (s, a, b) -> IObjCopy (s, (fnm a), (fnm b))
     | IObjSet (s, a, b) -> IObjSet (s, (fnm a), (fnm b))
     | IPool (t, o) -> IPool ((ft t), (fnm o))
     | IPoolMake (t, p, o, es) ->
       IPoolMake ((ft t), (fnm p), (fnm o),
         (map (mx ft fv fnm fg fxc fsp) es))
     | IFree (o, a) -> IFree ((fnm o), (ma ft fv fnm fg fxc fsp a))
     | IRecBuf (o, ks) -> IRecBuf ((fnm o), ks)
     | IRecPush (o, ks, k, es) ->
       IRecPush ((fnm o), ks, k, (map (mx ft fv fnm fg fxc fsp) es))
     | IForEach (site, o, ks, hs, dflt) ->
       IForEach (site, (fnm o), ks, (mh hs),
         (match dflt with
          | Some b -> Some (ml b)
          | None -> None))
     | ITextView (x, c, el0) -> ITextView ((fnm x), (fnm c), el0)
     | IRange (t, cref, x, o, b) ->
       IRange ((ft t), cref, (fnm x), (fnm o), (ml b))
     | IMove (t, d, s) -> IMove ((ft t), (fnm d), (fnm s))
     | IAlias (c, t, x, y) -> IAlias (c, (ft t), (fnm x), (fnm y))
     | ILam (f, dflt, caps, ps, rk, b) ->
       ILam ((fnm f), dflt,
         (map (fun cb0 -> ((mp ft fnm (fst cb0)), (snd cb0))) caps),
         (map (mp ft fnm) ps), (mk ft rk), (ml b))
     | IClos (x, g, args) ->
       IClos ((fnm x), (fg g), (map (mx ft fv fnm fg fxc fsp) args))
     | IFnPtr (c, f, rk, pts, cands, i) ->
       IFnPtr (c, (fnm f), (mk ft rk), (map ft pts), (map fg cands),
         (mfp ft fv fnm fg fxc fsp i))
     | IFnSet (f, i) -> IFnSet ((fnm f), (mfp ft fv fnm fg fxc fsp i))
     | IRecEdit (site, o, ks, hs) -> IRecEdit (site, (fnm o), ks, (mh hs))
     | IRecMark (o, m, ks) -> IRecMark ((fnm o), (fnm m), ks)
     | IRecTrunc (o, m, ks) -> IRecTrunc ((fnm o), (fnm m), ks)
     | IRecClear (o, ks) -> IRecClear ((fnm o), ks)
     | IPoolT (t, o) -> IPoolT ((ft t), (fnm o))
     | IPoolIdx (t, x, o, es) ->
       IPoolIdx ((ft t), (fnm x), (fnm o), (map (mx ft fv fnm fg fxc fsp) es))
     | ISafe (t, x, o, i) ->
       ISafe ((ft t), (fnm x), (fnm o), (mx ft fv fnm fg fxc fsp i))
     | ISafeStore (x, e) -> ISafeStore ((fnm x), (mx ft fv fnm fg fxc fsp e))
     | IPWrite (tr, o, i, e) ->
       IPWrite (tr, (fnm o), (mx ft fv fnm fg fxc fsp i),
         (mx ft fv fnm fg fxc fsp e))
     | ICheck c -> ICheck (mx ft fv fnm fg fxc fsp c)
     | IPtrLocal (t, p, x) -> IPtrLocal ((ft t), (fnm p), (fnm x))
     | IRecReadAt (site, o, ofs, ks, hs, dflt) ->
       IRecReadAt (site, (fnm o), (fnm ofs), ks, (mh hs),
         (match dflt with
          | Some b -> Some (ml b)
          | None -> None))
     | x -> x)

(** val mfn :
    (ety -> ety) -> (string -> sx) -> (string -> string) -> (string ->
    string) -> (int -> string -> sx list -> sx) -> (callee -> arg list -> arg
    list) -> (sx -> sx) -> (item -> item) -> fn -> fn **)

let mfn ft fv fnm fg fxc fca fsp fit h =
  { fn_name = h.fn_name; fn_kind = (mk ft h.fn_kind); fn_params =
    (map (mp ft fnm) h.fn_params); fn_body =
    (map (mi ft fv fnm fg fxc fca fsp fit) h.fn_body); fn_ret =
    (ma ft fv fnm fg fxc fsp h.fn_ret) }

(** val alias_nm : string -> string -> string -> string **)

let alias_nm x y n0 =
  if (=) n0 x
  then y
  else if (||)
            ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
              ((^) x ".") n0)
            ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
              ((^) x "->") n0)
       then (^) y (substring (length0 x) (sub (length0 n0) (length0 x)) n0)
       else n0

(** val ren_item : string -> string -> item -> item **)

let ren_item x y =
  mi (fun t -> t) (fun n0 -> XVar (alias_nm x y n0)) (alias_nm x y) (fun g ->
    g) (fun x0 x1 x2 -> XCall (x0, x1, x2)) (fun _ a -> a) (fun e -> e)
    (fun i -> i)

(** val sx_names : sx -> string list **)

let rec sx_names = function
| XVar x -> x :: []
| XLt (a, b) -> app (sx_names a) (sx_names b)
| XLe (a, b) -> app (sx_names a) (sx_names b)
| XGt (a, b) -> app (sx_names a) (sx_names b)
| XGe (a, b) -> app (sx_names a) (sx_names b)
| XEq (a, b) -> app (sx_names a) (sx_names b)
| XNe (a, b) -> app (sx_names a) (sx_names b)
| XAnd (a, b) -> app (sx_names a) (sx_names b)
| XNot a -> sx_names a
| XLtSize (a, b) -> b :: (sx_names a)
| XDeref x -> x :: []
| XIndex (b, i) -> b :: (sx_names i)
| XArith (_, a, b) -> app (sx_names a) (sx_names b)
| XArrow (x, _) -> x :: []
| XIndexF (b, i, _) -> b :: (sx_names i)
| XNotNull x -> x :: []
| XDiv (_, a, b) -> app (sx_names a) (sx_names b)
| XFits (_, a, b) -> app (sx_names a) (sx_names b)
| XPtrOf x -> x :: []
| XSizeof x -> x :: []
| XLtSizeof (a, b) -> b :: (sx_names a)
| XOr (a, b) -> app (sx_names a) (sx_names b)
| XCall (_, g, args) -> g :: (flat_map sx_names args)
| XGet a -> sx_names a
| XCast (_, a) -> sx_names a
| XSize x -> x :: []
| XBit (_, a, b) -> app (sx_names a) (sx_names b)
| XUn (_, a) -> sx_names a
| XIdxOf (o, p) -> o :: (p :: [])
| XSDeref x -> x :: []
| XAlive x -> x :: []
| XPAt (_, o, i) -> o :: (sx_names i)
| XEmpty x -> x :: []
| XCond (_, c, a, b) -> app (sx_names c) (app (sx_names a) (sx_names b))
| _ -> []

(** val arg_names : arg -> string list **)

let arg_names = function
| AExp e -> sx_names e
| AName x -> x :: []
| ANull -> []

(** val dst_names : cdst -> string list **)

let dst_names = function
| DVar (_, x) -> x :: []
| DAuto x -> x :: []
| DSet x -> x :: []
| DPtr (_, x) -> x :: []
| DPtrSet (_, x) -> x :: []
| DObj (_, x) -> x :: []
| DObjSet (_, x) -> x :: []
| _ -> []

(** val fp_names : fpinit -> string list **)

let fp_names = function
| FPName g -> g :: []
| FPCond (c, g1, g2) -> g1 :: (g2 :: (sx_names c))

(** val item_names : item -> string list **)

let rec item_names it =
  let nl0 =
    let rec nl0 = function
    | [] -> []
    | x :: r -> app (item_names x) (nl0 r)
    in nl0
  in
  let nh =
    let rec nh = function
    | [] -> []
    | p :: r ->
      let (p0, b) = p in let (_, rb) = p0 in rb :: (app (nl0 b) (nh r))
    in nh
  in
  (match it with
   | IScope o -> o :: []
   | IScratch o -> o :: []
   | IBuf (_, o) -> o :: []
   | IVar (_, x, e) -> x :: (sx_names e)
   | ISet (x, e) -> x :: (sx_names e)
   | IRead o -> o :: []
   | IArith (_, x, a, b) -> x :: (app (sx_names a) (sx_names b))
   | IPtrNull (_, p) -> p :: []
   | IPtrMake (_, p, o, es) -> p :: (o :: (flat_map sx_names es))
   | IPush (o, es) -> o :: (flat_map sx_names es)
   | IPtrAddr (_, p, o, i) -> p :: (o :: (sx_names i))
   | IPtrCopy (_, p, q) -> p :: (q :: [])
   | IPtrSet (_, p, q) -> p :: (q :: [])
   | IPtrSetNull (_, p) -> p :: []
   | IStore (x, e) -> x :: (sx_names e)
   | IWrite (o, i, e) -> o :: (app (sx_names i) (sx_names e))
   | ITrunc (x, e) -> x :: (sx_names e)
   | IClear o -> o :: []
   | IIf (c, t, f) -> app (sx_names c) (app (nl0 t) (nl0 f))
   | IFor (k, n0, _, b) -> k :: (app (sx_names n0) (nl0 b))
   | IWhile (c, b) -> app (sx_names c) (nl0 b)
   | IArrowSet (p, _, e) -> p :: (sx_names e)
   | IWriteF (o, i, _, e) -> o :: (app (sx_names i) (sx_names e))
   | IPtrField (_, q, p, _) -> q :: (p :: [])
   | IPtrAddrF (_, q, o, i, _) -> q :: (o :: (sx_names i))
   | ILocal (_, x, args) -> x :: (flat_map arg_names args)
   | ICall (_, c, d, args) ->
     app (match c with
          | CFree g -> g :: []
          | CMeth (_, r, _) -> r :: [])
       (app (dst_names d) (flat_map arg_names args))
   | IDivCk (_, x, a, b) -> x :: (b :: (sx_names a))
   | ILit (x, _) -> x :: []
   | IArr (_, x, _, es) -> x :: (flat_map sx_names es)
   | IPtrLoad (_, _, q, src) -> q :: (sx_names src)
   | IReadOr (x, fb) -> x :: (nl0 fb)
   | IGuard (c, b) -> app (sx_names c) (nl0 b)
   | IIsland (_, ds, os) -> app ds os
   | IRec (_, _, vals, rv, dst, b) ->
     rv :: (dst :: (app
                     (flat_map (fun v -> (fst (fst v)) :: (sx_names (snd v)))
                       vals) (nl0 b)))
   | IRecur (_, vals, dst) ->
     dst :: (flat_map (fun v -> (fst (fst v)) :: (sx_names (snd v))) vals)
   | IRet a -> arg_names a
   | IObjCopy (_, p, q) -> p :: (q :: [])
   | IObjSet (_, p, q) -> p :: (q :: [])
   | IPool (_, o) -> o :: []
   | IPoolMake (_, p, o, es) -> p :: (o :: (flat_map sx_names es))
   | IFree (o, a) -> o :: (arg_names a)
   | IRecBuf (o, _) -> o :: []
   | IRecPush (o, _, _, es) -> o :: (flat_map sx_names es)
   | IForEach (_, o, _, hs, dflt) ->
     o :: (app (nh hs) (match dflt with
                        | Some b -> nl0 b
                        | None -> []))
   | ITextView (x, c, _) -> x :: (c :: [])
   | IRange (_, _, x, o, b) -> x :: (o :: (nl0 b))
   | IMove (_, d, s) -> d :: (s :: [])
   | IAlias (_, _, x, y) -> x :: (y :: [])
   | ILam (f, _, caps, _, _, b) ->
     f :: (app
            (map (fun cb0 ->
              match fst cb0 with
              | PVal (_, y) -> y
              | PRef (_, y) -> y
              | PPtr (_, y) -> y
              | PBuf (_, y) -> y
              | PStruct (_, y) -> y
              | PObjV (_, y) -> y
              | PFn (_, _, y) -> y
              | PPool (_, y) -> y) caps) (nl0 b))
   | IClos (x, g, args) -> x :: (g :: (flat_map sx_names args))
   | IFnPtr (_, f, _, _, cands, i) -> f :: (app cands (fp_names i))
   | IFnSet (f, i) -> f :: (fp_names i)
   | IRecEdit (_, o, _, hs) -> o :: (nh hs)
   | IRecMark (o, m, _) -> o :: (m :: [])
   | IRecTrunc (o, m, _) -> o :: (m :: [])
   | IRecClear (o, _) -> o :: []
   | IPoolT (_, o) -> o :: []
   | IPoolIdx (_, x, o, es) -> x :: (o :: (flat_map sx_names es))
   | ISafe (_, x, o, i) -> x :: (o :: (sx_names i))
   | ISafeStore (x, e) -> x :: (sx_names e)
   | IPWrite (_, o, i, e) -> o :: (app (sx_names i) (sx_names e))
   | ICheck c -> sx_names c
   | IPtrLocal (_, p, x) -> p :: (x :: [])
   | IRecReadAt (_, o, _, _, hs, dflt) ->
     o :: (app (nh hs) (match dflt with
                        | Some b -> nl0 b
                        | None -> []))
   | _ -> [])

(** val hits : string -> string list -> bool **)

let hits x l =
  existsb (fun n0 ->
    (||)
      ((||) ((=) n0 x)
        ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
          ((^) x ".") n0))
      ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
        ((^) x "->") n0)) l

(** val mentions : string -> item list -> bool **)

let mentions x b =
  hits x (flat_map item_names b)

(** val isize : item -> int **)

let rec isize it =
  let sl = let rec sl = function
           | [] -> 0
           | x :: r -> add (isize x) (sl r)
           in sl
  in
  let sh =
    let rec sh = function
    | [] -> 0
    | p :: r -> let (_, b) = p in add (sl b) (sh r)
    in sh
  in
  Stdlib.Int.succ
  (match it with
   | IIf (_, t, f) -> add (sl t) (sl f)
   | IFor (_, _, _, b) -> sl b
   | IWhile (_, b) -> sl b
   | IReadOr (_, b) -> sl b
   | IGuard (_, b) -> sl b
   | IRec (_, _, _, _, _, b) -> sl b
   | IForEach (_, _, _, hs, dflt) ->
     add (sh hs) (match dflt with
                  | Some b -> sl b
                  | None -> 0)
   | IRange (_, _, _, _, b) -> sl b
   | ILam (_, _, _, _, _, b) -> sl b
   | IRecEdit (_, _, _, hs) -> sh hs
   | _ -> 0)

(** val bsize : item list -> int **)

let bsize b =
  fold_right (fun x n0 -> add (isize x) n0) 0 b

(** val sx_sites : sx -> int list **)

let rec sx_sites = function
| XLt (a, b) -> app (sx_sites a) (sx_sites b)
| XLe (a, b) -> app (sx_sites a) (sx_sites b)
| XGt (a, b) -> app (sx_sites a) (sx_sites b)
| XGe (a, b) -> app (sx_sites a) (sx_sites b)
| XEq (a, b) -> app (sx_sites a) (sx_sites b)
| XNe (a, b) -> app (sx_sites a) (sx_sites b)
| XAnd (a, b) -> app (sx_sites a) (sx_sites b)
| XNot a -> sx_sites a
| XLtSize (a, _) -> sx_sites a
| XIndex (_, a) -> sx_sites a
| XArith (_, a, b) -> app (sx_sites a) (sx_sites b)
| XIndexF (_, a, _) -> sx_sites a
| XDiv (_, a, b) -> app (sx_sites a) (sx_sites b)
| XFits (_, a, b) -> app (sx_sites a) (sx_sites b)
| XLtSizeof (a, _) -> sx_sites a
| XOr (a, b) -> app (sx_sites a) (sx_sites b)
| XCall (site, _, args) -> site :: (flat_map sx_sites args)
| XGet a -> sx_sites a
| XCast (_, a) -> sx_sites a
| XBit (_, a, b) -> app (sx_sites a) (sx_sites b)
| XUn (_, a) -> sx_sites a
| XCond (_, c, a, b) -> app (sx_sites c) (app (sx_sites a) (sx_sites b))
| _ -> []

(** val item_sites : item -> int list **)

let rec item_sites it =
  let nl0 =
    let rec nl0 = function
    | [] -> []
    | x :: r -> app (item_sites x) (nl0 r)
    in nl0
  in
  let nh =
    let rec nh = function
    | [] -> []
    | p :: r -> let (_, b) = p in app (nl0 b) (nh r)
    in nh
  in
  let ss = fun es -> flat_map sx_sites es in
  let sa = fun args ->
    flat_map (fun a -> match a with
                       | AExp e -> sx_sites e
                       | _ -> []) args
  in
  (match it with
   | IVar (_, _, e) -> sx_sites e
   | ISet (_, e) -> sx_sites e
   | IArith (_, _, a, b) -> app (sx_sites a) (sx_sites b)
   | IPtrMake (_, _, _, es) -> ss es
   | IPush (_, es) -> ss es
   | IPtrAddr (_, _, _, a) -> sx_sites a
   | IStore (_, e) -> sx_sites e
   | IWrite (_, a, b) -> app (sx_sites a) (sx_sites b)
   | ITrunc (_, e) -> sx_sites e
   | IIf (c, t, f) -> app (sx_sites c) (app (nl0 t) (nl0 f))
   | IFor (_, n0, _, b) -> app (sx_sites n0) (nl0 b)
   | IWhile (c, b) -> app (sx_sites c) (nl0 b)
   | IArrowSet (_, _, e) -> sx_sites e
   | IWriteF (_, a, _, b) -> app (sx_sites a) (sx_sites b)
   | IPtrAddrF (_, _, _, a, _) -> sx_sites a
   | ILocal (_, _, args) -> sa args
   | ICall (site, _, _, args) -> site :: (sa args)
   | IDivCk (_, _, a, _) -> sx_sites a
   | IPtrLoad (_, _, _, e) -> sx_sites e
   | IReadOr (_, b) -> nl0 b
   | IGuard (c, b) -> app (sx_sites c) (nl0 b)
   | IRet a -> sa (a :: [])
   | IPoolMake (_, _, _, es) -> ss es
   | IFree (_, a) -> sa (a :: [])
   | IRecPush (_, _, _, es) -> ss es
   | IForEach (site, _, _, hs, dflt) ->
     site :: (app (nh hs) (match dflt with
                           | Some b -> nl0 b
                           | None -> []))
   | IRange (_, _, _, _, b) -> nl0 b
   | ILam (_, _, _, _, _, b) -> nl0 b
   | IClos (_, _, es) -> ss es
   | IFnPtr (_, _, _, _, _, init) ->
     (match init with
      | FPName _ -> []
      | FPCond (c, _, _) -> sx_sites c)
   | IFnSet (_, init) ->
     (match init with
      | FPName _ -> []
      | FPCond (c, _, _) -> sx_sites c)
   | IRecEdit (site, _, _, hs) -> site :: (nh hs)
   | _ -> [])

(** val max_site : item list -> int **)

let max_site b =
  fold_right Nat.max 0 (flat_map item_sites b)

(** val resizes : string -> item -> bool **)

let rec resizes o it =
  let rl =
    let rec rl = function
    | [] -> false
    | x :: r -> (||) (resizes o x) (rl r)
    in rl
  in
  let named = fun args ->
    existsb (fun a -> match a with
                      | AName y -> hits o (y :: [])
                      | _ -> false) args
  in
  (match it with
   | IPtrMake (_, _, o', _) -> (=) o o'
   | IPush (o', _) -> (=) o o'
   | ITrunc (o', _) -> (=) o o'
   | IClear o' -> (=) o o'
   | IIf (_, t, f) -> (||) (rl t) (rl f)
   | IFor (_, _, _, b) -> rl b
   | IWhile (_, b) -> rl b
   | ILocal (_, _, args) -> named args
   | ICall (_, _, _, args) -> named args
   | IReadOr (_, b) -> rl b
   | IGuard (_, b) -> rl b
   | IForEach (_, _, _, hs, dflt) ->
     (||)
       (let rec hb = function
        | [] -> false
        | p :: r -> let (_, b) = p in (||) (rl b) (hb r)
        in hb hs) (match dflt with
                   | Some b -> rl b
                   | None -> false)
   | IRange (_, _, _, _, b) -> rl b
   | IMove (_, _, o') -> (=) o o'
   | IAlias (_, _, _, o') -> (=) o o'
   | ILam (_, _, caps, _, _, b) ->
     (||)
       (existsb (fun cb0 ->
         match fst cb0 with
         | PRef (_, y) -> hits o (y :: [])
         | PBuf (_, y) -> hits o (y :: [])
         | PStruct (_, y) -> hits o (y :: [])
         | _ -> false) caps) (rl b)
   | IRecEdit (_, _, _, hs) ->
     let rec hb = function
     | [] -> false
     | p :: r -> let (_, b) = p in (||) (rl b) (hb r)
     in hb hs
   | _ -> false)

(** val mark_ok : string -> string -> item -> bool **)

let rec mark_ok o m it =
  let ml =
    let rec ml = function
    | [] -> true
    | x :: r -> (&&) (mark_ok o m x) (ml r)
    in ml
  in
  let mh =
    let rec mh = function
    | [] -> true
    | p :: r -> let (_, b) = p in (&&) (ml b) (mh r)
    in mh
  in
  (match it with
   | IIf (_, t, f) -> (&&) (ml t) (ml f)
   | IFor (_, _, _, b) -> ml b
   | IWhile (_, b) -> ml b
   | IReadOr (_, b) -> ml b
   | IGuard (_, b) -> ml b
   | IForEach (_, _, _, hs, dflt) ->
     (&&) (mh hs) (match dflt with
                   | Some b -> ml b
                   | None -> true)
   | IRange (_, _, _, _, b) -> ml b
   | ILam (_, _, _, _, _, b) -> ml b
   | IRecEdit (_, _, _, hs) -> mh hs
   | IRecMark (o', _, _) -> negb ((=) o o')
   | IRecTrunc (o', m', _) -> (||) (negb ((=) o o')) ((=) m m')
   | IRecClear (o', _) -> negb ((=) o o')
   | _ -> true)

(** val str_index : string -> string list -> int option **)

let rec str_index x = function
| [] -> None
| y :: r ->
  if (=) x y
  then Some 0
  else option_map (fun x0 -> Stdlib.Int.succ x0) (str_index x r)

(** val fn_refs : fn list -> fn -> string list **)

let fn_refs fs h =
  filter (fun n0 -> match find_fn fs n0 with
                    | Some _ -> true
                    | None -> false)
    (app (flat_map item_names h.fn_body) (arg_names h.fn_ret))

(** val reach_set : fn list -> int -> string list -> string list **)

let rec reach_set fs fuel acc =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> acc)
    (fun fu ->
    let nw =
      filter (fun g -> negb (existsb ((=) g) acc))
        (flat_map (fun g ->
          match find_fn fs g with
          | Some h -> fn_refs fs h
          | None -> []) acc)
    in
    (match nw with
     | [] -> acc
     | _ :: _ -> reach_set fs fu (app acc (dedup nw))))
    fuel

(** val reach2 : fn list -> string -> string -> bool **)

let reach2 fs f g =
  existsb ((=) g)
    (reach_set fs (Stdlib.Int.succ (length fs))
      (match find_fn fs f with
       | Some h -> dedup (fn_refs fs h)
       | None -> []))

(** val in_group2 : fn list -> string -> string -> bool **)

let in_group2 fs f g =
  (&&) (reach2 fs f g) (reach2 fs g f)

(** val ploc_x : string -> string -> sx -> sx **)

let ploc_x p x e = match e with
| XDeref q -> if (=) q p then XVar x else e
| XArrow (q, f) -> if (=) q p then XVar ((^) x ((^) "." f)) else e
| XNotNull q -> if (=) q p then XBool true else e
| _ -> e

(** val ploc_i : string -> string -> item -> item **)

let ploc_i p x it = match it with
| IStore (q, e) -> if (=) q p then ISet (x, e) else it
| IArrowSet (q, f, e) -> if (=) q p then ISet (((^) x ((^) "." f)), e) else it
| _ -> it

(** val ploc : string -> string -> item -> item **)

let ploc p x =
  mi (fun t -> t) (fun x0 -> XVar x0) (fun n0 -> n0) (fun g -> g)
    (fun x0 x1 x2 -> XCall (x0, x1, x2)) (fun _ a -> a) (ploc_x p x)
    (ploc_i p x)

(** val writes_item : string -> item -> bool **)

let rec writes_item x it =
  let wl =
    let rec wl = function
    | [] -> false
    | y :: r -> (||) (writes_item x y) (wl r)
    in wl
  in
  let wh =
    let rec wh = function
    | [] -> false
    | p :: r -> let (_, b) = p in (||) (wl b) (wh r)
    in wh
  in
  (match it with
   | ISet (y, _) -> (=) x y
   | IRead y -> (=) x y
   | IArith (_, y, _, _) -> (=) x y
   | IIf (_, t, f) -> (||) (wl t) (wl f)
   | IFor (k, _, _, b) -> (||) ((=) x k) (wl b)
   | IWhile (_, b) -> wl b
   | ICall (_, _, d, args) ->
     (||)
       (match d with
        | DVar (_, y) -> (=) x y
        | DAuto y -> (=) x y
        | DSet y -> (=) x y
        | _ -> false)
       (existsb (fun a -> match a with
                          | AName y -> (=) x y
                          | _ -> false) args)
   | IDivCk (_, y, _, _) -> (=) x y
   | IReadOr (_, b) -> wl b
   | IGuard (_, b) -> wl b
   | IIsland (_, _, _) -> true
   | IForEach (_, _, _, hs, dflt) ->
     (||) (wh hs) (match dflt with
                   | Some b -> wl b
                   | None -> false)
   | IRange (_, _, _, _, b) -> wl b
   | IAlias (_, _, _, y) -> (=) x y
   | ILam (_, _, _, _, _, b) -> hits x (flat_map item_names b)
   | IClos (_, _, _) -> true
   | IRecEdit (_, _, _, hs) -> wh hs
   | _ -> false)

(** val ty_code : ety -> string **)

let ty_code = function
| TyInt -> "i"
| TyChar -> "c"
| TyStruct s -> (^) "s" s
| TyU32 -> "u"
| TyI64 -> "l"
| TyU64 -> "w"
| TyBool -> "b"
| TyF32 -> "f"
| TyF64 -> "d"
| TyI8 -> "i8"
| TyU8 -> "u8"
| TyI16 -> "i16"
| TyU16 -> "u16"

(** val lam_mut : int -> bool **)

let lam_mut dflt =
  Nat.odd
    (Nat.div dflt (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))))

(** val lam_deduced : int -> bool **)

let lam_deduced dflt =
  (<=) (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    (Stdlib.Int.succ (Stdlib.Int.succ 0)))))) dflt

(** val lam_caps : (param * bool) list -> item list -> (param * bool) list **)

let lam_caps caps0 body =
  map (fun cb0 ->
    match fst cb0 with
    | PRef (t, v) ->
      if (&&) (is_scalar t) (negb (existsb (writes_item v) body))
      then ((PVal (t, v)), true)
      else cb0
    | _ -> cb0) caps0

(** val lam_byref : (param * bool) list -> string -> bool **)

let lam_byref caps0 v =
  existsb (fun cb0 ->
    match fst cb0 with
    | PRef (_, v') -> (=) v v'
    | _ -> false) caps0

(** val lam_lcaps :
    int -> (param * bool) list -> item list -> (param * bool) list **)

let lam_lcaps dflt caps0 body =
  map (fun cb0 ->
    match fst cb0 with
    | PVal (t, v) ->
      if (&&) (lam_mut dflt) (negb (lam_byref caps0 v))
      then ((PRef (t, v)), (snd cb0))
      else cb0
    | _ -> cb0) (lam_caps caps0 body)

(** val str_has : string -> string -> bool **)

let str_has s p =
  match index 0 p s with
  | Some _ -> true
  | None -> false

(** val targ_has : string -> string -> bool **)

let targ_has g h =
  (||)
    ((||)
      ((||) (str_has g ((^) "<" ((^) h ">")))
        (str_has g ((^) "<" ((^) h ", "))))
      (str_has g ((^) ", " ((^) h ">")))) (str_has g ((^) ", " ((^) h ", ")))

(** val lam_argl :
    (string * (string * arg list)) list -> string -> arg list -> arg list **)

let lam_argl dl g args =
  let lam_of = fun a ->
    match a with
    | AExp e ->
      (match e with
       | XNum _ -> None
       | XChr _ -> None
       | XVar l ->
         (match assoc dl l with
          | Some p ->
            let (h, ex0) = p in if targ_has g h then Some ex0 else None
          | None -> None)
       | _ -> None)
    | AName l ->
      (match assoc dl l with
       | Some p -> let (h, ex0) = p in if targ_has g h then Some ex0 else None
       | None -> None)
    | ANull -> None
  in
  let plain0 = fun a -> match lam_of a with
                        | Some _ -> false
                        | None -> true in
  if forallb plain0 args
  then args
  else let rest = filter plain0 args in
       let exs =
         flat_map (fun a -> match lam_of a with
                            | Some ex0 -> ex0
                            | None -> []) args
       in
       let live =
         flat_map (fun a ->
           match a with
           | AExp e ->
             (match e with
              | XNum _ -> []
              | XChr _ -> []
              | XVar v -> if has_dollar v then [] else v :: []
              | _ -> [])
           | _ -> []) exs
       in
       let refs =
         flat_map (fun a ->
           match a with
           | AExp _ -> []
           | AName v -> v :: []
           | ANull -> []) (app rest exs)
       in
       if existsb (fun v -> existsb ((=) v) refs) live
       then app rest ((AExp (XVar "$alias")) :: exs)
       else app rest exs

(** val lam_sxl :
    (string * (string * arg list)) list -> string -> sx list -> sx list **)

let lam_sxl dl g args =
  map (fun a -> match a with
                | AExp e -> e
                | _ -> XVar "$alias")
    (lam_argl dl g (map (fun x -> AExp x) args))

(** val sig_name : fkind -> ety list -> string **)

let sig_name rk pts =
  (^) "$fd"
    ((^) (match rk with
          | FVal t -> ty_code t
          | _ -> "v")
      ((^) "$"
        (fold_right (fun t acc -> (^) (ty_code t) ((^) "_" acc)) "" pts)))

(** val last_seg_acc : string -> string -> string **)

let rec last_seg_acc x acc =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> acc)
    (fun c r ->
    if (=) c '.'
    then last_seg_acc r ""
    else last_seg_acc r
           ((^) acc
             ((* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

             (c, ""))))
    x

(** val last_seg : string -> string **)

let last_seg x =
  last_seg_acc x ""

(** val assigns_first : string -> int -> item list -> bool **)

let rec assigns_first x fuel b =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> false)
    (fun fu ->
    match b with
    | [] -> false
    | it :: r ->
      if negb (existsb ((=) x) (item_names it))
      then assigns_first x fu r
      else (match it with
            | ISet (y, e) ->
              (&&) ((=) x y) (negb (existsb ((=) x) (sx_names e)))
            | IRead y -> (=) x y
            | IIf (c, t, f) ->
              (&&)
                ((&&) (negb (existsb ((=) x) (sx_names c)))
                  (assigns_first x fu t)) (assigns_first x fu f)
            | ICall (_, _, d, args) ->
              (match d with
               | DSet y ->
                 (&&) ((=) x y)
                   (negb (existsb ((=) x) (flat_map arg_names args)))
               | _ -> false)
            | _ -> false))
    fuel

(** val uninit_ok : string -> item list -> bool **)

let uninit_ok x rest =
  (||) (negb (existsb ((=) x) (flat_map item_names rest)))
    (assigns_first x (Stdlib.Int.succ (bsize rest)) rest)

(** val zn : string -> int -> string **)

let zn tag0 n0 =
  (^) "$z" ((^) tag0 (string_of_nat n0))

(** val fresh_site : int -> int -> int **)

let fresh_site =
  add

(** val fp_set : string -> string list -> fpinit -> item list option **)

let fp_set f cands = function
| FPName g ->
  (match str_index g cands with
   | Some k -> Some ((ISet (f, (XNum (Z.of_nat k)))) :: [])
   | None -> None)
| FPCond (c, g1, g2) ->
  (match str_index g1 cands with
   | Some k1 ->
     (match str_index g2 cands with
      | Some k2 ->
        Some ((IIf (c, ((ISet (f, (XNum (Z.of_nat k1)))) :: []), ((ISet (f,
          (XNum (Z.of_nat k2)))) :: []))) :: [])
      | None -> None)
   | None -> None)

(** val fp_target_ok : fn list -> fkind -> ety list -> string -> bool **)

let fp_target_ok fs rk pts g =
  match find_fn fs g with
  | Some h ->
    (&&)
      ((&&)
        ((&&)
          (match h.fn_kind with
           | FVoid -> true
           | FVal _ -> true
           | _ -> false) (fkind_eqb h.fn_kind rk))
        ((=) (length h.fn_params) (length pts)))
      (forallb (fun pt0 ->
        match fst pt0 with
        | PVal (t, _) -> ety_eqb t (snd pt0)
        | _ -> false) (combine h.fn_params pts))
  | None -> false

(** val csig : fn list -> string list -> fkind -> ety list -> string list **)

let csig fs addr rk pts =
  filter (fp_target_ok fs rk pts) addr

(** val fsig_of :
    (string * (fkind * ety list)) list -> string -> (fkind * ety list) option **)

let fsig_of fsigs g =
  if has_dot g then assoc fsigs (last_seg g) else None

(** val dlf :
    (string * (fkind * ety list)) list -> (string * (string * arg list)) list
    -> string -> (string * arg list) option **)

let dlf fsigs dl g =
  match assoc dl g with
  | Some r -> Some r
  | None ->
    (match fsig_of fsigs g with
     | Some p ->
       let (rk, pts) = p in Some ((sig_name rk pts), ((AExp (XVar g)) :: []))
     | None -> None)

(** val dpf :
    fn list -> string list -> (string * (fkind * ety list)) list ->
    (string * (fkind * string list)) list -> string -> (fkind * string list)
    option **)

let dpf fs addr fsigs dp g =
  match assoc dp g with
  | Some r -> Some r
  | None ->
    (match fsig_of fsigs g with
     | Some p -> let (rk, pts) = p in Some (rk, (csig fs addr rk pts))
     | None -> None)

(** val grp_member : fn list -> string -> string -> bool **)

let grp_member fs owner g =
  match find_fn fs g with
  | Some _ -> in_group2 fs owner g
  | None -> false

(** val grp_calls : fn list -> string -> sx -> int **)

let rec grp_calls fs owner = function
| XLt (a, b) -> add (grp_calls fs owner a) (grp_calls fs owner b)
| XLe (a, b) -> add (grp_calls fs owner a) (grp_calls fs owner b)
| XGt (a, b) -> add (grp_calls fs owner a) (grp_calls fs owner b)
| XGe (a, b) -> add (grp_calls fs owner a) (grp_calls fs owner b)
| XEq (a, b) -> add (grp_calls fs owner a) (grp_calls fs owner b)
| XNe (a, b) -> add (grp_calls fs owner a) (grp_calls fs owner b)
| XAnd (a, _) -> grp_calls fs owner a
| XNot a -> grp_calls fs owner a
| XLtSize (a, _) -> grp_calls fs owner a
| XIndex (_, a) -> grp_calls fs owner a
| XArith (_, a, b) -> add (grp_calls fs owner a) (grp_calls fs owner b)
| XIndexF (_, a, _) -> grp_calls fs owner a
| XDiv (_, a, b) -> add (grp_calls fs owner a) (grp_calls fs owner b)
| XFits (_, a, b) -> add (grp_calls fs owner a) (grp_calls fs owner b)
| XLtSizeof (a, _) -> grp_calls fs owner a
| XOr (a, _) -> grp_calls fs owner a
| XCall (_, g, args) ->
  add (if grp_member fs owner g then Stdlib.Int.succ 0 else 0)
    (fold_right (fun a n0 -> add (grp_calls fs owner a) n0) 0 args)
| XGet a -> grp_calls fs owner a
| XCast (_, a) -> grp_calls fs owner a
| XBit (_, a, b) -> add (grp_calls fs owner a) (grp_calls fs owner b)
| XUn (_, a) -> grp_calls fs owner a
| _ -> 0

(** val refs_of_owner : param list -> string list **)

let refs_of_owner =
  ref_params

(** val quiet :
    fn list -> string -> param list -> string list -> sx -> bool **)

let rec quiet fs owner oparams gmut = function
| XNum _ -> true
| XChr _ -> true
| XVar x ->
  (&&)
    ((&&) (negb (has_dot x)) (negb (existsb ((=) x) (refs_of_owner oparams))))
    (negb (existsb ((=) x) gmut))
| XLt (a, b) ->
  (&&) (quiet fs owner oparams gmut a) (quiet fs owner oparams gmut b)
| XLe (a, b) ->
  (&&) (quiet fs owner oparams gmut a) (quiet fs owner oparams gmut b)
| XGt (a, b) ->
  (&&) (quiet fs owner oparams gmut a) (quiet fs owner oparams gmut b)
| XGe (a, b) ->
  (&&) (quiet fs owner oparams gmut a) (quiet fs owner oparams gmut b)
| XEq (a, b) ->
  (&&) (quiet fs owner oparams gmut a) (quiet fs owner oparams gmut b)
| XNe (a, b) ->
  (&&) (quiet fs owner oparams gmut a) (quiet fs owner oparams gmut b)
| XNot a -> quiet fs owner oparams gmut a
| XArith (_, a, b) ->
  (&&) (quiet fs owner oparams gmut a) (quiet fs owner oparams gmut b)
| XDiv (_, a, b) ->
  (&&) (quiet fs owner oparams gmut a) (quiet fs owner oparams gmut b)
| XCall (_, g, args) ->
  (||) (grp_member fs owner g) (forallb (quiet fs owner oparams gmut) args)
| XNumT (_, _) -> true
| XBool _ -> true
| XCast (_, a) -> quiet fs owner oparams gmut a
| XFlt (_, _) -> true
| XBit (_, a, b) ->
  (&&) (quiet fs owner oparams gmut a) (quiet fs owner oparams gmut b)
| XUn (_, a) -> quiet fs owner oparams gmut a
| _ -> false

(** val owner_pure : param list -> bool -> bool **)

let owner_pure oparams ogl =
  (&&) (is_nil (refs_of_owner oparams)) (negb ogl)

(** val hoist_grp :
    fn list -> string -> int -> int -> sx -> (item list * sx) * int **)

let rec hoist_grp fs owner site0 n0 e =
  let bin = fun k a b ->
    let (p, n1) = hoist_grp fs owner site0 n0 a in
    let (p1, a') = p in
    let (p0, n2) = hoist_grp fs owner site0 n1 b in
    let (p2, b') = p0 in (((app p1 p2), (k a' b')), n2)
  in
  let un = fun k a ->
    let (p0, n1) = hoist_grp fs owner site0 n0 a in
    let (p, a') = p0 in ((p, (k a')), n1)
  in
  (match e with
   | XLt (a, b) -> bin (fun x x0 -> XLt (x, x0)) a b
   | XLe (a, b) -> bin (fun x x0 -> XLe (x, x0)) a b
   | XGt (a, b) -> bin (fun x x0 -> XGt (x, x0)) a b
   | XGe (a, b) -> bin (fun x x0 -> XGe (x, x0)) a b
   | XEq (a, b) -> bin (fun x x0 -> XEq (x, x0)) a b
   | XNe (a, b) -> bin (fun x x0 -> XNe (x, x0)) a b
   | XAnd (a, b) -> un (fun a' -> XAnd (a', b)) a
   | XNot a -> un (fun x -> XNot x) a
   | XLtSize (a, b) -> un (fun a' -> XLtSize (a', b)) a
   | XIndex (b, i) -> un (fun x -> XIndex (b, x)) i
   | XArith (o, a, b) -> bin (fun x x0 -> XArith (o, x, x0)) a b
   | XDiv (m, a, b) -> bin (fun x x0 -> XDiv (m, x, x0)) a b
   | XOr (a, b) -> un (fun a' -> XOr (a', b)) a
   | XCall (site, g, args) ->
     let hl =
       let rec hl n1 = function
       | [] -> (([], []), n1)
       | x :: r ->
         let (p, n2) = hoist_grp fs owner site0 n1 x in
         let (p1, x') = p in
         let (p0, n3) = hl n2 r in
         let (p2, r') = p0 in (((app p1 p2), (x' :: r')), n3)
       in hl
     in
     let (p0, n1) = hl n0 args in
     let (p, args') = p0 in
     if grp_member fs owner g
     then (match find_fn fs g with
           | Some h ->
             let tmp = zn "q" n1 in
             let cargs =
               map (fun pa ->
                 match fst pa with
                 | PRef (_, _) ->
                   (match snd pa with
                    | XVar y -> AName y
                    | x -> AExp x)
                 | PBuf (_, _) ->
                   (match snd pa with
                    | XVar y -> AName y
                    | x -> AExp x)
                 | _ -> AExp (snd pa)) (combine h.fn_params args')
             in
             (((app p ((ICall ((fresh_site site0 n1), (CFree g), (DVar
                 ((fret_ty h), tmp)), cargs)) :: [])), (XVar tmp)),
             (Stdlib.Int.succ n1))
           | None -> ((p, (XCall (site, g, args'))), n1))
     else ((p, (XCall (site, g, args'))), n1)
   | XCast (t, a) -> un (fun x -> XCast (t, x)) a
   | XBit (o, a, b) -> bin (fun x x0 -> XBit (o, x, x0)) a b
   | XUn (m, a) -> un (fun x -> XUn (m, x)) a
   | _ -> (([], e), n0))

(** val hoist_ok :
    fn list -> string -> param list -> string list -> bool -> sx -> bool **)

let hoist_ok fs owner oparams gmut ogl e =
  let k = grp_calls fs owner e in
  (||)
    ((||) ((=) k 0)
      ((&&) (owner_pure oparams ogl) (quiet fs owner oparams gmut e)))
    ((&&) ((=) k (Stdlib.Int.succ 0)) (quiet fs owner oparams gmut e))

(** val lam_call :
    (string * (fkind * ety list)) list -> (string * (string * arg list)) list
    -> int -> string -> sx list -> sx **)

let lam_call fsigs dl site g args =
  match dlf fsigs dl g with
  | Some p ->
    let (h, extra) = p in
    if forallb (fun a -> match a with
                         | AExp _ -> true
                         | _ -> false) extra
    then XCall (site, h,
           (app args
             (map (fun a -> match a with
                            | AExp e -> e
                            | _ -> XNull) extra)))
    else XCall (site, g, args)
  | None -> XCall (site, g, (lam_sxl dl g args))

(** val lam_args :
    (string * (string * arg list)) list -> callee -> arg list -> arg list **)

let lam_args dl c args =
  match c with
  | CFree g -> lam_argl dl g args
  | CMeth (_, _, _) -> args

(** val rw_item :
    (string * (fkind * ety list)) list -> (string * (string * arg list)) list
    -> item -> item **)

let rw_item fsigs dl =
  mi (fun t -> t) (fun x -> XVar x) (fun n0 -> n0) (fun g -> g)
    (lam_call fsigs dl) (lam_args dl) (fun e -> e) (fun i -> i)

(** val has_cond : sx -> bool **)

let rec has_cond = function
| XLt (a, b) -> (||) (has_cond a) (has_cond b)
| XLe (a, b) -> (||) (has_cond a) (has_cond b)
| XGt (a, b) -> (||) (has_cond a) (has_cond b)
| XGe (a, b) -> (||) (has_cond a) (has_cond b)
| XEq (a, b) -> (||) (has_cond a) (has_cond b)
| XNe (a, b) -> (||) (has_cond a) (has_cond b)
| XAnd (a, b) -> (||) (has_cond a) (has_cond b)
| XNot a -> has_cond a
| XLtSize (a, _) -> has_cond a
| XIndex (_, a) -> has_cond a
| XArith (_, a, b) -> (||) (has_cond a) (has_cond b)
| XIndexF (_, a, _) -> has_cond a
| XDiv (_, a, b) -> (||) (has_cond a) (has_cond b)
| XFits (_, a, b) -> (||) (has_cond a) (has_cond b)
| XLtSizeof (a, _) -> has_cond a
| XOr (a, b) -> (||) (has_cond a) (has_cond b)
| XCall (_, _, args) -> existsb has_cond args
| XGet a -> has_cond a
| XCast (_, a) -> has_cond a
| XBit (_, a, b) -> (||) (has_cond a) (has_cond b)
| XUn (_, a) -> has_cond a
| XPAt (_, _, a) -> has_cond a
| XCond (_, _, _, _) -> true
| _ -> false

(** val cond_sx : int -> sx -> ((item list * sx) * int) option **)

let rec cond_sx n0 e =
  let bin = fun k a b ->
    match cond_sx n0 a with
    | Some p ->
      let (p0, n1) = p in
      let (p1, a') = p0 in
      (match cond_sx n1 b with
       | Some p2 ->
         let (p3, n2) = p2 in
         let (p4, b') = p3 in Some (((app p1 p4), (k a' b')), n2)
       | None -> None)
    | None -> None
  in
  let un = fun k a ->
    match cond_sx n0 a with
    | Some p0 ->
      let (p1, n1) = p0 in let (p, a') = p1 in Some ((p, (k a')), n1)
    | None -> None
  in
  if negb (has_cond e)
  then Some (([], e), n0)
  else (match e with
        | XLt (a, b) -> bin (fun x x0 -> XLt (x, x0)) a b
        | XLe (a, b) -> bin (fun x x0 -> XLe (x, x0)) a b
        | XGt (a, b) -> bin (fun x x0 -> XGt (x, x0)) a b
        | XGe (a, b) -> bin (fun x x0 -> XGe (x, x0)) a b
        | XEq (a, b) -> bin (fun x x0 -> XEq (x, x0)) a b
        | XNe (a, b) -> bin (fun x x0 -> XNe (x, x0)) a b
        | XAnd (a, b) ->
          if has_cond b then None else un (fun a' -> XAnd (a', b)) a
        | XNot a -> un (fun x -> XNot x) a
        | XLtSize (a, b) -> un (fun a' -> XLtSize (a', b)) a
        | XIndex (b, i) -> un (fun x -> XIndex (b, x)) i
        | XArith (o, a, b) -> bin (fun x x0 -> XArith (o, x, x0)) a b
        | XIndexF (b, i, f) -> un (fun i' -> XIndexF (b, i', f)) i
        | XDiv (m, a, b) -> bin (fun x x0 -> XDiv (m, x, x0)) a b
        | XOr (a, b) ->
          if has_cond b then None else un (fun a' -> XOr (a', b)) a
        | XCall (site, g, args) ->
          let cl =
            let rec cl n1 = function
            | [] -> Some (([], []), n1)
            | x :: r ->
              (match cond_sx n1 x with
               | Some p ->
                 let (p0, n2) = p in
                 let (p1, x') = p0 in
                 (match cl n2 r with
                  | Some p2 ->
                    let (p3, n3) = p2 in
                    let (p4, r') = p3 in Some (((app p1 p4), (x' :: r')), n3)
                  | None -> None)
               | None -> None)
            in cl
          in
          (match cl n0 args with
           | Some p0 ->
             let (p1, n1) = p0 in
             let (p, args') = p1 in Some ((p, (XCall (site, g, args'))), n1)
           | None -> None)
        | XCast (t, a) -> un (fun x -> XCast (t, x)) a
        | XBit (o, a, b) -> bin (fun x x0 -> XBit (o, x, x0)) a b
        | XUn (m, a) -> un (fun x -> XUn (m, x)) a
        | XCond (t, c, a, b) ->
          (match cond_sx n0 c with
           | Some p ->
             let (p0, n1) = p in
             let (pc0, c') = p0 in
             (match cond_sx n1 a with
              | Some p1 ->
                let (p2, n2) = p1 in
                let (pa, a') = p2 in
                (match cond_sx n2 b with
                 | Some p3 ->
                   let (p4, n3) = p3 in
                   let (pb, b') = p4 in
                   let tmp = zn "c" n3 in
                   Some
                   (((app pc0 ((IVar (t, tmp, (zero_of t))) :: ((IIf (c',
                       (app pa ((ISet (tmp, a')) :: [])),
                       (app pb ((ISet (tmp, b')) :: [])))) :: []))), (XVar
                   tmp)), (Stdlib.Int.succ n3))
                 | None -> None)
              | None -> None)
           | None -> None)
        | _ -> None)

(** val cond_list : int -> sx list -> ((item list * sx list) * int) option **)

let rec cond_list n0 = function
| [] -> Some (([], []), n0)
| x :: r ->
  (match cond_sx n0 x with
   | Some p ->
     let (p0, n1) = p in
     let (p1, x') = p0 in
     (match cond_list n1 r with
      | Some p2 ->
        let (p3, n2) = p2 in
        let (p4, r') = p3 in Some (((app p1 p4), (x' :: r')), n2)
      | None -> None)
   | None -> None)

(** val cond_args :
    int -> arg list -> ((item list * arg list) * int) option **)

let rec cond_args n0 = function
| [] -> Some (([], []), n0)
| a :: r ->
  (match a with
   | AExp x ->
     (match cond_sx n0 x with
      | Some p ->
        let (p0, n1) = p in
        let (p1, x') = p0 in
        (match cond_args n1 r with
         | Some p2 ->
           let (p3, n2) = p2 in
           let (p4, r') = p3 in Some (((app p1 p4), ((AExp x') :: r')), n2)
         | None -> None)
      | None -> None)
   | _ ->
     (match cond_args n0 r with
      | Some p0 ->
        let (p1, n1) = p0 in let (p, r') = p1 in Some ((p, (a :: r')), n1)
      | None -> None))

(** val cond_item : int -> item -> ((item list * item) * int) option **)

let cond_item n0 y =
  let one0 = fun k e ->
    match cond_sx n0 e with
    | Some p0 ->
      let (p1, n1) = p0 in let (p, e') = p1 in Some ((p, (k e')), n1)
    | None -> None
  in
  let two = fun k a b ->
    match cond_sx n0 a with
    | Some p ->
      let (p0, n1) = p in
      let (p1, a') = p0 in
      (match cond_sx n1 b with
       | Some p2 ->
         let (p3, n2) = p2 in
         let (p4, b') = p3 in Some (((app p1 p4), (k a' b')), n2)
       | None -> None)
    | None -> None
  in
  let many = fun k l ->
    match cond_list n0 l with
    | Some p0 ->
      let (p1, n1) = p0 in let (p, l') = p1 in Some ((p, (k l')), n1)
    | None -> None
  in
  (match y with
   | IVar (t, v, e) -> one0 (fun x -> IVar (t, v, x)) e
   | ISet (v, e) -> one0 (fun x -> ISet (v, x)) e
   | IArith (o, v, a, c) -> two (fun x x0 -> IArith (o, v, x, x0)) a c
   | IPtrMake (t, pv, o, es) -> many (fun x -> IPtrMake (t, pv, o, x)) es
   | IPush (o, es) -> many (fun x -> IPush (o, x)) es
   | IPtrAddr (t, pv, o, i) -> one0 (fun x -> IPtrAddr (t, pv, o, x)) i
   | IStore (pv, e) -> one0 (fun x -> IStore (pv, x)) e
   | IWrite (o, i, e) -> two (fun x x0 -> IWrite (o, x, x0)) i e
   | ITrunc (o, e) -> one0 (fun x -> ITrunc (o, x)) e
   | IIf (c, t, f) -> one0 (fun c' -> IIf (c', t, f)) c
   | IArrowSet (pv, f, e) -> one0 (fun x -> IArrowSet (pv, f, x)) e
   | IWriteF (o, i, f, e) -> two (fun i' e' -> IWriteF (o, i', f, e')) i e
   | IPtrAddrF (t, q, o, i, f) ->
     one0 (fun i' -> IPtrAddrF (t, q, o, i', f)) i
   | ILocal (st, v, args) ->
     (match cond_args n0 args with
      | Some p0 ->
        let (p1, n1) = p0 in
        let (p, args') = p1 in Some ((p, (ILocal (st, v, args'))), n1)
      | None -> None)
   | ICall (site, c, d, args) ->
     (match cond_args n0 args with
      | Some p0 ->
        let (p1, n1) = p0 in
        let (p, args') = p1 in Some ((p, (ICall (site, c, d, args'))), n1)
      | None -> None)
   | IRet a ->
     (match a with
      | AExp e -> one0 (fun e' -> IRet (AExp e')) e
      | _ -> Some (([], y), n0))
   | IPoolMake (t, pv, o, es) -> many (fun x -> IPoolMake (t, pv, o, x)) es
   | IRecPush (o, ks, k, es) -> many (fun x -> IRecPush (o, ks, k, x)) es
   | ISafeStore (sv, e) -> one0 (fun x -> ISafeStore (sv, x)) e
   | IPWrite (tr, o, i, e) -> two (fun x x0 -> IPWrite (tr, o, x, x0)) i e
   | _ -> Some (([], y), n0))

(** val dsb :
    fn list -> string list -> (string * (fkind * ety list)) list -> string ->
    param list -> int -> string list -> bool -> int ->
    (string * (string * arg list)) list -> (string * (fkind * string list))
    list -> string list -> int -> item list -> ((item list * fn list) * int)
    option **)

let rec dsb fs addr fsigs owner oparams site0 gmut ogl fuel dl dp here n0 b =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> None)
    (fun fu ->
    match b with
    | [] -> Some (([], []), n0)
    | y0 :: rest ->
      (match cond_item n0 y0 with
       | Some p ->
         let (p0, n1) = p in
         let (cpre, y1) = p0 in
         (match cpre with
          | [] ->
            let y = rw_item fsigs dl y1 in
            let cont = fun pre lifted dl' dp' here' n' ->
              match dsb fs addr fsigs owner oparams site0 gmut ogl fu dl' dp'
                      here' n' rest with
              | Some p1 ->
                let (p2, n'') = p1 in
                let (r', l') = p2 in
                Some (((app pre r'), (app lifted l')), n'')
              | None -> None
            in
            let sub0 = fun bb n' ->
              dsb fs addr fsigs owner oparams site0 gmut ogl fu dl dp [] n' bb
            in
            let hoisted = fun mk0 e ->
              if (=) (grp_calls fs owner e) 0
              then cont (y :: []) [] dl dp here n1
              else if hoist_ok fs owner oparams gmut ogl e
                   then let (p1, n2) = hoist_grp fs owner site0 n1 e in
                        let (p2, e') = p1 in
                        cont (app p2 ((mk0 e') :: [])) [] dl dp here n2
                   else cont (y :: []) [] dl dp here n1
            in
            (match y with
             | IScope o -> cont (y :: []) [] dl dp (o :: here) n1
             | IScratch o -> cont (y :: []) [] dl dp (o :: here) n1
             | IBuf (t, o) ->
               cont ((IBuf (t, o)) :: []) [] dl dp (o :: here) n1
             | IVar (t, x, e) ->
               (match e with
                | XVar u ->
                  if (=) u "$uninit"
                  then if uninit_ok x rest
                       then cont ((IVar (t, x, (zero_of t))) :: []) [] dl dp
                              here n1
                       else None
                  else hoisted (fun x0 -> IVar (t, x, x0)) (XVar u)
                | _ -> hoisted (fun x0 -> IVar (t, x, x0)) e)
             | ISet (x, e) -> hoisted (fun x0 -> ISet (x, x0)) e
             | IRead _ -> cont (y :: []) [] dl dp here n1
             | IArith (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | IPtrNull (_, _) -> cont (y :: []) [] dl dp here n1
             | IPtrMake (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | IPush (_, _) -> cont (y :: []) [] dl dp here n1
             | IPtrAddr (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | IPtrCopy (_, _, _) -> cont (y :: []) [] dl dp here n1
             | IPtrSet (_, _, _) -> cont (y :: []) [] dl dp here n1
             | IPtrSetNull (_, _) -> cont (y :: []) [] dl dp here n1
             | IStore (_, _) -> cont (y :: []) [] dl dp here n1
             | IWrite (_, _, _) -> cont (y :: []) [] dl dp here n1
             | ITrunc (_, _) -> cont (y :: []) [] dl dp here n1
             | IClear _ -> cont (y :: []) [] dl dp here n1
             | IIf (c, t, f) ->
               (match sub0 t n1 with
                | Some p1 ->
                  let (p2, n2) = p1 in
                  let (t', l1) = p2 in
                  (match sub0 f n2 with
                   | Some p3 ->
                     let (p4, n3) = p3 in
                     let (f', l2) = p4 in
                     if hoist_ok fs owner oparams gmut ogl c
                     then let (p5, n4) = hoist_grp fs owner site0 n3 c in
                          let (p6, c') = p5 in
                          cont (app p6 ((IIf (c', t', f')) :: []))
                            (app l1 l2) dl dp here n4
                     else cont ((IIf (c, t', f')) :: []) (app l1 l2) dl dp
                            here n3
                   | None -> None)
                | None -> None)
             | IFor (k, m, p1, body) ->
               (match sub0 body n1 with
                | Some p2 ->
                  let (p3, n2) = p2 in
                  let (b', l1) = p3 in
                  cont ((IFor (k, m, p1, b')) :: []) l1 dl dp here n2
                | None -> None)
             | IWhile (c, body) ->
               (match sub0 body n1 with
                | Some p1 ->
                  let (p2, n2) = p1 in
                  let (b', l1) = p2 in
                  cont ((IWhile (c, b')) :: []) l1 dl dp here n2
                | None -> None)
             | IArrowSet (_, _, _) -> cont (y :: []) [] dl dp here n1
             | IWriteF (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | IPtrField (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | IPtrAddrF (_, _, _, _, _) -> cont (y :: []) [] dl dp here n1
             | ILocal (_, o, _) -> cont (y :: []) [] dl dp (o :: here) n1
             | ICall (site, c, d, args) ->
               (match c with
                | CFree g ->
                  (match dlf fsigs dl g with
                   | Some p1 ->
                     let (h, extra) = p1 in
                     cont ((ICall (site, (CFree h), d,
                       (app args extra))) :: []) [] dl dp here n1
                   | None ->
                     (match dpf fs addr fsigs dp g with
                      | Some p1 ->
                        let (_, cands) = p1 in
                        let pre =
                          match d with
                          | DBool -> []
                          | DNone -> []
                          | DVar (t, x) -> (IVar (t, x, (zero_of t))) :: []
                          | _ -> []
                        in
                        let d' =
                          match d with
                          | DBool -> None
                          | DNone -> Some DNone
                          | DVar (_, x) -> Some (DSet x)
                          | DSet x -> Some (DSet x)
                          | _ -> None
                        in
                        (match d' with
                         | Some d2 ->
                           let chain =
                             fold_right (fun kc acc -> (IIf ((XEq ((XVar g),
                               (XNum (Z.of_nat (fst kc))))), ((ICall
                               ((fresh_site site0 (add n1 (fst kc))), (CFree
                               (snd kc)), d2, args)) :: []), acc)) :: []) []
                               (combine (seq 0 (length cands)) cands)
                           in
                           cont (app pre chain) [] dl dp here
                             (add n1 (length cands))
                         | None -> None)
                      | None ->
                        let ha =
                          let rec ha n2 = function
                          | [] -> Some (([], []), n2)
                          | a :: r ->
                            (match a with
                             | AExp e ->
                               if hoist_ok fs owner oparams gmut ogl e
                               then let (p1, n3) =
                                      hoist_grp fs owner site0 n2 e
                                    in
                                    let (p2, e') = p1 in
                                    (match ha n3 r with
                                     | Some p3 ->
                                       let (p4, n4) = p3 in
                                       let (p5, r') = p4 in
                                       Some (((app p2 p5), ((AExp
                                       e') :: r')), n4)
                                     | None -> None)
                               else (match ha n2 r with
                                     | Some p1 ->
                                       let (p2, n3) = p1 in
                                       let (p3, r') = p2 in
                                       Some ((p3, ((AExp e) :: r')), n3)
                                     | None -> None)
                             | _ ->
                               (match ha n2 r with
                                | Some p1 ->
                                  let (p2, n3) = p1 in
                                  let (p3, r') = p2 in
                                  Some ((p3, (a :: r')), n3)
                                | None -> None))
                          in ha
                        in
                        (match ha n1 args with
                         | Some p1 ->
                           let (p2, n2) = p1 in
                           let (p3, args') = p2 in
                           cont
                             (app p3 ((ICall (site, (CFree g), d,
                               args')) :: [])) [] dl dp here n2
                         | None -> None)))
                | CMeth (_, _, _) -> cont (y :: []) [] dl dp here n1)
             | IFail -> cont (y :: []) [] dl dp here n1
             | IDivCk (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | ILit (_, _) -> cont (y :: []) [] dl dp here n1
             | IArr (t, o, k, es) ->
               cont ((IArr (t, o, k, es)) :: []) [] dl dp (o :: here) n1
             | IPtrLoad (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | IReadOr (_, _) -> cont (y :: []) [] dl dp here n1
             | IGuard (_, _) -> cont (y :: []) [] dl dp here n1
             | IBreak -> cont (y :: []) [] dl dp here n1
             | IContinue -> cont (y :: []) [] dl dp here n1
             | IIsland (_, _, _) -> cont (y :: []) [] dl dp here n1
             | IRec (_, _, _, _, _, _) -> cont (y :: []) [] dl dp here n1
             | IRecur (_, _, _) -> cont (y :: []) [] dl dp here n1
             | IRet a ->
               (match a with
                | AExp e -> hoisted (fun e' -> IRet (AExp e')) e
                | AName _ -> cont (y :: []) [] dl dp here n1
                | ANull -> cont (y :: []) [] dl dp here n1)
             | IObjCopy (_, _, _) -> cont (y :: []) [] dl dp here n1
             | IObjSet (_, _, _) -> cont (y :: []) [] dl dp here n1
             | IPool (_, o) -> cont (y :: []) [] dl dp (o :: here) n1
             | IPoolMake (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | IFree (_, _) -> cont (y :: []) [] dl dp here n1
             | IRecBuf (o, _) -> cont (y :: []) [] dl dp (o :: here) n1
             | IRecPush (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | IForEach (site, o, ks, hs, dflt) ->
               let hand =
                 let rec hand n2 = function
                 | [] -> Some (([], []), n2)
                 | p1 :: r ->
                   let (p2, bb) = p1 in
                   let (k, rb) = p2 in
                   (match dsb fs addr fsigs owner oparams site0 gmut ogl fu
                            dl dp [] n2 bb with
                    | Some p3 ->
                      let (p4, n3) = p3 in
                      let (bb', l1) = p4 in
                      (match hand n3 r with
                       | Some p5 ->
                         let (p6, n4) = p5 in
                         let (r', l2) = p6 in
                         Some (((((k, rb), bb') :: r'), (app l1 l2)), n4)
                       | None -> None)
                    | None -> None)
                 in hand
               in
               (match hand n1 hs with
                | Some p1 ->
                  let (p2, n2) = p1 in
                  let (hs', l1) = p2 in
                  (match dflt with
                   | Some bb ->
                     (match dsb fs addr fsigs owner oparams site0 gmut ogl fu
                              dl dp [] n2 bb with
                      | Some p3 ->
                        let (p4, n3) = p3 in
                        let (bb', l2) = p4 in
                        cont ((IForEach (site, o, ks, hs', (Some
                          bb'))) :: []) (app l1 l2) dl dp here n3
                      | None -> None)
                   | None ->
                     cont ((IForEach (site, o, ks, hs', None)) :: []) l1 dl
                       dp here n2)
                | None -> None)
             | ITextView (_, _, _) -> cont (y :: []) [] dl dp here n1
             | IHRet -> cont (y :: []) [] dl dp here n1
             | IRange (t, _, x, o, body) ->
               let x' = (^) x ((^) "$" (string_of_nat n1)) in
               (match sub0 (map (ren_item x x') body) (Stdlib.Int.succ n1) with
                | Some p1 ->
                  let (p2, n2) = p1 in
                  let (body', l1) = p2 in
                  if existsb (resizes o) body'
                  then None
                  else let j = zn "j" n1 in
                       cont ((IVar (TyU64, j, (XNumT (TyU64,
                         Zbig.zero)))) :: ((IWhile ((XLtSize ((XVar j), o)),
                         ((IVar (t, x', (XIndex (o, (XVar j))))) :: ((ISet
                         (j, (XArith (AAdd, (XVar j), (XNumT (TyU64,
                         Zbig.one)))))) :: body')))) :: [])) l1 dl dp here n2
                | None -> None)
             | IMove (_, d, s) ->
               if (&&)
                    ((&&) (match here with
                           | [] -> false
                           | s' :: _ -> (=) s s') (negb (mentions s rest)))
                    (negb ((=) d s))
               then dsb fs addr fsigs owner oparams site0 gmut ogl fu dl dp
                      here n1 (map (ren_item d s) rest)
               else None
             | IAlias (_, ty0, x, t) ->
               if (=) x t
               then None
               else (match ty0 with
                     | TyStruct s ->
                       ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                          (fun _ ->
                          dsb fs addr fsigs owner oparams site0 gmut ogl fu
                            dl dp here n1 (map (ren_item x t) rest))
                          (fun a s0 ->
                          (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                            (fun b0 b1 b2 b3 b4 b5 b6 b7 ->
                            if b0
                            then if b1
                                 then dsb fs addr fsigs owner oparams site0
                                        gmut ogl fu dl dp here n1
                                        (map (ren_item x t) rest)
                                 else if b2
                                      then dsb fs addr fsigs owner oparams
                                             site0 gmut ogl fu dl dp here n1
                                             (map (ren_item x t) rest)
                                      else if b3
                                           then dsb fs addr fsigs owner
                                                  oparams site0 gmut ogl fu
                                                  dl dp here n1
                                                  (map (ren_item x t) rest)
                                           else if b4
                                                then dsb fs addr fsigs owner
                                                       oparams site0 gmut ogl
                                                       fu dl dp here n1
                                                       (map (ren_item x t)
                                                         rest)
                                                else if b5
                                                     then if b6
                                                          then if b7
                                                               then dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                               else ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest))
                                                                    (fun a0 s1 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b8 b9 b10 b11 b12 b13 b14 b15 ->
                                                                    if b8
                                                                    then 
                                                                    if b9
                                                                    then 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    if b10
                                                                    then 
                                                                    if b11
                                                                    then 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    if b12
                                                                    then 
                                                                    if b13
                                                                    then 
                                                                    if b14
                                                                    then 
                                                                    if b15
                                                                    then 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest))
                                                                    (fun a1 s2 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b16 b17 b18 b19 b20 b21 b22 b23 ->
                                                                    if b16
                                                                    then 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    if b17
                                                                    then 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    if b18
                                                                    then 
                                                                    if b19
                                                                    then 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    if b20
                                                                    then 
                                                                    if b21
                                                                    then 
                                                                    if b22
                                                                    then 
                                                                    if b23
                                                                    then 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest))
                                                                    (fun a2 s3 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b24 b25 b26 b27 b28 b29 b30 b31 ->
                                                                    if b24
                                                                    then 
                                                                    if b25
                                                                    then 
                                                                    if b26
                                                                    then 
                                                                    if b27
                                                                    then 
                                                                    if b28
                                                                    then 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    if b29
                                                                    then 
                                                                    if b30
                                                                    then 
                                                                    if b31
                                                                    then 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    match 
                                                                    assoc dl t with
                                                                    | Some r ->
                                                                    cont []
                                                                    [] ((x,
                                                                    r) :: dl)
                                                                    dp here n1
                                                                    | None ->
                                                                    None)
                                                                    (fun _ _ ->
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest))
                                                                    s3)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest))
                                                                    a2)
                                                                    s2)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest))
                                                                    a1)
                                                                    s1)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest)
                                                                    else 
                                                                    dsb fs
                                                                    addr
                                                                    fsigs
                                                                    owner
                                                                    oparams
                                                                    site0
                                                                    gmut ogl
                                                                    fu dl dp
                                                                    here n1
                                                                    (map
                                                                    (ren_item
                                                                    x t) rest))
                                                                    a0)
                                                                    s0)
                                                          else dsb fs addr
                                                                 fsigs owner
                                                                 oparams
                                                                 site0 gmut
                                                                 ogl fu dl dp
                                                                 here n1
                                                                 (map
                                                                   (ren_item
                                                                    x t) rest)
                                                     else dsb fs addr fsigs
                                                            owner oparams
                                                            site0 gmut ogl fu
                                                            dl dp here n1
                                                            (map
                                                              (ren_item x t)
                                                              rest)
                            else dsb fs addr fsigs owner oparams site0 gmut
                                   ogl fu dl dp here n1
                                   (map (ren_item x t) rest))
                            a)
                          s)
                     | _ ->
                       dsb fs addr fsigs owner oparams site0 gmut ogl fu dl
                         dp here n1 (map (ren_item x t) rest))
             | ILam (f, dflt, caps0, ps, rk, body) ->
               let name = (^) owner ((^) "$" f) in
               let mut = lam_mut dflt in
               let caps = lam_caps caps0 body in
               let byref = lam_byref caps0 in
               let copied = fun v -> (&&) mut (negb (byref v)) in
               let lcaps = lam_lcaps dflt caps0 body in
               (match dsb fs addr fsigs owner oparams site0 gmut ogl fu [] []
                        [] n1 body with
                | Some p1 ->
                  let (p2, n2) = p1 in
                  let (body', l1) = p2 in
                  let split =
                    match rk with
                    | FRoot -> None
                    | FBool -> None
                    | FVoid -> Some (body', ANull)
                    | FVal _ ->
                      (match rev body' with
                       | [] -> None
                       | i :: r ->
                         (match i with
                          | IRet a ->
                            (match a with
                             | AExp e -> Some ((rev r), (AExp e))
                             | _ -> None)
                          | _ -> None))
                    | _ -> None
                  in
                  let extra =
                    map (fun cb0 ->
                      match fst cb0 with
                      | PVal (_, v) ->
                        AExp (XVar (if byref v then v else (^) f ((^) "$" v)))
                      | PRef (_, v) ->
                        AName (if copied v then (^) f ((^) "$" v) else v)
                      | PBuf (_, v) -> AName v
                      | PStruct (_, v) -> AName v
                      | _ -> ANull) lcaps
                  in
                  let copies =
                    flat_map (fun cb0 ->
                      match fst cb0 with
                      | PVal (t, v) ->
                        if byref v
                        then []
                        else (IVar (t, ((^) f ((^) "$" v)), (XVar v))) :: []
                      | _ -> []) caps
                  in
                  (match split with
                   | Some p3 ->
                     let (bd, ret) = p3 in
                     if existsb (fun a ->
                          match a with
                          | ANull -> true
                          | _ -> false) extra
                     then None
                     else cont copies ({ fn_name = name; fn_kind = rk;
                            fn_params = (app ps (map fst lcaps)); fn_body =
                            bd; fn_ret = ret } :: l1) ((f, (name,
                            extra)) :: dl) dp here n2
                   | None -> None)
                | None -> None)
             | IClos (x, g, args) ->
               (match find_fn fs g with
                | Some h ->
                  (match h.fn_kind with
                   | FClos ->
                     (match h.fn_body with
                      | [] -> None
                      | i :: l ->
                        (match i with
                         | ILam (_, dflt, caps, _, _, _) ->
                           (match l with
                            | [] ->
                              if (&&)
                                   ((&&)
                                     ((=) (length args) (length h.fn_params))
                                     (forallb (fun p1 ->
                                       match p1 with
                                       | PVal (_, _) -> true
                                       | _ -> false) h.fn_params))
                                   (forallb (fun cb0 ->
                                     match fst cb0 with
                                     | PVal (t, v) ->
                                       existsb (fun p1 ->
                                         match p1 with
                                         | PVal (t', v') ->
                                           (&&) ((=) v v') (ety_eqb t t')
                                         | _ -> false) h.fn_params
                                     | _ -> false) caps)
                              then let copies =
                                     map (fun pa ->
                                       match fst pa with
                                       | PVal (t, v) ->
                                         IVar (t, ((^) x ((^) "$" v)),
                                           (snd pa))
                                       | _ -> IFail)
                                       (combine h.fn_params args)
                                   in
                                   let extra =
                                     map (fun cb0 ->
                                       match fst cb0 with
                                       | PVal (_, v) ->
                                         if lam_mut dflt
                                         then AName ((^) x ((^) "$" v))
                                         else AExp (XVar ((^) x ((^) "$" v)))
                                       | _ -> ANull) caps
                                   in
                                   cont copies [] ((x, (((^) g "$l"),
                                     extra)) :: dl) dp here n1
                              else None
                            | _ :: _ -> None)
                         | _ -> None))
                   | _ -> None)
                | None -> None)
             | IFnPtr (_, f, rk, pts, cands, init) ->
               let cs = csig fs addr rk pts in
               if (&&) (negb (is_nil cands))
                    (forallb (fun g -> existsb ((=) g) cs) cands)
               then (match fp_set f cs init with
                     | Some st ->
                       cont ((IVar (TyInt, f, (XNum Zbig.zero))) :: st) []
                         ((f, ((sig_name rk pts), ((AExp (XVar
                         f)) :: []))) :: dl) ((f, (rk, cs)) :: dp) here n1
                     | None -> None)
               else None
             | IFnSet (f, init) ->
               (match dpf fs addr fsigs dp f with
                | Some p1 ->
                  let (_, cands) = p1 in
                  (match fp_set f cands init with
                   | Some st -> cont st [] dl dp here n1
                   | None -> None)
                | None -> None)
             | IRecEdit (site, o, ks, hs) ->
               let hand =
                 let rec hand n2 = function
                 | [] -> Some (([], []), n2)
                 | p1 :: r ->
                   let (p2, bb) = p1 in
                   let (k, rb) = p2 in
                   (match dsb fs addr fsigs owner oparams site0 gmut ogl fu
                            dl dp [] n2 (map (ren_item rb ((^) "#" rb)) bb) with
                    | Some p3 ->
                      let (p4, n3) = p3 in
                      let (bb', l1) = p4 in
                      (match hand n3 r with
                       | Some p5 ->
                         let (p6, n4) = p5 in
                         let (r', l2) = p6 in
                         Some (((((k, ((^) "#" rb)), bb') :: r'),
                         (app l1 l2)), n4)
                       | None -> None)
                    | None -> None)
                 in hand
               in
               (match hand n1 hs with
                | Some p1 ->
                  let (p2, n2) = p1 in
                  let (hs', l1) = p2 in
                  cont ((IForEach (site, o, ks, hs', None)) :: []) l1 dl dp
                    here n2
                | None -> None)
             | IRecMark (o, m, _) ->
               let upto =
                 fold_left (fun acc ib ->
                   if hits m (item_names (snd ib))
                   then Stdlib.Int.succ (fst ib)
                   else acc) (combine (seq 0 (length rest)) rest) 0
               in
               if forallb (mark_ok o m) (firstn upto rest)
               then cont (y :: []) [] dl dp here n1
               else None
             | IRecTrunc (_, _, _) -> cont (y :: []) [] dl dp here n1
             | IRecClear (_, _) -> cont (y :: []) [] dl dp here n1
             | IPoolT (_, o) -> cont (y :: []) [] dl dp (o :: here) n1
             | IPoolIdx (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | ISafe (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | ISafeStore (_, _) -> cont (y :: []) [] dl dp here n1
             | IPWrite (_, _, _, _) -> cont (y :: []) [] dl dp here n1
             | ICheck _ -> cont (y :: []) [] dl dp here n1
             | IPtrLocal (_, p1, x) ->
               let r = map (ploc p1 x) rest in
               if (||) ((=) p1 x) (mentions p1 r)
               then None
               else dsb fs addr fsigs owner oparams site0 gmut ogl fu dl dp
                      here n1 r
             | IRecReadAt (_, _, _, _, _, _) ->
               cont (y :: []) [] dl dp here n1)
          | _ :: _ ->
            (match dsb fs addr fsigs owner oparams site0 gmut ogl fu dl dp
                     here n1 cpre with
             | Some p1 ->
               let (p2, n2) = p1 in
               let (r1, l1) = p2 in
               (match dsb fs addr fsigs owner oparams site0 gmut ogl fu dl dp
                        here n2 (y1 :: rest) with
                | Some p3 ->
                  let (p4, n3) = p3 in
                  let (r2, l2) = p4 in Some (((app r1 r2), (app l1 l2)), n3)
                | None -> None)
             | None -> None))
       | None -> None))
    fuel

(** val targ_text : targ -> string **)

let targ_text = function
| TAType t -> cty t
| TAVal z0 -> string_of_Z z0
| TALam h -> h

(** val inst_name : string -> targ list -> string **)

let inst_name g args =
  (^) g ((^) "<" ((^) (sepj (map targ_text args)) ">"))

(** val subst_name : (string * targ) list -> string -> string **)

let subst_name sub0 g =
  match index 0 "<" g with
  | Some i ->
    let head = substring 0 i g in
    let inner =
      substring (Stdlib.Int.succ i)
        (sub (sub (length0 g) (Stdlib.Int.succ i)) (Stdlib.Int.succ 0)) g
    in
    let parts = map trim_sp (split_on ',' inner) in
    (^) head
      ((^) "<"
        ((^)
          (sepj
            (map (fun a ->
              match assoc sub0 a with
              | Some t -> targ_text t
              | None -> a) parts)) ">"))
  | None -> g

(** val subst_ty : (string * targ) list -> ety -> ety **)

let subst_ty sub0 t = match t with
| TyStruct s ->
  (match assoc sub0 s with
   | Some t0 -> (match t0 with
                 | TAType t' -> t'
                 | _ -> t)
   | None -> t)
| _ -> t

(** val subst_var :
    (string * targ) list -> (string * ety option) list -> string -> sx **)

let subst_var sub0 ps x =
  match assoc sub0 x with
  | Some t0 ->
    (match t0 with
     | TAVal z0 ->
       (match assoc ps x with
        | Some o ->
          (match o with
           | Some t ->
             (match t with
              | TyInt -> XNum z0
              | _ ->
                if lit_ok t z0 then XNumT (t, z0) else XCast (t, (XNum z0)))
           | None -> XVar x)
        | None -> XVar x)
     | _ -> XVar x)
  | None -> XVar x

(** val targ_ok : (string * ety option) -> targ -> bool **)

let targ_ok p a =
  match snd p with
  | Some t ->
    (match a with
     | TAVal z0 -> (&&) (is_num_t t) (in_t t z0)
     | _ -> false)
  | None -> (match a with
             | TAVal _ -> false
             | _ -> true)

(** val all_some : 'a1 option list -> 'a1 list option **)

let rec all_some = function
| [] -> Some []
| o :: r ->
  (match o with
   | Some x -> option_map (fun x0 -> x :: x0) (all_some r)
   | None -> None)

(** val lams_of : item -> item list **)

let rec lams_of it =
  let nl0 =
    let rec nl0 = function
    | [] -> []
    | x :: r -> app (lams_of x) (nl0 r)
    in nl0
  in
  (match it with
   | IIf (_, t, f) -> app (nl0 t) (nl0 f)
   | IFor (_, _, _, b) -> nl0 b
   | IWhile (_, b) -> nl0 b
   | IReadOr (_, b) -> nl0 b
   | IGuard (_, b) -> nl0 b
   | IRec (_, _, _, _, _, b) -> nl0 b
   | IRange (_, _, _, _, b) -> nl0 b
   | ILam (_, _, _, _, _, _) -> it :: []
   | _ -> [])

(** val find_lam :
    fn list -> string -> ((int * (param * bool) list) * item list) option **)

let find_lam fs h =
  match index 0 "$" h with
  | Some i ->
    let o = substring 0 i h in
    let v =
      substring (Stdlib.Int.succ i) (sub (length0 h) (Stdlib.Int.succ i)) h
    in
    (match find_fn fs o with
     | Some f ->
       (match filter (fun it ->
                match it with
                | ILam (f', _, _, _, _, _) -> (=) f' v
                | _ -> false) (flat_map lams_of f.fn_body) with
        | [] -> None
        | i0 :: l ->
          (match i0 with
           | ILam (_, dflt, caps, _, _, b) ->
             (match l with
              | [] -> if has_dollar v then None else Some ((dflt, caps), b)
              | _ :: _ -> None)
           | _ -> None))
     | None -> None)
  | None -> None

(** val lam_cparam : string -> (param * bool) -> (param * arg) option **)

let lam_cparam x cb0 =
  let n0 =
    (^) x
      ((^) "$"
        (match fst cb0 with
         | PVal (_, v) -> v
         | PRef (_, v) -> v
         | PBuf (_, v) -> v
         | PStruct (_, v) -> v
         | _ -> ""))
  in
  (match fst cb0 with
   | PVal (t, _) -> Some ((PVal (t, n0)), (AExp (XVar n0)))
   | PRef (t, _) -> Some ((PRef (t, n0)), (AName n0))
   | PBuf (t, _) -> Some ((PBuf (t, n0)), (AName n0))
   | PStruct (s, _) -> Some ((PStruct (s, n0)), (AName n0))
   | _ -> None)

(** val instantiate :
    fn list -> tmpl -> targ list -> (fn * (string * (string * arg list))
    list) option **)

let instantiate fs tm args =
  let ps = tm.tm_params in
  if (&&) ((=) (length ps) (length args))
       (forallb (fun pa -> targ_ok (fst pa) (snd pa)) (combine ps args))
  then let sub0 = combine (map fst ps) args in
       let sst = fun s ->
         match assoc sub0 s with
         | Some t ->
           (match t with
            | TAType t0 -> (match t0 with
                            | TyStruct s' -> s'
                            | _ -> s)
            | _ -> s)
         | None -> s
       in
       let fit = fun it ->
         match it with
         | ICall (st, c, d, a) ->
           (match c with
            | CFree _ -> it
            | CMeth (s, r, m) -> ICall (st, (CMeth ((sst s), r, m)), d, a))
         | _ -> it
       in
       let h =
         mfn (subst_ty sub0) (subst_var sub0 ps) (fun n0 -> n0)
           (subst_name sub0) (fun site g a -> XCall (site, g, a)) (fun _ a ->
           a) (fun e -> e) fit tm.tm_fn
       in
       let obj_param = fun p ->
         match p with
         | PVal (t, x) -> (match t with
                           | TyStruct s -> PObjV (s, x)
                           | _ -> p)
         | PRef (t, x) -> (match t with
                           | TyStruct s -> PStruct (s, x)
                           | _ -> p)
         | _ -> p
       in
       let lamp = fun p ->
         match p with
         | PVal (t, x) ->
           (match t with
            | TyInt -> Some ((p :: []), [])
            | TyChar -> Some ((p :: []), [])
            | TyStruct s ->
              (match assoc sub0 s with
               | Some t0 ->
                 (match t0 with
                  | TAType _ -> Some ((p :: []), [])
                  | TAVal _ -> Some ((p :: []), [])
                  | TALam hl ->
                    (match find_lam fs hl with
                     | Some p0 ->
                       let (p1, b) = p0 in
                       let (dflt, caps) = p1 in
                       if (&&) (lam_mut dflt)
                            (match p with
                             | PVal (_, _) -> true
                             | _ -> false)
                       then None
                       else (match all_some
                                     (map (lam_cparam x)
                                       (lam_lcaps dflt caps b)) with
                             | Some cps ->
                               Some ((map fst cps), ((x, (hl,
                                 (map snd cps))) :: []))
                             | None -> None)
                     | None -> None))
               | None -> Some ((p :: []), []))
            | _ -> Some ((p :: []), []))
         | PRef (t, x) ->
           (match t with
            | TyStruct s ->
              (match assoc sub0 s with
               | Some t0 ->
                 (match t0 with
                  | TALam hl ->
                    (match find_lam fs hl with
                     | Some p0 ->
                       let (p1, b) = p0 in
                       let (dflt, caps) = p1 in
                       if (&&) (lam_mut dflt)
                            (match p with
                             | PVal (_, _) -> true
                             | _ -> false)
                       then None
                       else (match all_some
                                     (map (lam_cparam x)
                                       (lam_lcaps dflt caps b)) with
                             | Some cps ->
                               Some ((map fst cps), ((x, (hl,
                                 (map snd cps))) :: []))
                             | None -> None)
                     | None -> None)
                  | _ -> Some ((p :: []), []))
               | None -> Some ((p :: []), []))
            | _ -> Some ((p :: []), []))
         | _ -> Some ((p :: []), [])
       in
       (match all_some (map lamp h.fn_params) with
        | Some r ->
          Some ({ fn_name = (inst_name tm.tm_fn.fn_name args); fn_kind =
            h.fn_kind; fn_params =
            (map obj_param
              (app
                (flat_map (fun x -> if is_nil (snd x) then fst x else []) r)
                (flat_map (fun x -> if is_nil (snd x) then [] else fst x) r)));
            fn_body = h.fn_body; fn_ret = h.fn_ret }, (flat_map snd r))
        | None -> None)
  else None

(** val pshape : param -> string **)

let pshape = function
| PVal (t, _) -> (^) "v" (cty t)
| PRef (t, _) -> (^) "r" (cty t)
| PBuf (t, _) -> (^) "b" (cty t)
| PStruct (s, _) -> (^) "s" s
| _ -> "?"

(** val pname_shape : param list -> string -> string **)

let pname_shape ps n0 =
  match find (fun p -> existsb ((=) n0) (param_names (p :: []))) ps with
  | Some p -> pshape p
  | None -> "?"

(** val lam_inst_ok :
    fn list -> string -> (string * (string * arg list)) list -> bool **)

let lam_inst_ok fs inst l =
  match find_fn fs inst with
  | Some fi ->
    forallb (fun e ->
      let (_, y0) = e in
      let (h, exs) = y0 in
      (match find_fn fs h with
       | Some lf ->
         let tl0 = skipn (sub (length lf.fn_params) (length exs)) lf.fn_params
         in
         (&&) ((<=) (length exs) (length lf.fn_params))
           (forallb (fun pe ->
             let s1 = pshape (fst pe) in
             let s2 =
               match snd pe with
               | AExp e0 ->
                 (match e0 with
                  | XVar n0 ->
                    if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
                         "v" s1
                    then pname_shape fi.fn_params n0
                    else "?"
                  | _ -> "?")
               | AName n0 ->
                 if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
                      "v" s1
                 then "?"
                 else pname_shape fi.fn_params n0
               | ANull -> "?"
             in
             (&&) (negb ((=) s1 "?")) ((=) s1 s2)) (combine tl0 exs))
       | None -> false)) l
  | None -> false

(** val sinst_name : string -> targ list -> string **)

let sinst_name s args =
  (^) s
    ((^) "<"
      ((^)
        (fold_right (fun a acc ->
          (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

            (fun _ -> targ_text a)
            (fun _ _ -> (^) (targ_text a) ((^) "," acc))
            acc) "" args) ">"))

(** val sinst : stmpl -> targ list -> sdecl option **)

let sinst st args =
  let ps = st.stm_params in
  let d = st.stm_decl in
  if (&&) ((=) (length ps) (length args))
       (forallb (fun pa ->
         let (_, y0) = fst pa in
         (match y0 with
          | Some t ->
            (match snd pa with
             | TAVal z0 -> (&&) (is_num_t t) (in_t t z0)
             | _ -> false)
          | None -> (match snd pa with
                     | TAType t -> is_scalar t
                     | _ -> false))) (combine ps args))
  then let sub0 = combine (map fst ps) args in
       let name = sinst_name d.sd_name args in
       let fit = fun it ->
         match it with
         | ICall (site, c, dd, a) ->
           (match c with
            | CFree _ -> it
            | CMeth (s0, r, m) ->
              if (=) s0 d.sd_name
              then ICall (site, (CMeth (name, r, m)), dd, a)
              else it)
         | _ -> it
       in
       let mf =
         mfn (subst_ty sub0) (subst_var sub0 ps) (fun n0 -> n0)
           (subst_name sub0) (fun site g a -> XCall (site, g, a)) (fun _ a ->
           a) (fun e -> e) fit
       in
       let me = fun e ->
         match (mf { fn_name = ""; fn_kind = FVoid; fn_params = []; fn_body =
                 []; fn_ret = (AExp e) }).fn_ret with
         | AExp e' -> e'
         | _ -> e
       in
       let mfield = fun fd ->
         match fd with
         | FScalar (t, f, e) -> Some (FScalar ((subst_ty sub0 t), f, (me e)))
         | FPtr (t, f) -> Some (FPtr ((subst_ty sub0 t), f))
         | FBuf (t, f) -> Some (FBuf ((subst_ty sub0 t), f))
         | FStruct (s0, f) -> Some (FStruct (s0, f))
         | _ -> None
       in
       (match all_some (map mfield d.sd_fields) with
        | Some fs ->
          Some { sd_name = name; sd_fields = fs; sd_ctor =
            (option_map (fun c ->
              let c' = mf c in
              { fn_name = name; fn_kind = c'.fn_kind; fn_params =
              c'.fn_params; fn_body = c'.fn_body; fn_ret = c'.fn_ret })
              d.sd_ctor); sd_dtor =
            (option_map (fun b -> (mf (dtor_fn b)).fn_body) d.sd_dtor);
            sd_methods = (map mf d.sd_methods) }
        | None -> None)
  else None

(** val quiet_sx : sx -> bool **)

let rec quiet_sx = function
| XNum _ -> true
| XChr _ -> true
| XVar _ -> true
| XLt (a, b) -> (&&) (quiet_sx a) (quiet_sx b)
| XLe (a, b) -> (&&) (quiet_sx a) (quiet_sx b)
| XGt (a, b) -> (&&) (quiet_sx a) (quiet_sx b)
| XGe (a, b) -> (&&) (quiet_sx a) (quiet_sx b)
| XEq (a, b) -> (&&) (quiet_sx a) (quiet_sx b)
| XNe (a, b) -> (&&) (quiet_sx a) (quiet_sx b)
| XAnd (a, b) -> (&&) (quiet_sx a) (quiet_sx b)
| XNot a -> quiet_sx a
| XArith (_, a, b) -> (&&) (quiet_sx a) (quiet_sx b)
| XOr (a, b) -> (&&) (quiet_sx a) (quiet_sx b)
| XNumT (_, _) -> true
| XBool _ -> true
| XCast (_, a) -> quiet_sx a
| XFlt (_, _) -> true
| XBit (_, a, b) -> (&&) (quiet_sx a) (quiet_sx b)
| XUn (_, a) -> quiet_sx a
| XCond (_, c, a, b) -> (&&) ((&&) (quiet_sx c) (quiet_sx a)) (quiet_sx b)
| _ -> false

(** val quiet_items : int -> item list -> bool **)

let rec quiet_items fuel b =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> false)
    (fun fu ->
    forallb (fun it ->
      match it with
      | IVar (t, _, e) -> (&&) (is_scalar t) (quiet_sx e)
      | ISet (_, e) -> quiet_sx e
      | IArith (_, _, a, b0) -> (&&) (quiet_sx a) (quiet_sx b0)
      | IIf (c, t, f) ->
        (&&) ((&&) (quiet_sx c) (quiet_items fu t)) (quiet_items fu f)
      | IFor (_, n0, _, bb) -> (&&) (quiet_sx n0) (quiet_items fu bb)
      | IWhile (c, bb) -> (&&) (quiet_sx c) (quiet_items fu bb)
      | IBreak -> true
      | IContinue -> true
      | _ -> false) b)
    fuel

(** val quiet_body : item list -> bool **)

let quiet_body b =
  quiet_items (Stdlib.Int.succ (bsize b)) b

(** val inherit_structs : sdecl list -> sdecl list -> sdecl list option **)

let rec inherit_structs ss done0 =
  match ss with
  | [] -> Some (rev done0)
  | d :: r ->
    let isb = fun fd -> match fd with
                        | FBase _ -> true
                        | _ -> false in
    (match d.sd_fields with
     | [] -> if existsb isb [] then None else inherit_structs r (d :: done0)
     | f :: own ->
       (match f with
        | FBase b ->
          (match find_struct done0 b with
           | Some bd ->
             let bf =
               match bd.sd_fields with
               | [] -> []
               | f0 :: x -> (match f0 with
                             | FBase _ -> x
                             | x0 -> x0 :: x)
             in
             let ctor_ok =
               match bd.sd_ctor with
               | Some c ->
                 (&&) (is_nil c.fn_params) (negb (block_rets c.fn_body))
               | None -> true
             in
             let dtor_ok =
               match bd.sd_dtor with
               | Some x -> quiet_body x
               | None -> true
             in
             if (||)
                  ((||)
                    ((||) (existsb isb own)
                      (negb (nodup_str (map fd_name (app bf own)))))
                    (negb ctor_ok)) (negb dtor_ok)
             then None
             else let blk = fun x -> IIf ((XBool true), x, []) in
                  let ctor =
                    match bd.sd_ctor with
                    | Some cb0 ->
                      (match d.sd_ctor with
                       | Some cd ->
                         Some { fn_name = cd.fn_name; fn_kind = cd.fn_kind;
                           fn_params = cd.fn_params; fn_body =
                           ((blk cb0.fn_body) :: cd.fn_body); fn_ret =
                           cd.fn_ret }
                       | None ->
                         Some { fn_name = d.sd_name; fn_kind = cb0.fn_kind;
                           fn_params = []; fn_body =
                           ((blk cb0.fn_body) :: []); fn_ret = cb0.fn_ret })
                    | None -> d.sd_ctor
                  in
                  (match bd.sd_dtor with
                   | Some bb ->
                     (match d.sd_dtor with
                      | Some dd ->
                        if block_rets dd
                        then None
                        else inherit_structs r ({ sd_name = d.sd_name;
                               sd_fields = ((FBase b) :: (app bf own));
                               sd_ctor = ctor; sd_dtor = (Some
                               (app dd ((blk bb) :: []))); sd_methods =
                               d.sd_methods } :: done0)
                      | None ->
                        let ddt = None in
                        let dt =
                          match ddt with
                          | Some _ -> ddt
                          | None -> Some ((blk bb) :: [])
                        in
                        inherit_structs r ({ sd_name = d.sd_name; sd_fields =
                          ((FBase b) :: (app bf own)); sd_ctor = ctor;
                          sd_dtor = dt; sd_methods = d.sd_methods } :: done0))
                   | None ->
                     let dt = d.sd_dtor in
                     inherit_structs r ({ sd_name = d.sd_name; sd_fields =
                       ((FBase b) :: (app bf own)); sd_ctor = ctor; sd_dtor =
                       dt; sd_methods = d.sd_methods } :: done0))
           | None -> None)
        | x ->
          if existsb isb (x :: own)
          then None
          else inherit_structs r (d :: done0)))

(** val stmpl_ok : sdecl list -> stmpl -> bool **)

let stmpl_ok ss st =
  (&&)
    ((&&) (nodup_str (map fst st.stm_params))
      (forallb (fun p ->
        match find_struct ss (fst p) with
        | Some _ -> false
        | None -> true) st.stm_params))
    (match find_struct ss st.stm_decl.sd_name with
     | Some _ -> false
     | None -> true)

(** val tmpl_ok : sdecl list -> tmpl -> bool **)

let tmpl_ok ss tm =
  (&&) (nodup_str (map fst tm.tm_params))
    (forallb (fun p ->
      match find_struct ss (fst p) with
      | Some _ -> false
      | None -> true) tm.tm_params)

(** val const_val : gdecl -> sx option **)

let const_val g =
  match g.gl_init with
  | XNum z0 ->
    if ety_eqb g.gl_t TyInt
    then Some (XNum z0)
    else Some (XCast (g.gl_t, (XNum z0)))
  | XChr z0 -> Some (XChr z0)
  | XNumT (t, z0) -> Some (XNumT (t, z0))
  | XBool b -> Some (XBool b)
  | _ -> None

(** val fn_mentions : string -> fn -> bool **)

let fn_mentions x h =
  hits x (app (flat_map item_names h.fn_body) (arg_names h.fn_ret))

(** val reach_fns : fn list -> fn -> fn list **)

let reach_fns fs h =
  flat_map (fun g ->
    match find_fn fs g with
    | Some h' -> h' :: []
    | None -> [])
    (reach_set fs (Stdlib.Int.succ (length fs)) (h.fn_name :: []))

(** val uses_glob : fn list -> string -> fn -> bool **)

let uses_glob fs x h =
  (||) (fn_mentions x h) (existsb (fn_mentions x) (reach_fns fs h))

(** val writes_glob : fn list -> string -> fn -> bool **)

let writes_glob fs x h =
  (||) (existsb (writes x) h.fn_body)
    (existsb (fun h' -> existsb (writes x) h'.fn_body) (reach_fns fs h))

(** val gl_used : fn list -> gdecl list -> fn -> (gdecl * bool) list **)

let gl_used fs gm h =
  flat_map (fun g ->
    if uses_glob fs g.gl_name h
    then (g, (writes_glob fs g.gl_name h)) :: []
    else []) gm

(** val gl_byref : gdecl -> bool **)

let gl_byref g =
  (<=) (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
    0)))) g.gl_spell

(** val gl_args : fn list -> gdecl list -> string -> arg list **)

let gl_args fs gm c =
  match find_fn fs c with
  | Some h ->
    (match h.fn_kind with
     | FRoot -> []
     | _ ->
       map (fun gw ->
         if (||) (snd gw) (gl_byref (fst gw))
         then AName (fst gw).gl_name
         else AExp (XVar (fst gw).gl_name)) (gl_used fs gm h))
  | None -> []

(** val gl_param : (gdecl * bool) -> param **)

let gl_param gw =
  let g = fst gw in
  ((fun fO fS n -> if n=0 then fO () else fS (n-1))
     (fun _ ->
     if snd gw then PRef (g.gl_t, g.gl_name) else PVal (g.gl_t, g.gl_name))
     (fun n0 ->
     (fun fO fS n -> if n=0 then fO () else fS (n-1))
       (fun _ ->
       if snd gw then PRef (g.gl_t, g.gl_name) else PVal (g.gl_t, g.gl_name))
       (fun n1 ->
       (fun fO fS n -> if n=0 then fO () else fS (n-1))
         (fun _ ->
         if snd gw then PRef (g.gl_t, g.gl_name) else PVal (g.gl_t, g.gl_name))
         (fun n2 ->
         (fun fO fS n -> if n=0 then fO () else fS (n-1))
           (fun _ ->
           if snd gw
           then PRef (g.gl_t, g.gl_name)
           else PVal (g.gl_t, g.gl_name))
           (fun n3 ->
           (fun fO fS n -> if n=0 then fO () else fS (n-1))
             (fun _ -> PBuf (g.gl_t, g.gl_name))
             (fun n4 ->
             (fun fO fS n -> if n=0 then fO () else fS (n-1))
               (fun _ ->
               match g.gl_t with
               | TyStruct s -> PStruct (s, g.gl_name)
               | x ->
                 if snd gw then PRef (x, g.gl_name) else PVal (x, g.gl_name))
               (fun _ ->
               if snd gw
               then PRef (g.gl_t, g.gl_name)
               else PVal (g.gl_t, g.gl_name))
               n4)
             n3)
           n2)
         n1)
       n0)
     g.gl_spell)

(** val rd : ety -> string -> item list **)

let rd t x =
  (IVar (t, x, (zero_of t))) :: ((IRead x) :: [])

(** val fill_buf : sdecl list -> ety -> string -> string -> item list **)

let fill_buf ss t o pfx =
  let op = (^) pfx "$op" in
  let k = (^) pfx "$k" in
  let elems =
    match t with
    | TyInt -> (t, ((^) pfx "$v")) :: []
    | TyStruct s ->
      (match find_struct ss s with
       | Some d ->
         flat_map (fun fd ->
           match fd with
           | FScalar (ft, f, _) -> (ft, ((^) pfx ((^) "$" f))) :: []
           | _ -> []) d.sd_fields
       | None -> [])
    | _ -> (t, ((^) pfx "$v")) :: []
  in
  (IWhile ((XBool true),
  (app (rd TyInt op) ((IIf ((XEq ((XVar op), (XNum Zbig.zero))),
    (IBreak :: []), [])) :: ((IIf ((XEq ((XVar op), (XNum Zbig.one))),
    (app (flat_map (fun p -> rd (fst p) (snd p)) elems) ((IPush (o,
      (map (fun p -> XVar (snd p)) elems))) :: [])), [])) :: ((IIf ((XEq
    ((XVar op), (XNum ((fun p -> Zbig.shift_left p 1) Zbig.one)))),
    (app (rd TyInt k) ((IIf ((XAnd ((XGe ((XVar k), (XNum Zbig.zero))),
      (XLtSize ((XVar k), o)))), ((ITrunc (o, (XVar k))) :: []), [])) :: [])),
    [])) :: ((IIf ((XEq ((XVar op), (XNum
    ((fun p -> Zbig.succ (Zbig.shift_left p 1)) Zbig.one)))), ((IClear
    o) :: []), [])) :: []))))))) :: []

(** val gl_start : sdecl list -> gdecl -> item list **)

let gl_start ss g =
  let x = g.gl_name in
  ((fun fO fS n -> if n=0 then fO () else fS (n-1))
     (fun _ -> rd g.gl_t x)
     (fun n0 ->
     (fun fO fS n -> if n=0 then fO () else fS (n-1))
       (fun _ -> rd g.gl_t x)
       (fun n1 ->
       (fun fO fS n -> if n=0 then fO () else fS (n-1))
         (fun _ -> rd g.gl_t x)
         (fun n2 ->
         (fun fO fS n -> if n=0 then fO () else fS (n-1))
           (fun _ -> rd g.gl_t x)
           (fun n3 ->
           (fun fO fS n -> if n=0 then fO () else fS (n-1))
             (fun _ -> (IBuf (g.gl_t,
             x)) :: (fill_buf ss g.gl_t x x))
             (fun n4 ->
             (fun fO fS n -> if n=0 then fO () else fS (n-1))
               (fun _ ->
               match g.gl_t with
               | TyStruct s ->
                 (ILocal (s, x,
                   [])) :: (match find_struct ss s with
                            | Some d ->
                              flat_map (fun fd ->
                                match fd with
                                | FScalar (ft, f, _) ->
                                  app (rd ft ((^) x ((^) "$" f))) ((ISet
                                    (((^) x ((^) "." f)), (XVar
                                    ((^) x ((^) "$" f))))) :: [])
                                | FBuf (ft, f) ->
                                  fill_buf ss ft ((^) x ((^) "." f))
                                    ((^) x ((^) "$" f))
                                | FBase _ -> []
                                | _ -> IFail :: []) d.sd_fields
                            | None -> IFail :: [])
               | x0 -> rd x0 x)
               (fun _ -> rd g.gl_t x)
               n4)
             n3)
           n2)
         n1)
       n0)
     g.gl_spell)

(** val plain_elem : sdecl list -> ety -> bool **)

let plain_elem ss = function
| TyStruct s ->
  (match find_struct ss s with
   | Some d ->
     forallb (fun fd -> match fd with
                        | FScalar (_, _, _) -> true
                        | _ -> false) d.sd_fields
   | None -> false)
| _ -> true

(** val gl_kind_ok : sdecl list -> gdecl -> bool **)

let gl_kind_ok ss g =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ ->
    if g.gl_const
    then (match const_val g with
          | Some _ -> is_scalar g.gl_t
          | None -> false)
    else is_scalar g.gl_t)
    (fun n0 ->
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ ->
      if g.gl_const
      then (match const_val g with
            | Some _ -> is_scalar g.gl_t
            | None -> false)
      else is_scalar g.gl_t)
      (fun n1 ->
      (fun fO fS n -> if n=0 then fO () else fS (n-1))
        (fun _ ->
        if g.gl_const
        then (match const_val g with
              | Some _ -> is_scalar g.gl_t
              | None -> false)
        else is_scalar g.gl_t)
        (fun n2 ->
        (fun fO fS n -> if n=0 then fO () else fS (n-1))
          (fun _ ->
          if g.gl_const
          then (match const_val g with
                | Some _ -> is_scalar g.gl_t
                | None -> false)
          else is_scalar g.gl_t)
          (fun n3 ->
          (fun fO fS n -> if n=0 then fO () else fS (n-1))
            (fun _ ->
            (&&) (negb g.gl_const) (plain_elem ss g.gl_t))
            (fun n4 ->
            (fun fO fS n -> if n=0 then fO () else fS (n-1))
              (fun _ ->
              match g.gl_t with
              | TyStruct s ->
                (&&) (negb g.gl_const)
                  (match find_struct ss s with
                   | Some d ->
                     (&&)
                       ((&&)
                         (match d.sd_ctor with
                          | Some c ->
                            (match c.fn_params with
                             | [] -> quiet_body c.fn_body
                             | _ :: _ -> false)
                          | None -> true)
                         (match d.sd_dtor with
                          | Some b -> quiet_body b
                          | None -> true))
                       (forallb (fun fd ->
                         match fd with
                         | FScalar (_, _, _) -> true
                         | FBuf (t, _) -> plain_elem ss t
                         | FBase _ -> true
                         | _ -> false) d.sd_fields)
                   | None -> false)
              | _ -> false)
              (fun _ ->
              if g.gl_const
              then (match const_val g with
                    | Some _ -> is_scalar g.gl_t
                    | None -> false)
              else is_scalar g.gl_t)
              n4)
            n3)
          n2)
        n1)
      n0)
    g.gl_spell

(** val mq_item : item -> item **)

let mq_item it = match it with
| ICall (st, c, d, a) ->
  (match c with
   | CFree _ -> it
   | CMeth (s, r, m) ->
     ICall (st, (CMeth (s, r, m)), d, ((AName ((^) s ((^) "::" m))) :: a)))
| _ -> it

(** val mq : fn -> fn **)

let mq h =
  mfn (fun t -> t) (fun x -> XVar x) (fun n0 -> n0) (fun g -> g)
    (fun x x0 x1 -> XCall (x, x0, x1)) (fun _ a -> a) (fun e -> e) mq_item h

(** val meth_fns : sdecl list -> fn list **)

let meth_fns ss =
  flat_map (fun d ->
    map (fun m -> { fn_name = ((^) d.sd_name ((^) "::" m.fn_name)); fn_kind =
      m.fn_kind; fn_params = m.fn_params; fn_body = m.fn_body; fn_ret =
      m.fn_ret }) d.sd_methods) ss

(** val glob_fn :
    sdecl list -> fn list -> gdecl list -> (string * sx) list -> string -> fn
    -> fn **)

let glob_fn ss fq gm consts qname h =
  let used =
    gl_used fq gm (match find_fn fq qname with
                   | Some h' -> h'
                   | None -> h)
  in
  let fv = fun x -> match assoc consts x with
                    | Some v -> v
                    | None -> XVar x in
  let fca = fun c args ->
    match c with
    | CFree g -> app args (gl_args fq gm g)
    | CMeth (s, _, m) -> app args (gl_args fq gm ((^) s ((^) "::" m)))
  in
  let fxc = fun site g args -> XCall (site, g,
    (app args
      (map (fun a ->
        match a with
        | AExp e -> e
        | AName y -> XVar y
        | ANull -> XNull) (gl_args fq gm g))))
  in
  let h1 =
    mfn (fun t -> t) fv (fun n0 -> n0) (fun g -> g) fxc fca (fun e -> e)
      (fun i -> i) h
  in
  (match h.fn_kind with
   | FRoot ->
     { fn_name = h.fn_name; fn_kind = h.fn_kind; fn_params = h.fn_params;
       fn_body =
       (app (flat_map (fun gw -> gl_start ss (fst gw)) used) h1.fn_body);
       fn_ret = h1.fn_ret }
   | _ ->
     { fn_name = h.fn_name; fn_kind = h.fn_kind; fn_params =
       (app h1.fn_params (map gl_param used)); fn_body = h1.fn_body; fn_ret =
       h1.fn_ret })

(** val const_fn : (string * sx) list -> fn -> fn **)

let const_fn consts h =
  mfn (fun t -> t) (fun x ->
    match assoc consts x with
    | Some v -> v
    | None -> XVar x) (fun n0 -> n0) (fun g -> g) (fun x x0 x1 -> XCall (x,
    x0, x1)) (fun _ a -> a) (fun e -> e) (fun i -> i) h

(** val marks_item : bool -> item -> string list **)

let rec marks_item edits it =
  let ml =
    let rec ml = function
    | [] -> []
    | x :: r -> app (marks_item edits x) (ml r)
    in ml
  in
  let mh =
    let rec mh = function
    | [] -> []
    | p :: r -> let (_, b) = p in app (ml b) (mh r)
    in mh
  in
  (match it with
   | IIf (_, t, f) -> app (ml t) (ml f)
   | IFor (_, _, _, b) -> ml b
   | IWhile (_, b) -> ml b
   | IReadOr (_, b) -> ml b
   | IGuard (_, b) -> ml b
   | IForEach (_, o, _, hs, dflt) ->
     app
       (if (&&) edits
             (existsb (fun h ->
               (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
                 "#" (snd (fst h))) hs)
        then o :: []
        else []) (app (mh hs) (match dflt with
                               | Some b -> ml b
                               | None -> []))
   | IRecMark (o, _, _) -> if edits then [] else o :: []
   | _ -> [])

(** val sd_has : sx -> bool **)

let rec sd_has = function
| XLt (a, b) -> (||) (sd_has a) (sd_has b)
| XLe (a, b) -> (||) (sd_has a) (sd_has b)
| XGt (a, b) -> (||) (sd_has a) (sd_has b)
| XGe (a, b) -> (||) (sd_has a) (sd_has b)
| XEq (a, b) -> (||) (sd_has a) (sd_has b)
| XNe (a, b) -> (||) (sd_has a) (sd_has b)
| XAnd (a, b) -> (||) (sd_has a) (sd_has b)
| XNot a -> sd_has a
| XLtSize (a, _) -> sd_has a
| XIndex (_, a) -> sd_has a
| XArith (_, a, b) -> (||) (sd_has a) (sd_has b)
| XIndexF (_, a, _) -> sd_has a
| XDiv (_, a, b) -> (||) (sd_has a) (sd_has b)
| XFits (_, a, b) -> (||) (sd_has a) (sd_has b)
| XLtSizeof (a, _) -> sd_has a
| XOr (a, b) -> (||) (sd_has a) (sd_has b)
| XCall (_, _, args) -> existsb sd_has args
| XGet a -> sd_has a
| XCast (_, a) -> sd_has a
| XBit (_, a, b) -> (||) (sd_has a) (sd_has b)
| XUn (_, a) -> sd_has a
| XSDeref _ -> true
| XPAt (_, _, a) -> sd_has a
| _ -> false

(** val sd_always : sx -> string list option **)

let rec sd_always e =
  let two = fun a b ->
    match sd_always a with
    | Some x ->
      (match sd_always b with
       | Some y -> Some (app x y)
       | None -> None)
    | None -> None
  in
  (match e with
   | XLt (a, b) -> two a b
   | XLe (a, b) -> two a b
   | XGt (a, b) -> two a b
   | XGe (a, b) -> two a b
   | XEq (a, b) -> two a b
   | XNe (a, b) -> two a b
   | XAnd (a, b) -> if sd_has b then None else sd_always a
   | XNot a -> sd_always a
   | XLtSize (a, _) -> sd_always a
   | XIndex (_, a) -> sd_always a
   | XArith (_, a, b) -> two a b
   | XIndexF (_, a, _) -> sd_always a
   | XDiv (_, a, b) -> two a b
   | XFits (_, a, b) -> two a b
   | XLtSizeof (a, _) -> sd_always a
   | XOr (a, b) -> if sd_has b then None else sd_always a
   | XCall (_, _, args) ->
     fold_right (fun a acc ->
       match sd_always a with
       | Some x -> (match acc with
                    | Some y -> Some (app x y)
                    | None -> None)
       | None -> None) (Some []) args
   | XGet a -> sd_always a
   | XCast (_, a) -> sd_always a
   | XBit (_, a, b) -> two a b
   | XUn (_, a) -> sd_always a
   | XSDeref s -> Some (s :: [])
   | XPAt (_, _, a) -> sd_always a
   | _ -> Some [])

type pctx = { pc_pools : (string * (ety * bool)) list;
              pc_idx : (string * (string * string)) list;
              pc_safe : (string * (string * string)) list }

(** val slot_of : pctx -> string -> sx -> string option **)

let slot_of c o = function
| XVar x ->
  (match assoc c.pc_idx x with
   | Some p0 -> let (o', p) = p0 in if (=) o o' then Some p else None
   | None -> None)
| _ -> None

(** val sp_map : pctx -> sx -> sx **)

let sp_map c e = match e with
| XSDeref s ->
  (match assoc c.pc_safe s with
   | Some p0 -> let (_, p) = p0 in XDeref p
   | None -> e)
| XAlive s ->
  (match assoc c.pc_safe s with
   | Some _ -> XVar ((^) s "$v")
   | None -> e)
| XPAt (tr, o, i) ->
  (match assoc c.pc_pools o with
   | Some p ->
     let (_, tr') = p in
     if eqb tr tr'
     then (match slot_of c o i with
           | Some p0 -> XDeref p0
           | None -> XIndex (o, i))
     else e
   | None -> e)
| _ -> e

(** val sp_x : pctx -> sx -> sx **)

let sp_x c =
  mx (fun t -> t) (fun x -> XVar x) (fun n0 -> n0) (fun g -> g)
    (fun x x0 x1 -> XCall (x, x0, x1)) (sp_map c)

(** val sp_chk : pctx -> sx -> (item list * sx) option **)

let sp_chk c e =
  match sd_always e with
  | Some ss ->
    Some ((map (fun s -> ICheck (XVar ((^) s "$v"))) ss), (sp_x c e))
  | None -> None

(** val sp_chks : pctx -> sx list -> (item list * sx list) option **)

let sp_chks c es =
  match all_some (map (sp_chk c) es) with
  | Some l -> Some ((flat_map fst l), (map snd l))
  | None -> None

(** val sp_inval : pctx -> string -> sx -> item list **)

let sp_inval c o j =
  flat_map (fun so ->
    if (=) (fst (snd so)) o
    then (IIf ((XEq ((XVar ((^) (fst so) "$k")), j)), ((ISet
           (((^) (fst so) "$v"), (XBool false))) :: []), [])) :: []
    else []) c.pc_safe

(** val sets_idx : pctx -> item -> bool **)

let sets_idx c it =
  let isx = fun x ->
    match assoc c.pc_idx x with
    | Some _ -> true
    | None -> false
  in
  (match it with
   | ISet (x, _) -> isx x
   | IRead x -> isx x
   | IArith (_, x, _, _) -> isx x
   | ICall (_, _, d, args) ->
     (||) (match d with
           | DSet x -> isx x
           | _ -> false)
       (existsb (fun a -> match a with
                          | AName x -> isx x
                          | _ -> false) args)
   | IDivCk (_, x, _, _) -> isx x
   | _ -> false)

(** val dsp : int -> pctx -> int -> item list -> (item list * int) option **)

let rec dsp fuel c n0 b =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> None)
    (fun fu ->
    match b with
    | [] -> Some ([], n0)
    | y :: rest ->
      let cont = fun pre c' n' ->
        match dsp fu c' n' rest with
        | Some p -> let (r, n2) = p in Some ((app pre r), n2)
        | None -> None
      in
      let tracked = fun o ->
        match assoc c.pc_pools o with
        | Some p -> let (_, b0) = p in b0
        | None -> false
      in
      let one0 = fun e mk0 ->
        match sp_chk c e with
        | Some p -> let (ck, e') = p in cont (app ck (mk0 e')) c n0
        | None -> None
      in
      let two = fun e1 e2 mk0 ->
        match sp_chks c (e1 :: (e2 :: [])) with
        | Some p ->
          let (ck, l) = p in
          (match l with
           | [] -> None
           | a' :: l0 ->
             (match l0 with
              | [] -> None
              | b' :: l1 ->
                (match l1 with
                 | [] -> cont (app ck (mk0 a' b')) c n0
                 | _ :: _ -> None)))
        | None -> None
      in
      let addpool = fun o t tr -> { pc_pools = ((o, (t, tr)) :: c.pc_pools);
        pc_idx = c.pc_idx; pc_safe = c.pc_safe }
      in
      if sets_idx c y
      then None
      else (match y with
            | IScope _ -> cont (y :: []) c n0
            | IScratch _ -> cont (y :: []) c n0
            | IBuf (_, _) -> cont (y :: []) c n0
            | IVar (t, x, e) -> one0 e (fun e' -> (IVar (t, x, e')) :: [])
            | ISet (x, e) -> one0 e (fun e' -> (ISet (x, e')) :: [])
            | IRead _ -> cont (y :: []) c n0
            | IArith (_, _, _, _) -> cont (y :: []) c n0
            | IPtrNull (_, _) -> cont (y :: []) c n0
            | IPtrMake (_, _, _, _) -> cont (y :: []) c n0
            | IPush (_, _) -> cont (y :: []) c n0
            | IPtrAddr (_, _, _, _) -> cont (y :: []) c n0
            | IPtrCopy (_, _, _) -> cont (y :: []) c n0
            | IPtrSet (_, _, _) -> cont (y :: []) c n0
            | IPtrSetNull (_, _) -> cont (y :: []) c n0
            | IStore (q, e) -> one0 e (fun e' -> (IStore (q, e')) :: [])
            | IWrite (o, i, e) ->
              two i e (fun i' e' -> (IWrite (o, i', e')) :: [])
            | ITrunc (_, _) -> cont (y :: []) c n0
            | IClear _ -> cont (y :: []) c n0
            | IIf (c0, t, f) ->
              (match sp_chk c c0 with
               | Some p ->
                 let (ck, c') = p in
                 (match dsp fu c n0 t with
                  | Some p0 ->
                    let (t', n1) = p0 in
                    (match dsp fu c n1 f with
                     | Some p1 ->
                       let (f', n2) = p1 in
                       cont (app ck ((IIf (c', t', f')) :: [])) c n2
                     | None -> None)
                  | None -> None)
               | None -> None)
            | IFor (k, m, post, bb) ->
              if sd_has m
              then None
              else (match dsp fu c n0 bb with
                    | Some p ->
                      let (bb', n1) = p in
                      cont ((IFor (k, (sp_x c m), post, bb')) :: []) c n1
                    | None -> None)
            | IWhile (c0, bb) ->
              if sd_has c0
              then None
              else (match dsp fu c n0 bb with
                    | Some p ->
                      let (bb', n1) = p in
                      cont ((IWhile ((sp_x c c0), bb')) :: []) c n1
                    | None -> None)
            | IArrowSet (_, _, _) -> cont (y :: []) c n0
            | IWriteF (_, _, _, _) -> cont (y :: []) c n0
            | IPtrField (_, _, _, _) -> cont (y :: []) c n0
            | IPtrAddrF (_, _, _, _, _) -> cont (y :: []) c n0
            | ILocal (_, _, _) -> cont (y :: []) c n0
            | ICall (site, c0, d, args) ->
              if existsb (fun a ->
                   match a with
                   | AName x -> tracked x
                   | _ -> false) args
              then None
              else let ha =
                     let rec ha = function
                     | [] -> Some ([], [])
                     | a :: r ->
                       (match a with
                        | AExp e ->
                          (match sp_chk c e with
                           | Some p ->
                             let (ck, e') = p in
                             (match ha r with
                              | Some p0 ->
                                let (ck2, r') = p0 in
                                Some ((app ck ck2), ((AExp e') :: r'))
                              | None -> None)
                           | None -> None)
                        | _ ->
                          (match ha r with
                           | Some p ->
                             let (ck2, r') = p in Some (ck2, (a :: r'))
                           | None -> None))
                     in ha
                   in
                   (match ha args with
                    | Some p ->
                      let (ck, args') = p in
                      cont (app ck ((ICall (site, c0, d, args')) :: [])) c n0
                    | None -> None)
            | IFail -> cont (y :: []) c n0
            | IDivCk (_, _, _, _) -> cont (y :: []) c n0
            | ILit (_, _) -> cont (y :: []) c n0
            | IArr (_, _, _, _) -> cont (y :: []) c n0
            | IPtrLoad (_, _, _, _) -> cont (y :: []) c n0
            | IReadOr (_, _) -> cont (y :: []) c n0
            | IGuard (_, _) -> cont (y :: []) c n0
            | IBreak -> cont (y :: []) c n0
            | IContinue -> cont (y :: []) c n0
            | IIsland (_, _, _) -> cont (y :: []) c n0
            | IRec (_, _, _, _, _, _) -> cont (y :: []) c n0
            | IRecur (_, _, _) -> cont (y :: []) c n0
            | IRet a ->
              (match a with
               | AExp e -> one0 e (fun e' -> (IRet (AExp e')) :: [])
               | AName _ -> cont (y :: []) c n0
               | ANull -> cont (y :: []) c n0)
            | IObjCopy (_, _, _) -> cont (y :: []) c n0
            | IObjSet (_, _, _) -> cont (y :: []) c n0
            | IPool (t, o) -> cont (y :: []) (addpool o t false) n0
            | IPoolMake (t, p, o, es) ->
              if tracked o
              then None
              else (match sp_chks c es with
                    | Some p0 ->
                      let (ck, es') = p0 in
                      cont (app ck ((IPoolMake (t, p, o, es')) :: [])) c n0
                    | None -> None)
            | IFree (o, a) ->
              if tracked o
              then let j = (^) "$zg" (string_of_nat n0) in
                   let slot =
                     match a with
                     | AExp e ->
                       (match e with
                        | XNum _ -> None
                        | XChr _ -> None
                        | XVar x ->
                          (match slot_of c o (XVar x) with
                           | Some p -> Some ((XVar x), p)
                           | None -> None)
                        | _ -> None)
                     | AName q -> Some ((XIdxOf (o, q)), q)
                     | ANull -> None
                   in
                   (match slot with
                    | Some p0 ->
                      let (v, p) = p0 in
                      (match assoc c.pc_pools o with
                       | Some p1 ->
                         let (t, _) = p1 in
                         cont ((IVar (TyU64, j, v)) :: ((IFree (o, (AExp
                           (XVar j)))) :: ((IStore (p,
                           (zero_of t))) :: (sp_inval c o (XVar j))))) c
                           (Stdlib.Int.succ n0)
                       | None -> None)
                    | None -> None)
              else (match a with
                    | AExp e ->
                      one0 e (fun e' -> (IFree (o, (AExp e'))) :: [])
                    | AName _ -> cont (y :: []) c n0
                    | ANull -> cont (y :: []) c n0)
            | IRecBuf (_, _) -> cont (y :: []) c n0
            | IRecPush (_, _, _, _) -> cont (y :: []) c n0
            | IForEach (site, o, ks, hs, dflt) ->
              let hand =
                let rec hand n1 = function
                | [] -> Some ([], n1)
                | p :: r ->
                  let (p0, bb) = p in
                  let (k, rb) = p0 in
                  (match dsp fu c n1 bb with
                   | Some p1 ->
                     let (bb', n2) = p1 in
                     (match hand n2 r with
                      | Some p2 ->
                        let (r', n3) = p2 in Some ((((k, rb), bb') :: r'), n3)
                      | None -> None)
                   | None -> None)
                in hand
              in
              (match hand n0 hs with
               | Some p ->
                 let (hs', n1) = p in
                 (match dflt with
                  | Some bb ->
                    (match dsp fu c n1 bb with
                     | Some p0 ->
                       let (bb', n2) = p0 in
                       cont ((IForEach (site, o, ks, hs', (Some bb'))) :: [])
                         c n2
                     | None -> None)
                  | None ->
                    cont ((IForEach (site, o, ks, hs', None)) :: []) c n1)
               | None -> None)
            | ITextView (_, _, _) -> cont (y :: []) c n0
            | IHRet -> cont (y :: []) c n0
            | IRange (_, _, _, _, _) -> cont (y :: []) c n0
            | IMove (_, _, _) -> cont (y :: []) c n0
            | IAlias (_, _, _, _) -> cont (y :: []) c n0
            | ILam (_, _, _, _, _, _) -> cont (y :: []) c n0
            | IClos (_, _, _) -> cont (y :: []) c n0
            | IFnPtr (_, _, _, _, _, _) -> cont (y :: []) c n0
            | IFnSet (_, _) -> cont (y :: []) c n0
            | IRecEdit (_, _, _, _) -> cont (y :: []) c n0
            | IRecMark (_, _, _) -> cont (y :: []) c n0
            | IRecTrunc (_, _, _) -> cont (y :: []) c n0
            | IRecClear (_, _) -> cont (y :: []) c n0
            | IPoolT (t, o) ->
              if is_scalar t
              then cont ((IPool (t, o)) :: []) (addpool o t true) n0
              else None
            | IPoolIdx (t, x, o, es) ->
              (match sp_chks c es with
               | Some p ->
                 let (ck, es') = p in
                 let p0 = (^) x "$p" in
                 cont
                   (app ck ((IPoolMake (t, p0, o, es')) :: ((IVar (TyU64, x,
                     (XIdxOf (o, p0)))) :: (sp_inval c o (XVar x)))))
                   { pc_pools = c.pc_pools; pc_idx = ((x, (o,
                   p0)) :: c.pc_idx); pc_safe = c.pc_safe } n0
               | None -> None)
            | ISafe (t, s, o, i) ->
              (match assoc c.pc_pools o with
               | Some p0 ->
                 let (t', b0) = p0 in
                 if b0
                 then (match slot_of c o i with
                       | Some p ->
                         if ety_eqb t t'
                         then cont ((IVar (TyU64, ((^) s "$k"), i)) :: ((IVar
                                (TyBool, ((^) s "$v"), (XBool true))) :: []))
                                { pc_pools = c.pc_pools; pc_idx = c.pc_idx;
                                pc_safe = ((s, (o, p)) :: c.pc_safe) } n0
                         else None
                       | None -> None)
                 else None
               | None -> None)
            | ISafeStore (s, e) ->
              (match assoc c.pc_safe s with
               | Some p0 ->
                 let (_, p) = p0 in
                 one0 e (fun e' -> (ICheck (XVar ((^) s "$v"))) :: ((IStore
                   (p, e')) :: []))
               | None -> None)
            | IPWrite (tr, o, i, e) ->
              (match assoc c.pc_pools o with
               | Some p ->
                 let (_, tr') = p in
                 if eqb tr tr'
                 then (match slot_of c o i with
                       | Some p0 -> one0 e (fun e' -> (IStore (p0, e')) :: [])
                       | None ->
                         two i e (fun i' e' -> (IWrite (o, i', e')) :: []))
                 else None
               | None -> None)
            | ICheck _ -> cont (y :: []) c n0
            | IPtrLocal (_, _, _) -> cont (y :: []) c n0
            | IRecReadAt (_, _, _, _, _, _) -> cont (y :: []) c n0))
    fuel

(** val ds_fn :
    sdecl list -> fn list -> string list -> (string * (fkind * ety list))
    list -> string list -> string -> (string * (string * arg list)) list ->
    fn -> (fn * fn list) option **)

let ds_fn _ fs addr fsigs gmut owner lamps h =
  let ret_item =
    match h.fn_kind with
    | FRoot -> []
    | FBool -> []
    | FVoid -> []
    | FVal _ ->
      (match h.fn_ret with
       | AExp e -> (IRet (AExp e)) :: []
       | _ -> [])
    | _ -> []
  in
  let body = app h.fn_body ret_item in
  let ogl = existsb (fun x -> uses_glob fs x h) gmut in
  let pf =
    flat_map (fun p ->
      match p with
      | PVal (_, _) -> []
      | PRef (_, _) -> []
      | PPtr (_, _) -> []
      | PBuf (_, _) -> []
      | PStruct (_, _) -> []
      | PObjV (_, _) -> []
      | PFn (rk, pts, x) -> (x, (rk, pts)) :: []
      | PPool (_, _) -> []) h.fn_params
  in
  let ps' =
    map (fun p -> match p with
                  | PFn (_, _, x) -> PVal (TyInt, x)
                  | _ -> p) h.fn_params
  in
  let dl0 =
    app lamps
      (map (fun xs -> ((fst xs), ((sig_name (fst (snd xs)) (snd (snd xs))),
        ((AExp (XVar (fst xs))) :: [])))) pf)
  in
  let dp0 =
    map (fun xs -> ((fst xs), ((fst (snd xs)),
      (csig fs addr (fst (snd xs)) (snd (snd xs)))))) pf
  in
  (match match dsb fs addr fsigs owner ps' (Stdlib.Int.succ (max_site body))
                 gmut ogl (Stdlib.Int.succ
                 (add
                   (mul (Stdlib.Int.succ (Stdlib.Int.succ 0)) (bsize body))
                   (Stdlib.Int.succ (Stdlib.Int.succ 0)))) dl0 dp0 [] 0 body with
         | Some p ->
           let (p0, _) = p in
           let (b0, lifted) = p0 in
           let pp =
             flat_map (fun p1 ->
               match p1 with
               | PVal (_, _) -> []
               | PRef (_, _) -> []
               | PPtr (_, _) -> []
               | PBuf (_, _) -> []
               | PStruct (_, _) -> []
               | PObjV (_, _) -> []
               | PFn (_, _, _) -> []
               | PPool (t, x) -> (x, (t, false)) :: []) ps'
           in
           (match dsp (Stdlib.Int.succ (bsize b0)) { pc_pools = pp; pc_idx =
                    []; pc_safe = [] } 0 b0 with
            | Some p1 -> let (b1, _) = p1 in Some ((b1, lifted), 0)
            | None -> None)
         | None -> None with
   | Some p ->
     let (p0, _) = p in
     let (b', lifted) = p0 in
     (match ret_item with
      | [] ->
        Some ({ fn_name = h.fn_name; fn_kind = h.fn_kind; fn_params = ps';
          fn_body = b'; fn_ret = h.fn_ret }, lifted)
      | _ :: _ ->
        (match rev b' with
         | [] -> None
         | i :: r ->
           (match i with
            | IRet a ->
              (match a with
               | AExp e ->
                 Some ({ fn_name = h.fn_name; fn_kind = h.fn_kind;
                   fn_params = ps'; fn_body = (rev r); fn_ret = (AExp e) },
                   lifted)
               | _ -> None)
            | _ -> None)))
   | None -> None)

(** val ds_factory :
    sdecl list -> fn list -> string list -> (string * (fkind * ety list))
    list -> string list -> fn -> fn list option **)

let ds_factory _ fs addr fsigs gmut h =
  match h.fn_kind with
  | FClos ->
    (match h.fn_body with
     | [] -> None
     | i :: l ->
       (match i with
        | ILam (_, dflt, caps, ps, rk, lb) ->
          (match l with
           | [] ->
             let name = (^) h.fn_name "$l" in
             let allps =
               app ps
                 (map (fun cb0 ->
                   match fst cb0 with
                   | PVal (t, v) ->
                     if lam_mut dflt then PRef (t, v) else PVal (t, v)
                   | x -> x) caps)
             in
             (match dsb fs addr fsigs name allps (Stdlib.Int.succ
                      (max_site lb)) gmut false (Stdlib.Int.succ
                      (add
                        (mul (Stdlib.Int.succ (Stdlib.Int.succ 0)) (bsize lb))
                        (Stdlib.Int.succ (Stdlib.Int.succ 0)))) [] [] [] 0 lb with
              | Some p ->
                let (p0, _) = p in
                let (b', lifted) = p0 in
                (match rk with
                 | FVoid ->
                   Some ({ fn_name = name; fn_kind = rk; fn_params = allps;
                     fn_body = b'; fn_ret = ANull } :: lifted)
                 | FVal _ ->
                   (match rev b' with
                    | [] -> None
                    | i0 :: r ->
                      (match i0 with
                       | IRet a ->
                         (match a with
                          | AExp e ->
                            Some ({ fn_name = name; fn_kind = rk; fn_params =
                              allps; fn_body = (rev r); fn_ret = (AExp
                              e) } :: lifted)
                          | _ -> None)
                       | _ -> None))
                 | _ -> None)
              | None -> None)
           | _ :: _ -> None)
        | _ -> None))
  | _ -> Some []

(** val is_factory : fn -> bool **)

let is_factory h =
  match h.fn_kind with
  | FClos -> true
  | _ -> false

(** val ds_field : fn list -> string list -> fdecl -> fdecl option **)

let ds_field fs addr fd = match fd with
| FFn (rk, pts, f, g) ->
  (match str_index g (csig fs addr rk pts) with
   | Some k -> Some (FScalar (TyInt, f, (XNum (Z.of_nat k))))
   | None -> None)
| _ -> Some fd

(** val ds_struct :
    sdecl list -> fn list -> string list -> (string * (fkind * ety list))
    list -> string list -> sdecl -> (sdecl * fn list) option **)

let ds_struct ss fs addr fsigs gmut d =
  let s = d.sd_name in
  let one0 = fun h ->
    ds_fn ss fs addr fsigs gmut ((^) s ((^) "." h.fn_name)) [] h
  in
  (match all_some (map one0 d.sd_methods) with
   | Some ms ->
     (match match d.sd_ctor with
            | Some c ->
              option_map (fun r -> ((Some (fst r)), (snd r))) (one0 c)
            | None -> Some (None, []) with
      | Some p ->
        let (c, lc) = p in
        (match match d.sd_dtor with
               | Some b ->
                 option_map (fun r -> ((Some (fst r).fn_body), (snd r)))
                   (one0 (dtor_fn b))
               | None -> Some (None, []) with
         | Some p0 ->
           let (dt, ld) = p0 in
           (match all_some (map (ds_field fs addr) d.sd_fields) with
            | Some fds ->
              Some ({ sd_name = s; sd_fields = fds; sd_ctor = c; sd_dtor =
                dt; sd_methods = (map fst ms) },
                (app (flat_map snd ms) (app lc ld)))
            | None -> None)
         | None -> None)
      | None -> None)
   | None -> None)

(** val fp_addr : item -> string list **)

let rec fp_addr it =
  let al =
    let rec al = function
    | [] -> []
    | x :: r -> app (fp_addr x) (al r)
    in al
  in
  let ah =
    let rec ah = function
    | [] -> []
    | p :: r -> let (_, b) = p in app (al b) (ah r)
    in ah
  in
  (match it with
   | IIf (_, t, f) -> app (al t) (al f)
   | IFor (_, _, _, b) -> al b
   | IWhile (_, b) -> al b
   | IReadOr (_, b) -> al b
   | IGuard (_, b) -> al b
   | IForEach (_, _, _, hs, dflt) ->
     app (ah hs) (match dflt with
                  | Some b -> al b
                  | None -> [])
   | IRange (_, _, _, _, b) -> al b
   | ILam (_, _, _, _, _, b) -> al b
   | IFnPtr (_, _, _, _, cands, i) -> app cands (fp_names i)
   | IFnSet (_, i) -> fp_names i
   | IRecEdit (_, _, _, hs) -> ah hs
   | _ -> [])

(** val amp_names : string list -> string list **)

let amp_names l =
  flat_map (fun x ->
    if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
         "&" x
    then (substring (Stdlib.Int.succ 0) (sub (length0 x) (Stdlib.Int.succ 0))
           x) :: []
    else []) l

(** val fn_addr : fn -> string list **)

let fn_addr h =
  app (flat_map fp_addr h.fn_body)
    (amp_names (app (flat_map item_names h.fn_body) (arg_names h.fn_ret)))

(** val pvals : fn -> ety list **)

let pvals h =
  flat_map (fun p -> match p with
                     | PVal (t, _) -> t :: []
                     | _ -> []) h.fn_params

(** val amp_x : fn list -> string list -> string -> sx **)

let amp_x fs addr x =
  if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
       "&" x
  then let g =
         substring (Stdlib.Int.succ 0) (sub (length0 x) (Stdlib.Int.succ 0)) x
       in
       (match find_fn fs g with
        | Some h ->
          (match str_index g (csig fs addr h.fn_kind (pvals h)) with
           | Some k -> XNum (Z.of_nat k)
           | None -> XVar x)
        | None -> XVar x)
  else XVar x

(** val amp_fn : fn list -> string list -> fn -> fn **)

let amp_fn fs addr h =
  mfn (fun t -> t) (amp_x fs addr) (fun n0 -> n0) (fun g -> g)
    (fun x x0 x1 -> XCall (x, x0, x1)) (fun _ a -> a) (fun e -> e) (fun i ->
    i) h

(** val mk_disp : fn list -> string list -> fkind -> ety list -> fn **)

let mk_disp fs addr rk pts =
  let cs = csig fs addr rk pts in
  let kpts = combine (seq 0 (length pts)) pts in
  let ps =
    map (fun kt -> PVal ((snd kt), ((^) "$p" (string_of_nat (fst kt))))) kpts
  in
  let pargs =
    map (fun kt -> AExp (XVar ((^) "$p" (string_of_nat (fst kt))))) kpts
  in
  let dst = match rk with
            | FVal _ -> DSet "$zr"
            | _ -> DNone in
  let chain =
    fold_right (fun kc acc -> (IIf ((XEq ((XVar "$tag"), (XNum
      (Z.of_nat (fst kc))))), ((ICall ((fst kc), (CFree (snd kc)), dst,
      pargs)) :: []), acc)) :: []) [] (combine (seq 0 (length cs)) cs)
  in
  let body =
    match rk with
    | FVal t -> (IVar (t, "$zr", (zero_of t))) :: chain
    | _ -> chain
  in
  let ret = match rk with
            | FVal _ -> AExp (XVar "$zr")
            | _ -> ANull in
  { fn_name = (sig_name rk pts); fn_kind = rk; fn_params =
  (app ps ((PVal (TyInt, "$tag")) :: [])); fn_body = body; fn_ret = ret }

(** val fp_addrs : sdecl list -> fn list -> string list **)

let fp_addrs ss fs0 =
  dedup
    (filter (fun g ->
      match find_fn fs0 g with
      | Some _ -> true
      | None -> false)
      (app
        (flat_map fn_addr
          (app fs0
            (app (meth_fns ss)
              (flat_map (fun d ->
                app (match d.sd_ctor with
                     | Some c -> c :: []
                     | None -> [])
                  (match d.sd_dtor with
                   | Some b -> (dtor_fn b) :: []
                   | None -> [])) ss))))
        (flat_map (fun d ->
          flat_map (fun fd ->
            match fd with
            | FFn (_, _, _, g) -> g :: []
            | _ -> []) d.sd_fields) ss)))

(** val fp_fields : sdecl list -> (string * (fkind * ety list)) list **)

let fp_fields ss =
  flat_map (fun d ->
    flat_map (fun fd ->
      match fd with
      | FFn (rk, pts, f, _) -> (f, (rk, pts)) :: []
      | _ -> []) d.sd_fields) ss

(** val dedup_sig : (fkind * ety list) list -> (fkind * ety list) list **)

let rec dedup_sig = function
| [] -> []
| x :: r ->
  if existsb (fun y ->
       (=) (sig_name (fst x) (snd x)) (sig_name (fst y) (snd y))) r
  then dedup_sig r
  else x :: (dedup_sig r)

(** val is_recat : sx -> string option **)

let is_recat = function
| XCall (_, g, args) ->
  (match args with
   | [] -> None
   | s :: l ->
     (match s with
      | XVar o ->
        (match l with
         | [] -> if (=) g "$recat" then Some o else None
         | _ :: _ -> None)
      | _ -> None))
| _ -> None

(** val recat_scan : int -> string -> string -> item list -> bool **)

let rec recat_scan fuel x o b =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> false)
    (fun fu ->
    let sub0 = fun bb -> recat_scan fu x o bb in
    let hsub = fun hs -> forallb (fun h -> sub0 (snd h)) hs in
    let clean = fun e ->
      negb (existsb (fun n0 -> (||) ((=) n0 x) ((=) n0 o)) (sx_names e))
    in
    forallb (fun it ->
      match it with
      | IVar (_, y, e) ->
        (match is_recat e with
         | Some _ -> negb ((=) y x)
         | None ->
           negb
             (existsb (fun n0 -> (||) ((=) n0 x) ((=) n0 o)) (item_names it)))
      | IIf (c, t, f) -> (&&) ((&&) (clean c) (sub0 t)) (sub0 f)
      | IFor (_, n0, _, bb) -> (&&) (clean n0) (sub0 bb)
      | IWhile (c, bb) -> (&&) (clean c) (sub0 bb)
      | IRecPush (_, _, _, es) -> forallb clean es
      | IForEach (_, _, _, hs, dflt) ->
        (&&) (hsub hs) (match dflt with
                        | Some bb -> sub0 bb
                        | None -> true)
      | IRecEdit (_, _, _, hs) -> hsub hs
      | IRecMark (_, _, _) -> true
      | IRecTrunc (o', _, _) -> negb ((=) o o')
      | IRecClear (o', _) -> negb ((=) o o')
      | IRecReadAt (_, o', x', _, hs, dflt) ->
        (&&) ((&&) ((||) (negb ((=) x x')) ((=) o o')) (hsub hs))
          (match dflt with
           | Some bb -> sub0 bb
           | None -> true)
      | _ ->
        negb (existsb (fun n0 -> (||) ((=) n0 x) ((=) n0 o)) (item_names it)))
      b)
    fuel

(** val recat_ok : int -> item list -> bool **)

let rec recat_ok fuel b =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> false)
    (fun fu ->
    let sub0 = recat_ok fu in
    let none = fun e ->
      negb (existsb (fun n0 -> (=) n0 "$recat") (sx_names e))
    in
    (match b with
     | [] -> true
     | it :: r ->
       (match it with
        | IVar (t, x, e) ->
          (match is_recat e with
           | Some o ->
             (match t with
              | TyU64 ->
                (match r with
                 | [] -> false
                 | i :: r' ->
                   (match i with
                    | IRecPush (o', _, _, _) ->
                      (&&)
                        ((&&) ((=) o o')
                          (recat_scan (Stdlib.Int.succ (bsize r')) x o r'))
                        (sub0 r)
                    | _ -> false))
              | _ -> false)
           | None -> (&&) (none e) (sub0 r))
        | IIf (c, t, f) ->
          (&&) ((&&) ((&&) (none c) (sub0 t)) (sub0 f)) (sub0 r)
        | IFor (_, n0, _, bb) -> (&&) ((&&) (none n0) (sub0 bb)) (sub0 r)
        | IWhile (c, bb) -> (&&) ((&&) (none c) (sub0 bb)) (sub0 r)
        | IForEach (_, _, _, hs, dflt) ->
          (&&)
            ((&&) (forallb (fun h -> sub0 (snd h)) hs)
              (match dflt with
               | Some bb -> sub0 bb
               | None -> true)) (sub0 r)
        | IRecEdit (_, _, _, hs) ->
          (&&) (forallb (fun h -> sub0 (snd h)) hs) (sub0 r)
        | IRecReadAt (_, _, _, _, hs, dflt) ->
          (&&)
            ((&&) (forallb (fun h -> sub0 (snd h)) hs)
              (match dflt with
               | Some bb -> sub0 bb
               | None -> true)) (sub0 r)
        | _ ->
          (&&) (negb (existsb (fun n0 -> (=) n0 "$recat") (item_names it)))
            (sub0 r))))
    fuel

(** val rd_expand : item -> item **)

let rd_expand it = match it with
| IVar (t, x, e) ->
  (match is_recat e with
   | Some o -> IVar (t, x, (XSize o))
   | None -> it)
| IRecReadAt (site, o, ofs, ks, hs, dflt) ->
  let guard = fun bb -> (IIf ((XEq ((XCast (TyU64, (XVar ((^) o "$j")))),
    (XVar ofs))), bb, [])) :: []
  in
  IForEach (site, o, ks,
  (map (fun h -> (((fst (fst h)), (snd (fst h))), (guard (snd h)))) hs),
  (option_map guard dflt))
| _ -> it

(** val rd_fn : fn -> fn option **)

let rd_fn h =
  if recat_ok (Stdlib.Int.succ (bsize h.fn_body)) h.fn_body
  then Some
         (mfn (fun t -> t) (fun x -> XVar x) (fun n0 -> n0) (fun g -> g)
           (fun x x0 x1 -> XCall (x, x0, x1)) (fun _ a -> a) (fun e -> e)
           rd_expand h)
  else None

(** val rd_struct : sdecl -> sdecl option **)

let rd_struct d =
  match all_some (map rd_fn d.sd_methods) with
  | Some ms ->
    (match match d.sd_ctor with
           | Some c -> option_map (fun x -> Some x) (rd_fn c)
           | None -> Some None with
     | Some c ->
       (match match d.sd_dtor with
              | Some b ->
                option_map (fun h -> Some h.fn_body) (rd_fn (dtor_fn b))
              | None -> Some None with
        | Some dt ->
          Some { sd_name = d.sd_name; sd_fields = d.sd_fields; sd_ctor = c;
            sd_dtor = dt; sd_methods = ms }
        | None -> None)
     | None -> None)
  | None -> None

(** val rd_file : file -> file option **)

let rd_file f =
  match all_some (map rd_fn f.fl_fns) with
  | Some fs ->
    (match all_some (map rd_struct f.fl_structs) with
     | Some ss ->
       Some { fl_structs = ss; fl_fns = fs; fl_tmpls = f.fl_tmpls;
         fl_globals = f.fl_globals; fl_stmpls = f.fl_stmpls }
     | None -> None)
  | None -> None

(** val desugar_file0 : file -> file option **)

let desugar_file0 f =
  match if forallb (stmpl_ok f.fl_structs) f.fl_stmpls
        then all_some
               (flat_map (fun st -> map (sinst st) st.stm_insts) f.fl_stmpls)
        else None with
  | Some sinsts ->
    (match inherit_structs (app sinsts f.fl_structs) [] with
     | Some ss ->
       if (&&) (nodup_str (map (fun s -> s.sd_name) ss))
            (forallb (tmpl_ok ss) f.fl_tmpls)
       then (match all_some
                     (flat_map (fun tm ->
                       map (instantiate f.fl_fns tm) tm.tm_insts) f.fl_tmpls) with
             | Some insts0 ->
               let insts = map fst insts0 in
               let lamt = map (fun p -> ((fst p).fn_name, (snd p))) insts0 in
               let fs0 = app f.fl_fns insts in
               let addr = fp_addrs ss fs0 in
               let fsigs = fp_fields ss in
               let sigs =
                 dedup_sig
                   (flat_map (fun g ->
                     match find_fn fs0 g with
                     | Some h ->
                       if fp_target_ok fs0 h.fn_kind (pvals h) g
                       then (h.fn_kind, (pvals h)) :: []
                       else []
                     | None -> []) addr)
               in
               let fs1 = map (amp_fn fs0 addr) fs0 in
               let ss0 =
                 map (fun d -> { sd_name = d.sd_name; sd_fields =
                   d.sd_fields; sd_ctor =
                   (option_map (amp_fn fs0 addr) d.sd_ctor); sd_dtor =
                   (option_map (fun b ->
                     (amp_fn fs0 addr (dtor_fn b)).fn_body) d.sd_dtor);
                   sd_methods = (map (amp_fn fs0 addr) d.sd_methods) }) ss
               in
               let disps =
                 map (fun sg -> mk_disp fs0 addr (fst sg) (snd sg)) sigs
               in
               let gl = f.fl_globals in
               let gm = filter (fun g -> negb g.gl_const) gl in
               let gmut = map (fun g -> g.gl_name) gm in
               let consts =
                 flat_map (fun g ->
                   if g.gl_const
                   then (match const_val g with
                         | Some v -> (g.gl_name, v) :: []
                         | None -> [])
                   else []) gl
               in
               (match all_some
                        (map (fun h ->
                          ds_fn ss0 fs1 addr fsigs gmut h.fn_name
                            (match assoc lamt h.fn_name with
                             | Some l -> l
                             | None -> []) h)
                          (filter (fun h -> negb (is_factory h)) fs1)) with
                | Some fl ->
                  (match all_some
                           (map (ds_factory ss0 fs1 addr fsigs gmut) fs1) with
                   | Some facs ->
                     (match all_some
                              (map (ds_struct ss0 fs1 addr fsigs gmut) ss0) with
                      | Some sl ->
                        let fs3 =
                          app (map fst fl)
                            (app (flat_map snd fl)
                              (app (concat facs)
                                (app (flat_map snd sl) disps)))
                        in
                        let ss' = map fst sl in
                        let fq = map mq (app fs3 (meth_fns ss')) in
                        if (&&)
                             ((&&)
                               ((&&)
                                 ((&&)
                                   ((&&)
                                     (nodup_str (map (fun g -> g.gl_name) gl))
                                     (forallb (fun e ->
                                       lam_inst_ok fs3 (fst e) (snd e)) lamt))
                                   (forallb (fun a ->
                                     forallb (fun b ->
                                       (||) (negb ((=) (fst a) (fst b)))
                                         ((=)
                                           (sig_name (fst (snd a))
                                             (snd (snd a)))
                                           (sig_name (fst (snd b))
                                             (snd (snd b))))) fsigs) fsigs))
                                 (forallb (gl_kind_ok ss') gl))
                               (forallb (fun g ->
                                 match find_fn fs3 g.gl_name with
                                 | Some _ -> false
                                 | None ->
                                   (match find_struct ss0 g.gl_name with
                                    | Some _ -> false
                                    | None -> true)) gl))
                             (forallb (fun h ->
                               forallb (fun g ->
                                 negb
                                   (existsb ((=) g.gl_name) (own_names ss0 h)))
                                 gl)
                               (app fs3
                                 (flat_map (fun s -> s.sd_methods) ss')))
                        then Some { fl_structs =
                               (map (fun d -> { sd_name = d.sd_name;
                                 sd_fields = d.sd_fields; sd_ctor =
                                 (option_map (const_fn consts) d.sd_ctor);
                                 sd_dtor =
                                 (option_map (fun b ->
                                   (const_fn consts (dtor_fn b)).fn_body)
                                   d.sd_dtor); sd_methods =
                                 (map (fun m ->
                                   glob_fn ss' fq gm consts
                                     ((^) d.sd_name ((^) "::" m.fn_name))
                                     (const_fn consts m)) d.sd_methods) })
                                 ss'); fl_fns =
                               (map (fun h ->
                                 glob_fn ss' fq gm consts h.fn_name
                                   (const_fn consts h)) fs3); fl_tmpls = [];
                               fl_globals = []; fl_stmpls = [] }
                        else None
                      | None -> None)
                   | None -> None)
                | None -> None)
             | None -> None)
       else None
     | None -> None)
  | None -> None

(** val desugar_file : file -> file option **)

let desugar_file f =
  match rd_file f with
  | Some f1 -> desugar_file0 f1
  | None -> None

(** val nodup_nat : int list -> bool **)

let rec nodup_nat = function
| [] -> true
| x :: r -> (&&) (negb (existsb ((=) x) r)) (nodup_nat r)

(** val call_sites : item -> int list **)

let rec call_sites it =
  let nl0 =
    let rec nl0 = function
    | [] -> []
    | x :: r -> app (call_sites x) (nl0 r)
    in nl0
  in
  let nh =
    let rec nh = function
    | [] -> []
    | p :: r -> let (_, b) = p in app (nl0 b) (nh r)
    in nh
  in
  (match it with
   | IIf (c, t, f) -> app (sx_sites c) (app (nl0 t) (nl0 f))
   | IFor (_, n0, _, b) -> app (sx_sites n0) (nl0 b)
   | IWhile (c, b) -> app (sx_sites c) (nl0 b)
   | IGuard (c, b) -> app (sx_sites c) (nl0 b)
   | IForEach (_, _, _, hs, dflt) ->
     app (nh hs) (match dflt with
                  | Some b -> nl0 b
                  | None -> [])
   | IRecEdit (_, _, _, hs) -> nh hs
   | _ -> item_sites it)

(** val fe_sites : item -> int list **)

let rec fe_sites it =
  let nl0 =
    let rec nl0 = function
    | [] -> []
    | x :: r -> app (fe_sites x) (nl0 r)
    in nl0
  in
  (match it with
   | IIf (_, t, f) -> app (nl0 t) (nl0 f)
   | IFor (_, _, _, b) -> nl0 b
   | IWhile (_, b) -> nl0 b
   | IForEach (site, _, _, _, _) -> site :: []
   | IRecEdit (site, _, _, _) -> site :: []
   | _ -> [])

(** val fn_sites_ok : fn -> bool **)

let fn_sites_ok h =
  (&&)
    (nodup_nat
      (app (flat_map call_sites h.fn_body)
        (match h.fn_ret with
         | AExp e -> sx_sites e
         | _ -> []))) (nodup_nat (flat_map fe_sites h.fn_body))

(** val sites_ok : file -> bool **)

let sites_ok f =
  (&&) (forallb fn_sites_ok f.fl_fns)
    (forallb (fun d ->
      (&&)
        ((&&) (forallb fn_sites_ok d.sd_methods)
          (match d.sd_ctor with
           | Some c -> fn_sites_ok c
           | None -> true))
        (match d.sd_dtor with
         | Some b -> fn_sites_ok (dtor_fn b)
         | None -> true)) f.fl_structs)

(** val names_closed : file -> fn -> bool **)

let names_closed f rt =
  let n0 = names f rt in
  let k = kinds_list [] (root_body f rt) in
  forallb (fun x ->
    (||)
      ((||) (is_self (XVar x))
        (match nk_of k x with
         | NText (_, _) -> true
         | _ -> false))
      (existsb (fun m ->
        (||)
          ((||) ((=) m x)
            ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
              ((^) x ".") m))
          ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
            ((^) x "->") m)) n0)) (flat_map item_names (root_body f rt))

(** val check_file : file -> bool **)

let check_file f =
  match desugar_file f with
  | Some f' ->
    (&&) ((&&) (sites_ok f') (check_file0 f'))
      (forallb (fun rt ->
        match rt.fn_kind with
        | FRoot -> names_closed f' rt
        | _ -> true) f'.fl_fns)
  | None -> false

(** val owner_kind : env -> string -> kind option **)

let owner_kind g o =
  match lookup_tag g o with
  | Some t -> (match t with
               | TOwn (k, _) -> Some k
               | _ -> None)
  | None -> None

(** val buf_ety : env -> string -> ety **)

let buf_ety g o =
  match lookup_tag g o with
  | Some t0 -> (match t0 with
                | TOwn (_, t) -> t
                | _ -> TyInt)
  | None -> TyInt

(** val cinit_struct :
    int -> sdecl list -> string -> sx list -> string * sx list **)

let rec cinit_struct fuel ss s es =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> ("", es))
    (fun fu ->
    match find_struct ss s with
    | Some d ->
      let go =
        let rec go l es0 =
          match l with
          | [] -> ([], es0)
          | f :: r ->
            (match f with
             | FScalar (_, _, _) ->
               (match es0 with
                | [] -> let (ts, es2) = go r [] in (("" :: ts), es2)
                | e :: es1 ->
                  let (ts, es2) = go r es1 in (((pc e) :: ts), es2))
             | FPtr (_, _) ->
               (match es0 with
                | [] -> let (ts, es2) = go r [] in (("" :: ts), es2)
                | e :: es1 ->
                  let (ts, es2) = go r es1 in (((pc e) :: ts), es2))
             | FBuf (_, _) -> go r es0
             | FStruct (s', _) ->
               let (t, es1) = cinit_struct fu ss s' es0 in
               let (ts, es2) = go r es1 in ((t :: ts), es2)
             | FLink (_, _, _, _, _) ->
               (match es0 with
                | [] -> let (ts, es2) = go r [] in (("" :: ts), es2)
                | e :: es1 ->
                  let (ts, es2) = go r es1 in (((pc e) :: ts), es2))
             | FText (_, _) ->
               (match es0 with
                | [] -> let (ts, es2) = go r [] in (("" :: ts), es2)
                | e :: es1 ->
                  let (ts, es2) = go r es1 in (((pc e) :: ts), es2))
             | FArrF (_, _, _) ->
               (match es0 with
                | [] -> let (ts, es2) = go r [] in (("" :: ts), es2)
                | e :: es1 ->
                  let (ts, es2) = go r es1 in (((pc e) :: ts), es2))
             | FFn (_, _, _, _) ->
               (match es0 with
                | [] -> let (ts, es2) = go r [] in (("" :: ts), es2)
                | e :: es1 ->
                  let (ts, es2) = go r es1 in (((pc e) :: ts), es2))
             | FBase _ ->
               (match es0 with
                | [] -> let (ts, es2) = go r [] in (("" :: ts), es2)
                | e :: es1 ->
                  let (ts, es2) = go r es1 in (((pc e) :: ts), es2)))
        in go
      in
      let (parts, rest) = go d.sd_fields es in
      (((^) s ((^) "{" ((^) (sepj parts) "}"))), rest)
    | None -> ("", es))
    fuel

(** val cinit_text : sdecl list -> ety -> sx list -> string **)

let cinit_text ss t es =
  match t with
  | TyStruct s -> fst (cinit_struct (sfuel ss) ss s es)
  | _ -> (match es with
          | [] -> ""
          | e :: _ -> pc e)

(** val cmake_args : sdecl list -> ety -> sx list -> string **)

let cmake_args ss t es =
  match t with
  | TyStruct s ->
    if has_links ss t
    then (match find_struct ss s with
          | Some d ->
            let go =
              let rec go l es0 =
                match l with
                | [] -> []
                | f :: r ->
                  (match f with
                   | FScalar (_, _, _) ->
                     (match es0 with
                      | [] -> go r []
                      | e :: es1 ->
                        if is_self e then go r es1 else (pc e) :: (go r es1))
                   | FPtr (_, _) ->
                     (match es0 with
                      | [] -> go r []
                      | e :: es1 ->
                        if is_self e then go r es1 else (pc e) :: (go r es1))
                   | FBuf (_, _) -> go r es0
                   | FStruct (s', _) ->
                     let (tx, es1) = cinit_struct (sfuel ss) ss s' es0 in
                     tx :: (go r es1)
                   | FLink (_, _, _, _, _) ->
                     (match es0 with
                      | [] -> go r []
                      | e :: es1 ->
                        if is_self e then go r es1 else (pc e) :: (go r es1))
                   | FText (_, _) ->
                     (match es0 with
                      | [] -> go r []
                      | e :: es1 ->
                        if is_self e then go r es1 else (pc e) :: (go r es1))
                   | FArrF (_, _, _) ->
                     (match es0 with
                      | [] -> go r []
                      | e :: es1 ->
                        if is_self e then go r es1 else (pc e) :: (go r es1))
                   | FFn (_, _, _, _) ->
                     (match es0 with
                      | [] -> go r []
                      | e :: es1 ->
                        if is_self e then go r es1 else (pc e) :: (go r es1))
                   | FBase _ ->
                     (match es0 with
                      | [] -> go r []
                      | e :: es1 ->
                        if is_self e then go r es1 else (pc e) :: (go r es1)))
              in go
            in
            sepj (go d.sd_fields es)
          | None -> "")
    else cinit_text ss t es
  | _ -> cinit_text ss t es

(** val carg : arg -> string **)

let carg = function
| AExp e -> pc e
| AName x -> nm x
| ANull -> "nullptr"

(** val cparam : param -> string **)

let cparam = function
| PVal (t, x) -> (^) (cty t) ((^) " " x)
| PRef (t, x) -> (^) (cty t) ((^) "& " x)
| PPtr (t, x) -> (^) (cty t) ((^) "* " x)
| PBuf (t, x) -> (^) "topstack::GrowBuf<" ((^) (cty t) ((^) ">& " x))
| PStruct (s, x) -> (^) s ((^) "& " x)
| PObjV (s, x) -> (^) s ((^) " " x)
| PFn (rk, pts, x) ->
  (^) (match rk with
       | FVal t -> cty t
       | _ -> "void") ((^) " (*" ((^) x ((^) ")(" ((^) (sep cty pts) ")"))))
| PPool (t, x) -> (^) "topstack::SlotPool<" ((^) (cty t) ((^) ">& " x))

(** val cret : fkind -> string **)

let cret = function
| FBool -> "bool"
| FVal t -> cty t
| FPtrT t -> (^) (cty t) "*"
| FObj s -> s
| FClos -> "auto"
| _ -> "void"

(** val fp_text : fpinit -> string **)

let fp_text = function
| FPName g -> (^) "&" g
| FPCond (c, g1, g2) -> (^) (pc c) ((^) " ? &" ((^) g1 ((^) " : &" g2)))

(** val call_text : callee -> arg list -> string **)

let call_text c args =
  (^)
    (match c with
     | CFree g -> nm g
     | CMeth (_, r, m) -> if (=) r "this" then m else (^) (nm r) ((^) "." m))
    ((^) "(" ((^) (sep carg args) ")"))

(** val arr_tags : sdecl list -> string -> string -> env **)

let arr_tags ss k rb =
  match find_struct ss k with
  | Some d ->
    flat_map (fun fd ->
      match fd with
      | FArrF (t, _, f) -> ((dot rb f), (TText t)) :: []
      | _ -> []) d.sd_fields
  | None -> []

(** val pi_cpp :
    sdecl list -> string -> env -> string list -> item -> (env -> string list
    -> string) -> string **)

let rec pi_cpp ss rs g scr it rest =
  let pl =
    let rec pl g0 scr0 = function
    | [] -> ""
    | x :: r -> pi_cpp ss rs g0 scr0 x (fun g' scr' -> pl g' scr' r)
    in pl
  in
  (match it with
   | IScope o ->
     (^) "topstack::Scope "
       ((^) o
         ((^) ";" ((^) nl (rest ((o, (TOwn (KRegion, TyInt))) :: g) scr))))
   | IScratch o ->
     (^) "topstack::Scratch "
       ((^) o
         ((^) ";"
           ((^) nl (rest ((o, (TOwn (KRegion, TyInt))) :: g) (o :: scr)))))
   | IBuf (t, o) ->
     (^) "topstack::GrowBuf<"
       ((^) (cty t)
         ((^) "> "
           ((^) o
             ((^) ";" ((^) nl (rest ((o, (TOwn (KBuffer, t))) :: g) scr))))))
   | IVar (t, x, e) ->
     (^) (cty t)
       ((^) " "
         ((^) x
           ((^)
             (match e with
              | XVar u -> if (=) u "$uninit" then "" else (^) " = " (pc e)
              | _ -> (^) " = " (pc e)) ((^) ";" ((^) nl (rest g scr))))))
   | ISet (x, e) ->
     (^) (nm x) ((^) " = " ((^) (pc e) ((^) ";" ((^) nl (rest g scr)))))
   | IRead x ->
     (^) "if (!(std::cin >> "
       ((^) (nm x) ((^) ")) " ((^) rs ((^) nl (rest g scr)))))
   | IArith (op, x, a, b) ->
     (^) "if (__builtin_"
       ((^) (aop_name op)
         ((^) "_overflow("
           ((^) (pc a)
             ((^) ", "
               ((^) (pc b)
                 ((^) ", &"
                   ((^) (nm x) ((^) ")) " ((^) rs ((^) nl (rest g scr)))))))))))
   | IPtrNull (t, p) ->
     (^) (cty t) ((^) "* " ((^) p ((^) " = nullptr;" ((^) nl (rest g scr)))))
   | IPtrMake (t, p, o, es) ->
     let v = cmake_args ss t es in
     let alloc =
       match owner_kind g o with
       | Some k ->
         (match k with
          | KRegion ->
            if existsb ((=) o) scr
            then (^) o ((^) ".make<" ((^) (cty t) ((^) ">(" ((^) v ")"))))
            else (^) "topstack::make<" ((^) (cty t) ((^) ">(" ((^) v ")")))
          | KBuffer -> (^) (nm o) ((^) ".push(" ((^) v ")")))
       | None ->
         if existsb ((=) o) scr
         then (^) o ((^) ".make<" ((^) (cty t) ((^) ">(" ((^) v ")"))))
         else (^) "topstack::make<" ((^) (cty t) ((^) ">(" ((^) v ")")))
     in
     (^) (cty t)
       ((^) "* "
         ((^) p
           ((^) " = "
             ((^) alloc
               ((^) ";"
                 ((^) nl
                   ((^) "if (!"
                     ((^) p ((^) ") " ((^) rs ((^) nl (rest g scr))))))))))))
   | IPush (o, es) ->
     (^) "if (!"
       ((^) (nm o)
         ((^) ".push("
           ((^) (cmake_args ss (buf_ety g o) es)
             ((^) ")) " ((^) rs ((^) nl (rest g scr)))))))
   | IPtrAddr (t, p, o, i) ->
     (^) (cty t)
       ((^) "* "
         ((^) p
           ((^) " = &"
             ((^) (nm o)
               ((^) "[" ((^) (pc i) ((^) "];" ((^) nl (rest g scr)))))))))
   | IPtrCopy (t, p, q) ->
     (^) (cty t)
       ((^) "* "
         ((^) p ((^) " = " ((^) (nm q) ((^) ";" ((^) nl (rest g scr)))))))
   | IPtrSet (_, p, q) ->
     (^) (nm p) ((^) " = " ((^) (nm q) ((^) ";" ((^) nl (rest g scr)))))
   | IPtrSetNull (_, p) ->
     (^) (nm p) ((^) " = nullptr;" ((^) nl (rest g scr)))
   | IStore (p, e) ->
     (^) "*"
       ((^) (nm p) ((^) " = " ((^) (pc e) ((^) ";" ((^) nl (rest g scr))))))
   | IWrite (o, i, e) ->
     (^)
       (match lookup_tag g o with
        | Some t ->
          (match t with
           | TText _ ->
             (^) (nm o)
               ((^) ".set(" ((^) (pc i) ((^) ", " ((^) (pc e) ");"))))
           | _ ->
             (^) (nm o) ((^) "[" ((^) (pc i) ((^) "] = " ((^) (pc e) ";")))))
        | None ->
          (^) (nm o) ((^) "[" ((^) (pc i) ((^) "] = " ((^) (pc e) ";")))))
       ((^) nl (rest g scr))
   | ITrunc (o, n0) ->
     (^) (nm o)
       ((^) ".truncate(" ((^) (pc n0) ((^) ");" ((^) nl (rest g scr)))))
   | IClear o -> (^) (nm o) ((^) ".clear();" ((^) nl (rest g scr)))
   | IIf (c, t, f) ->
     (^) "if ("
       ((^) (pc c)
         ((^) ") {"
           ((^) nl
             ((^) (pl g scr t)
               ((^) "}"
                 ((^)
                   (match f with
                    | [] -> nl
                    | i :: l ->
                      (match l with
                       | [] ->
                         (match i with
                          | IIf (_, _, _) ->
                            (^) " else "
                              (pi_cpp ss rs g scr i (fun _ _ -> ""))
                          | _ ->
                            (^) " else {"
                              ((^) nl ((^) (pl g scr f) ((^) "}" nl))))
                       | _ :: _ ->
                         (^) " else {"
                           ((^) nl ((^) (pl g scr f) ((^) "}" nl)))))
                   (rest g scr)))))))
   | IFor (k, n0, post, body0) ->
     let hd0 = fun s0 ->
       (^) "for (int "
         ((^) k
           ((^) " = "
             ((^) s0
               ((^) "; "
                 ((^) k
                   ((^) " < "
                     ((^) (pc n0)
                       ((^) "; "
                         ((^) (if post then (^) k "++" else (^) "++" k)
                           ((^) ") {" nl))))))))))
     in
     (match body0 with
      | [] ->
        (^) (hd0 "0") ((^) (pl g scr body0) ((^) "}" ((^) nl (rest g scr))))
      | i :: body ->
        (match i with
         | IIf (c, t, f) ->
           (match c with
            | XLt (a, b) ->
              (match a with
               | XVar k' ->
                 (match b with
                  | XNum s0 ->
                    (match t with
                     | [] ->
                       (^) (hd0 "0")
                         ((^) (pl g scr body0)
                           ((^) "}" ((^) nl (rest g scr))))
                     | i0 :: l ->
                       (match i0 with
                        | IContinue ->
                          (match l with
                           | [] ->
                             (^) (hd0 "0")
                               ((^) (pl g scr body0)
                                 ((^) "}" ((^) nl (rest g scr))))
                           | i1 :: l0 ->
                             (match i1 with
                              | IContinue ->
                                (match l0 with
                                 | [] ->
                                   (match f with
                                    | [] ->
                                      if (&&) ((=) k k') (Z.leb Zbig.one s0)
                                      then (^) (hd0 (string_of_Z s0))
                                             ((^) (pl g scr body)
                                               ((^) "}" ((^) nl (rest g scr))))
                                      else (^) (hd0 "0")
                                             ((^) (pl g scr body0)
                                               ((^) "}" ((^) nl (rest g scr))))
                                    | _ :: _ ->
                                      (^) (hd0 "0")
                                        ((^) (pl g scr body0)
                                          ((^) "}" ((^) nl (rest g scr)))))
                                 | _ :: _ ->
                                   (^) (hd0 "0")
                                     ((^) (pl g scr body0)
                                       ((^) "}" ((^) nl (rest g scr)))))
                              | _ ->
                                (^) (hd0 "0")
                                  ((^) (pl g scr body0)
                                    ((^) "}" ((^) nl (rest g scr))))))
                        | _ ->
                          (^) (hd0 "0")
                            ((^) (pl g scr body0)
                              ((^) "}" ((^) nl (rest g scr))))))
                  | _ ->
                    (^) (hd0 "0")
                      ((^) (pl g scr body0) ((^) "}" ((^) nl (rest g scr)))))
               | _ ->
                 (^) (hd0 "0")
                   ((^) (pl g scr body0) ((^) "}" ((^) nl (rest g scr)))))
            | _ ->
              (^) (hd0 "0")
                ((^) (pl g scr body0) ((^) "}" ((^) nl (rest g scr)))))
         | _ ->
           (^) (hd0 "0")
             ((^) (pl g scr body0) ((^) "}" ((^) nl (rest g scr))))))
   | IWhile (c, body) ->
     (^) "while ("
       ((^) (pc c)
         ((^) ") {"
           ((^) nl ((^) (pl g scr body) ((^) "}" ((^) nl (rest g scr)))))))
   | IArrowSet (p, f, e) ->
     (^) (nm p)
       ((^) "->"
         ((^) f ((^) " = " ((^) (pc e) ((^) ";" ((^) nl (rest g scr)))))))
   | IWriteF (o, i, f, e) ->
     (^) (nm o)
       ((^) "["
         ((^) (pc i)
           ((^) "]."
             ((^) f ((^) " = " ((^) (pc e) ((^) ";" ((^) nl (rest g scr)))))))))
   | IPtrField (t, q, p, f) ->
     (^) (cty t)
       ((^) "* "
         ((^) q
           ((^) " = &"
             ((^) (nm p) ((^) "->" ((^) f ((^) ";" ((^) nl (rest g scr)))))))))
   | IPtrAddrF (t, q, o, i, f) ->
     (^) (cty t)
       ((^) "* "
         ((^) q
           ((^) " = &"
             ((^) (nm o)
               ((^) "["
                 ((^) (pc i)
                   ((^) "]." ((^) f ((^) ";" ((^) nl (rest g scr)))))))))))
   | ILocal (s, x, args) ->
     (^) s
       ((^) " "
         ((^) x
           ((^)
             (match args with
              | [] -> ""
              | _ :: _ ->
                if agg_ok ss s
                then (^) "{" ((^) (sep carg args) "}")
                else (^) "(" ((^) (sep carg args) ")"))
             ((^) ";" ((^) nl (rest (app (struct_tags ss false s x) g) scr))))))
   | ICall (_, c, d, args) ->
     let ct = call_text c args in
     (^)
       (match d with
        | DBool -> (^) "if (!" ((^) ct ((^) ") " rs))
        | DNone -> (^) ct ";"
        | DVar (t, x) ->
          (^) (cty t) ((^) " " ((^) x ((^) " = " ((^) ct ";"))))
        | DAuto x -> (^) "auto " ((^) x ((^) " = " ((^) ct ";")))
        | DSet x -> (^) (nm x) ((^) " = " ((^) ct ";"))
        | DPtr (t, p) ->
          (^) (cty t) ((^) "* " ((^) p ((^) " = " ((^) ct ";"))))
        | DPtrSet (_, p) -> (^) (nm p) ((^) " = " ((^) ct ";"))
        | DObj (st, x) -> (^) st ((^) " " ((^) x ((^) " = " ((^) ct ";"))))
        | DObjSet (_, x) -> (^) (nm x) ((^) " = " ((^) ct ";")))
       ((^) nl
         (rest
           (match d with
            | DObj (st, x) -> app (struct_tags ss false st x) g
            | _ -> g) scr))
   | IFail -> (^) rs ((^) nl (rest g scr))
   | IDivCk (m, x, a, b) ->
     (^) "if ("
       ((^) (nm b)
         ((^) " <= 0) "
           ((^) rs
             ((^) nl
               ((^) (nm x)
                 ((^) " = "
                   ((^) (pc (XDiv (m, a, (XVar b))))
                     ((^) ";" ((^) nl (rest g scr))))))))))
   | ILit (x, s) ->
     (^) "const char "
       ((^) x
         ((^) "[] = "
           ((^) quote ((^) s ((^) quote ((^) ";" ((^) nl (rest g scr))))))))
   | IArr (t, x, n0, es) ->
     (^) (cty t)
       ((^) " "
         ((^) x
           ((^) "["
             ((^) (string_of_nat n0)
               ((^) "] = {"
                 ((^) (sep pc es)
                   ((^) "};"
                     ((^) nl (rest ((x, (TOwn (KBuffer, t))) :: g) scr)))))))))
   | IPtrLoad (t, decl, q, src) ->
     (^) (if decl then (^) (cty t) ((^) "* " q) else nm q)
       ((^) " = " ((^) (pc src) ((^) ";" ((^) nl (rest g scr)))))
   | IBreak -> (^) "break;" ((^) nl (rest g scr))
   | IContinue -> (^) "continue;" ((^) nl (rest g scr))
   | IIsland (k, ds, os) ->
     (^) "__ts_island("
       ((^) (string_of_nat k)
         ((^) ");"
           ((^) nl
             ((^)
               (concat_map (fun d ->
                 (^) "int " ((^) d ((^) " = __ts_island_v();" nl))) ds)
               ((^)
                 (concat_map (fun o ->
                   (^) (nm o) ((^) " = __ts_island_v();" nl)) os)
                 (rest g scr))))))
   | IRet a ->
     (^)
       (match a with
        | AExp e -> (^) "return " ((^) (pc e) ";")
        | AName p -> (^) "return " ((^) (nm p) ";")
        | ANull ->
          (match lookup_tag g "$lambda" with
           | Some _ -> "return;"
           | None -> if (=) rs "return false;" then "return true;" else rs))
       ((^) nl (rest g scr))
   | IObjCopy (st, a, b) ->
     (^) st
       ((^) " "
         ((^) a
           ((^) " = "
             ((^) (nm b)
               ((^) ";"
                 ((^) nl (rest (app (struct_tags ss false st a) g) scr)))))))
   | IObjSet (_, a, b) ->
     (^) (nm a) ((^) " = " ((^) (nm b) ((^) ";" ((^) nl (rest g scr)))))
   | IPool (t, o) ->
     (^) "topstack::SlotPool<"
       ((^) (cty t) ((^) "> " ((^) o ((^) ";" ((^) nl (rest g scr))))))
   | IPoolMake (t, p, o, es) ->
     (^) (cty t)
       ((^) "* "
         ((^) p
           ((^) " = "
             ((^) (nm o)
               ((^) ".make("
                 ((^) (cmake_args ss t es)
                   ((^) ");"
                     ((^) nl
                       ((^) "if (!"
                         ((^) p ((^) ") " ((^) rs ((^) nl (rest g scr))))))))))))))
   | IFree (o, a) ->
     (^) (nm o)
       ((^)
         (match a with
          | AExp e -> (^) ".free_index(" ((^) (pc e) ")")
          | AName p -> (^) ".free(" ((^) (nm p) ")")
          | ANull -> "") ((^) ";" ((^) nl (rest g scr))))
   | IRecBuf (o, ks) ->
     (^) "topstack::RecordBuf<"
       ((^) (sep (fun k -> k) ks)
         ((^) "> " ((^) o ((^) ";" ((^) nl (rest g scr))))))
   | IRecPush (o, _, k, es) ->
     (^) (nm o)
       ((^) ".push("
         ((^) k ((^) "{" ((^) (sep pc es) ((^) "});" ((^) nl (rest g scr)))))))
   | IForEach (_, o, _, hs, dflt) ->
     let g' = ("$lambda", TLoop) :: g in
     let ph =
       let rec ph = function
       | [] -> ""
       | p :: r ->
         let (p0, b) = p in
         let (k, rb) = p0 in
         (^) "[&](const "
           ((^) k
             ((^) "& "
               ((^) rb
                 ((^) ") {"
                   ((^) nl
                     ((^) (pl (app (arr_tags ss k rb) g') scr b)
                       ((^) "}," ((^) nl (ph r)))))))))
       in ph
     in
     (^) (nm o)
       ((^) ".for_each(topstack::overload{"
         ((^) nl
           ((^) (ph hs)
             ((^)
               (match dflt with
                | Some b ->
                  (^) "[&](const auto&) {"
                    ((^) nl ((^) (pl g' scr b) ((^) "}," nl)))
                | None -> "") ((^) "});" ((^) nl (rest g scr)))))))
   | IHRet -> (^) "return;" ((^) nl (rest g scr))
   | IRange (t, cref, x, o, b) ->
     (^) "for ("
       ((^)
         (if cref then (^) "const " ((^) (cty t) "& ") else (^) (cty t) " ")
         ((^) x
           ((^) " : "
             ((^) (nm o)
               ((^) ") {"
                 ((^) nl ((^) (pl g scr b) ((^) "}" ((^) nl (rest g scr))))))))))
   | IMove (t, d, s) ->
     (^) "topstack::GrowBuf<"
       ((^) (cty t)
         ((^) "> "
           ((^) d
             ((^) " = std::move("
               ((^) (nm s)
                 ((^) ");"
                   ((^) nl (rest ((d, (TOwn (KBuffer, t))) :: g) scr))))))))
   | IAlias (c, t, x, y) ->
     (^)
       (match t with
        | TyStruct s ->
          ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

             (fun _ ->
             (^) (if c then "const " else "")
               ((^) (cty t)
                 ((^) "& " ((^) x ((^) " = " ((^) (nm y) ((^) ";" nl)))))))
             (fun a s0 ->
             (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
               (fun b b0 b1 b2 b3 b4 b5 b6 ->
               if b
               then if b0
                    then (^) (if c then "const " else "")
                           ((^) (cty t)
                             ((^) "& "
                               ((^) x ((^) " = " ((^) (nm y) ((^) ";" nl))))))
                    else if b1
                         then (^) (if c then "const " else "")
                                ((^) (cty t)
                                  ((^) "& "
                                    ((^) x
                                      ((^) " = " ((^) (nm y) ((^) ";" nl))))))
                         else if b2
                              then (^) (if c then "const " else "")
                                     ((^) (cty t)
                                       ((^) "& "
                                         ((^) x
                                           ((^) " = "
                                             ((^) (nm y) ((^) ";" nl))))))
                              else if b3
                                   then (^) (if c then "const " else "")
                                          ((^) (cty t)
                                            ((^) "& "
                                              ((^) x
                                                ((^) " = "
                                                  ((^) (nm y) ((^) ";" nl))))))
                                   else if b4
                                        then if b5
                                             then if b6
                                                  then (^)
                                                         (if c
                                                          then "const "
                                                          else "")
                                                         ((^) (cty t)
                                                           ((^) "& "
                                                             ((^) x
                                                               ((^) " = "
                                                                 ((^) 
                                                                   (nm y)
                                                                   ((^) ";"
                                                                    nl))))))
                                                  else ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                          (fun _ ->
                                                          (^)
                                                            (if c
                                                             then "const "
                                                             else "")
                                                            ((^) (cty t)
                                                              ((^) "& "
                                                                ((^) x
                                                                  ((^) " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl)))))))
                                                          (fun a0 s1 ->
                                                          (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                            (fun b7 b8 b9 b10 b11 b12 b13 b14 ->
                                                            if b7
                                                            then if b8
                                                                 then 
                                                                   (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                 else 
                                                                   if b9
                                                                   then 
                                                                    if b10
                                                                    then 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    if b11
                                                                    then 
                                                                    if b12
                                                                    then 
                                                                    if b13
                                                                    then 
                                                                    if b14
                                                                    then 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl)))))))
                                                                    (fun a1 s2 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b15 b16 b17 b18 b19 b20 b21 b22 ->
                                                                    if b15
                                                                    then 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    if b16
                                                                    then 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    if b17
                                                                    then 
                                                                    if b18
                                                                    then 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    if b19
                                                                    then 
                                                                    if b20
                                                                    then 
                                                                    if b21
                                                                    then 
                                                                    if b22
                                                                    then 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl)))))))
                                                                    (fun a2 s3 ->
                                                                    (* If this appears, you're using Ascii internals. Please don't *)
 (fun f c ->
  let n = Char.code c in
  let h i = (n land (1 lsl i)) <> 0 in
  f (h 0) (h 1) (h 2) (h 3) (h 4) (h 5) (h 6) (h 7))
                                                                    (fun b23 b24 b25 b26 b27 b28 b29 b30 ->
                                                                    if b23
                                                                    then 
                                                                    if b24
                                                                    then 
                                                                    if b25
                                                                    then 
                                                                    if b26
                                                                    then 
                                                                    if b27
                                                                    then 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    if b28
                                                                    then 
                                                                    if b29
                                                                    then 
                                                                    if b30
                                                                    then 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    ((* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

                                                                    (fun _ ->
                                                                    (^)
                                                                    "auto "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl)))))
                                                                    (fun _ _ ->
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl)))))))
                                                                    s3)
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl)))))))
                                                                    a2)
                                                                    s2)
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl)))))))
                                                                    a1)
                                                                    s1)
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                    else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                                   else 
                                                                    (^)
                                                                    (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                    ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl))))))
                                                            else (^)
                                                                   (if c
                                                                    then 
                                                                    "const "
                                                                    else "")
                                                                   ((^)
                                                                    (cty t)
                                                                    ((^) "& "
                                                                    ((^) x
                                                                    ((^)
                                                                    " = "
                                                                    ((^)
                                                                    (nm y)
                                                                    ((^) ";"
                                                                    nl)))))))
                                                            a0)
                                                          s0)
                                             else (^)
                                                    (if c
                                                     then "const "
                                                     else "")
                                                    ((^) (cty t)
                                                      ((^) "& "
                                                        ((^) x
                                                          ((^) " = "
                                                            ((^) (nm y)
                                                              ((^) ";" nl))))))
                                        else (^) (if c then "const " else "")
                                               ((^) (cty t)
                                                 ((^) "& "
                                                   ((^) x
                                                     ((^) " = "
                                                       ((^) (nm y)
                                                         ((^) ";" nl))))))
               else (^) (if c then "const " else "")
                      ((^) (cty t)
                        ((^) "& "
                          ((^) x ((^) " = " ((^) (nm y) ((^) ";" nl)))))))
               a)
             s)
        | _ ->
          (^) (if c then "const " else "")
            ((^) (cty t)
              ((^) "& " ((^) x ((^) " = " ((^) (nm y) ((^) ";" nl)))))))
       (rest
         (match t with
          | TyStruct st -> app (struct_tags ss false st x) g
          | _ -> g) scr)
   | ILam (f, dflt, caps, ps, rk, b) ->
     let capt =
       sepj
         (app
           ((fun fO fS n -> if n=0 then fO () else fS (n-1))
              (fun _ -> [])
              (fun n0 ->
              (fun fO fS n -> if n=0 then fO () else fS (n-1))
                (fun _ -> "&" :: [])
                (fun n1 ->
                (fun fO fS n -> if n=0 then fO () else fS (n-1))
                  (fun _ -> "=" :: [])
                  (fun _ -> [])
                  n1)
                n0)
              (Nat.modulo dflt (Stdlib.Int.succ (Stdlib.Int.succ
                (Stdlib.Int.succ 0)))))
           (flat_map (fun cb0 ->
             if snd cb0
             then (match fst cb0 with
                   | PVal (_, v) -> v :: []
                   | PRef (_, v) -> ((^) "&" v) :: []
                   | PBuf (_, v) -> ((^) "&" v) :: []
                   | PStruct (_, v) -> ((^) "&" v) :: []
                   | _ -> [])
             else []) caps))
     in
     let g' = ("$lambda", TLoop) :: (app (rev (param_tags ss ps)) g) in
     (^) (if (=) f "-" then "return " else (^) "auto " ((^) f " = "))
       ((^) "["
         ((^) capt
           ((^) "]("
             ((^) (sep cparam ps)
               ((^) ")"
                 ((^) (if lam_mut dflt then " mutable" else "")
                   ((^)
                     (match rk with
                      | FVal t ->
                        if lam_deduced dflt then "" else (^) " -> " (cty t)
                      | _ -> "")
                     ((^) " {"
                       ((^) nl
                         ((^) (pl g' scr b) ((^) "};" ((^) nl (rest g scr)))))))))))))
   | IClos (x, g0, args) ->
     (^) "auto "
       ((^) x
         ((^) " = "
           ((^) g0
             ((^) "(" ((^) (sep pc args) ((^) ");" ((^) nl (rest g scr))))))))
   | IFnPtr (c, f, rk, pts, _, i) ->
     (^) (cret rk)
       ((^) " (*"
         ((^) (if c then "const " else "")
           ((^) f
             ((^) ")("
               ((^) (sep cty pts)
                 ((^) ") = "
                   ((^) (fp_text i) ((^) ";" ((^) nl (rest g scr))))))))))
   | IFnSet (f, i) ->
     (^) (nm f) ((^) " = " ((^) (fp_text i) ((^) ";" ((^) nl (rest g scr)))))
   | IRecEdit (_, o, _, hs) ->
     let g' = ("$lambda", TLoop) :: g in
     let ph =
       let rec ph = function
       | [] -> ""
       | p :: r ->
         let (p0, b) = p in
         let (k, rb) = p0 in
         (^) "[&]("
           ((^) k
             ((^) "& "
               ((^) rb
                 ((^) ") {"
                   ((^) nl
                     ((^) (pl (app (arr_tags ss k rb) g') scr b)
                       ((^) "}," ((^) nl (ph r)))))))))
       in ph
     in
     (^) (nm o)
       ((^) ".edit(topstack::overload{"
         ((^) nl ((^) (ph hs) ((^) "});" ((^) nl (rest g scr))))))
   | IRecMark (o, m, _) ->
     (^) "auto "
       ((^) m ((^) " = " ((^) (nm o) ((^) ".mark();" ((^) nl (rest g scr))))))
   | IRecTrunc (o, m, _) ->
     (^) (nm o)
       ((^) ".truncate(" ((^) (nm m) ((^) ");" ((^) nl (rest g scr)))))
   | IRecClear (o, _) -> (^) (nm o) ((^) ".clear();" ((^) nl (rest g scr)))
   | IPoolT (t, o) ->
     (^) "topstack::SlotPool<topstack::Tracked<"
       ((^) (cty t) ((^) ">> " ((^) o ((^) ";" ((^) nl (rest g scr))))))
   | IPoolIdx (t, x, o, es) ->
     (^) "std::size_t "
       ((^) x
         ((^) " = "
           ((^) (nm o)
             ((^) ".make_index("
               ((^) (cmake_args ss t es)
                 ((^) ");"
                   ((^) nl
                     ((^) "if ("
                       ((^) x
                         ((^) " == static_cast<std::size_t>(-1)) "
                           ((^) rs ((^) nl (rest g scr)))))))))))))
   | ISafe (t, x, o, i) ->
     (^) "topstack::SafePtr<"
       ((^) (cty t)
         ((^) "> "
           ((^) x
             ((^) "("
               ((^) (nm o)
                 ((^) "[" ((^) (pc i) ((^) "]);" ((^) nl (rest g scr))))))))))
   | ISafeStore (x, e) ->
     (^) "*"
       ((^) (nm x) ((^) " = " ((^) (pc e) ((^) ";" ((^) nl (rest g scr))))))
   | IPWrite (tr, o, i, e) ->
     (^) (if tr then "*" else "")
       ((^) (nm o)
         ((^) "["
           ((^) (pc i)
             ((^) "] = " ((^) (pc e) ((^) ";" ((^) nl (rest g scr))))))))
   | IPtrLocal (t, p, x) ->
     (^) (cty t)
       ((^) "* "
         ((^) p ((^) " = &" ((^) (nm x) ((^) ";" ((^) nl (rest g scr)))))))
   | IRecReadAt (_, o, ofs, _, hs, dflt) ->
     let g' = ("$lambda", TLoop) :: g in
     let ph =
       let rec ph = function
       | [] -> ""
       | p :: r ->
         let (p0, b) = p in
         let (k, rb) = p0 in
         (^) "[&](const "
           ((^) k
             ((^) "& "
               ((^) rb
                 ((^) ") {"
                   ((^) nl
                     ((^) (pl (app (arr_tags ss k rb) g') scr b)
                       ((^) "}," ((^) nl (ph r)))))))))
       in ph
     in
     (^) (nm o)
       ((^) ".read_at("
         ((^) (nm ofs)
           ((^) ", topstack::overload{"
             ((^) nl
               ((^) (ph hs)
                 ((^)
                   (match dflt with
                    | Some b ->
                      (^) "[&](const auto&) {"
                        ((^) nl ((^) (pl g' scr b) ((^) "}," nl)))
                    | None -> "") ((^) "});" ((^) nl (rest g scr)))))))))
   | _ -> rest g scr)

(** val print_cpp_block :
    sdecl list -> string -> env -> string list -> item list -> string **)

let rec print_cpp_block ss rs g scr = function
| [] -> ""
| x :: r ->
  pi_cpp ss rs g scr x (fun g' scr' -> print_cpp_block ss rs g' scr' r)

(** val fn_tail : fn -> string **)

let fn_tail h =
  match h.fn_kind with
  | FBool -> (^) "return true;" nl
  | FVal _ ->
    (match h.fn_ret with
     | AExp e -> (^) "return " ((^) (pc e) ((^) ";" nl))
     | _ -> "")
  | FPtrT _ ->
    (match h.fn_ret with
     | AExp _ -> ""
     | AName p -> (^) "return " ((^) (nm p) ((^) ";" nl))
     | ANull -> (^) "return nullptr;" nl)
  | FObj _ ->
    (match h.fn_ret with
     | AName x -> (^) "return " ((^) (nm x) ((^) ";" nl))
     | _ -> "")
  | _ -> ""

(** val print_fn_as :
    sdecl list -> string option -> string -> fn -> string **)

let print_fn_as ss this head h =
  (^) head
    ((^) "("
      ((^) (sep cparam h.fn_params)
        ((^) ") {"
          ((^) nl
            ((^)
              (print_cpp_block ss
                (match h.fn_kind with
                 | FBool -> "return false;"
                 | FPtrT _ -> "return nullptr;"
                 | _ -> "return;") (fn_env ss this h) [] h.fn_body)
              ((^) (fn_tail h) ((^) "}" nl)))))))

(** val print_cpp_fn : file -> fn -> string **)

let print_cpp_fn f h =
  print_fn_as f.fl_structs None ((^) (cret h.fn_kind) ((^) " " h.fn_name)) h

(** val print_cpp_tmpl : file -> tmpl -> string **)

let print_cpp_tmpl f tm =
  (^) "template <"
    ((^)
      (sep (fun p ->
        match snd p with
        | Some t -> (^) (cty t) ((^) " " (fst p))
        | None -> (^) "class " (fst p)) tm.tm_params)
      ((^) ">" ((^) nl (print_cpp_fn f tm.tm_fn))))

(** val print_cpp_stmpl_hdr : stmpl -> string **)

let print_cpp_stmpl_hdr st =
  (^) "template <"
    ((^)
      (sep (fun p ->
        match snd p with
        | Some t -> (^) (cty t) ((^) " " (fst p))
        | None -> (^) "class " (fst p)) st.stm_params) ((^) ">" nl))

(** val print_cpp_global : gdecl -> string **)

let print_cpp_global g =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ ->
    (^) "static "
      ((^) (cty g.gl_t)
        ((^) " "
          ((^) g.gl_name ((^) " = " ((^) (pc g.gl_init) ((^) ";" nl)))))))
    (fun n0 ->
    (fun fO fS n -> if n=0 then fO () else fS (n-1))
      (fun _ ->
      (^)
        (let n1 = 0 in
         (fun fO fS n -> if n=0 then fO () else fS (n-1))
           (fun _ -> "static const ")
           (fun n2 ->
           (fun fO fS n -> if n=0 then fO () else fS (n-1))
             (fun _ -> "constexpr ")
             (fun _ -> "const ")
             n2)
           n1)
        ((^) (cty g.gl_t)
          ((^) " "
            ((^) g.gl_name ((^) " = " ((^) (pc g.gl_init) ((^) ";" nl)))))))
      (fun n1 ->
      (fun fO fS n -> if n=0 then fO () else fS (n-1))
        (fun _ ->
        (^)
          (let n2 = Stdlib.Int.succ 0 in
           (fun fO fS n -> if n=0 then fO () else fS (n-1))
             (fun _ -> "static const ")
             (fun n3 ->
             (fun fO fS n -> if n=0 then fO () else fS (n-1))
               (fun _ -> "constexpr ")
               (fun _ -> "const ")
               n3)
             n2)
          ((^) (cty g.gl_t)
            ((^) " "
              ((^) g.gl_name ((^) " = " ((^) (pc g.gl_init) ((^) ";" nl)))))))
        (fun n2 ->
        (fun fO fS n -> if n=0 then fO () else fS (n-1))
          (fun _ ->
          (^)
            (let n3 = Stdlib.Int.succ (Stdlib.Int.succ 0) in
             (fun fO fS n -> if n=0 then fO () else fS (n-1))
               (fun _ -> "static const ")
               (fun n4 ->
               (fun fO fS n -> if n=0 then fO () else fS (n-1))
                 (fun _ -> "constexpr ")
                 (fun _ -> "const ")
                 n4)
               n3)
            ((^) (cty g.gl_t)
              ((^) " "
                ((^) g.gl_name ((^) " = " ((^) (pc g.gl_init) ((^) ";" nl)))))))
          (fun n3 ->
          (fun fO fS n -> if n=0 then fO () else fS (n-1))
            (fun _ ->
            (^) "static topstack::GrowBuf<"
              ((^) (cty g.gl_t) ((^) "> " ((^) g.gl_name ((^) ";" nl)))))
            (fun n4 ->
            (fun fO fS n -> if n=0 then fO () else fS (n-1))
              (fun _ ->
              (^) "static "
                ((^) (cty g.gl_t) ((^) " " ((^) g.gl_name ((^) ";" nl)))))
              (fun n5 ->
              (^)
                (let n6 = Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
                   (Stdlib.Int.succ (Stdlib.Int.succ n5))))
                 in
                 (fun fO fS n -> if n=0 then fO () else fS (n-1))
                   (fun _ -> "static const ")
                   (fun n7 ->
                   (fun fO fS n -> if n=0 then fO () else fS (n-1))
                     (fun _ -> "constexpr ")
                     (fun _ -> "const ")
                     n7)
                   n6)
                ((^) (cty g.gl_t)
                  ((^) " "
                    ((^) g.gl_name
                      ((^) " = " ((^) (pc g.gl_init) ((^) ";" nl)))))))
              n4)
            n3)
          n2)
        n1)
      n0)
    g.gl_spell

(** val cfield : fdecl -> string **)

let cfield = function
| FScalar (t, f, e) ->
  (^) (cty t) ((^) " " ((^) f ((^) " = " ((^) (pc e) ((^) ";" nl)))))
| FPtr (t, f) -> (^) (cty t) ((^) "* " ((^) f ((^) " = nullptr;" nl)))
| FBuf (t, f) ->
  (^) "topstack::GrowBuf<" ((^) (cty t) ((^) "> " ((^) f ((^) ";" nl))))
| FStruct (s, f) -> (^) s ((^) " " ((^) f ((^) ";" nl)))
| FLink (w, o, t, f, slf) ->
  (^) "topstack::"
    ((^) (if o then "Opt" else "")
      ((^) (match w with
            | W32 -> "Ref"
            | W16 -> "Ref16"
            | W8 -> "Link8")
        ((^) "<"
          ((^) (cty t)
            ((^) "> "
              ((^) f ((^) (if slf then "{this}" else "") ((^) ";" nl))))))))
| FText (lt, f) ->
  (^) "topstack::Text<" ((^) (cty lt) ((^) "> " ((^) f ((^) ";" nl))))
| FArrF (t, lt, f) ->
  (^) "topstack::Array<"
    ((^) (cty t) ((^) ", " ((^) (cty lt) ((^) "> " ((^) f ((^) ";" nl))))))
| FFn (rk, pts, f, g) ->
  (^) (cret rk)
    ((^) " (*"
      ((^) f
        ((^) ")(" ((^) (sep cty pts) ((^) ") = &" ((^) g ((^) ";" nl)))))))
| FBase _ -> ""

(** val print_cpp_struct : sdecl list -> sdecl -> string **)

let print_cpp_struct ss d =
  let s = d.sd_name in
  (^) "struct "
    ((^) s
      ((^)
        (match d.sd_fields with
         | [] -> ""
         | f :: _ -> (match f with
                      | FBase b -> (^) " : " b
                      | _ -> ""))
        ((^) " {"
          ((^) nl
            ((^) (concat_map cfield d.sd_fields)
              ((^)
                (match d.sd_ctor with
                 | Some c -> print_fn_as ss (Some s) s c
                 | None -> "")
                ((^)
                  (match d.sd_dtor with
                   | Some b -> print_fn_as ss (Some s) ((^) "~" s) (dtor_fn b)
                   | None -> "")
                  ((^)
                    (concat_map (fun m ->
                      print_fn_as ss (Some s)
                        ((^) (cret m.fn_kind) ((^) " " m.fn_name)) m)
                      d.sd_methods) ((^) "};" nl)))))))))

(** val print_cpp_stmpl : sdecl list -> stmpl -> string **)

let print_cpp_stmpl ss st =
  (^) (print_cpp_stmpl_hdr st) (print_cpp_struct ss st.stm_decl)

(** val dots : string -> string **)

let rec dots s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> "")
    (fun c r ->
    if (=) c '.'
    then (^) "__" (dots r)
    else if (=) c '$'
         then (^) "d__" (dots r)
         else if (=) c '#'
              then (^) "h__" (dots r)
              else (* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

                     (c, (dots r)))
    s

(** val gv : string -> string **)

let gv x =
  (^) "v_" (dots x)

(** val gsan : string -> string **)

let rec gsan s =
  (* If this appears, you're using String internals. Please don't *)
 (fun f0 f1 s ->
    let l = String.length s in
    if l = 0 then f0 () else f1 (String.get s 0) (String.sub s 1 (l-1)))

    (fun _ -> "")
    (fun c r ->
    (^)
      (if (=) c '$'
       then "d__"
       else if (=) c '<'
            then "L__"
            else if (=) c '>'
                 then "R__"
                 else if (=) c ' '
                      then "S__"
                      else if (=) c ','
                           then "C__"
                           else if (=) c '-'
                                then "M__"
                                else if (=) c '.'
                                     then "__"
                                     else (* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

                                            (c, "")) (gsan r))
    s

(** val gty : ety -> string **)

let gty = function
| TyInt -> "i32"
| TyStruct s -> gsan s
| TyU32 -> "u32"
| TyI64 -> "i64"
| TyU64 -> "u64"
| TyBool -> "bool"
| TyF32 -> "f32"
| TyF64 -> "f64"
| TyI8 -> "i8"
| TyI16 -> "i16"
| TyU16 -> "u16"
| _ -> "u8"

(** val is_constx : sx -> bool **)

let rec is_constx = function
| XNum _ -> true
| XChr _ -> true
| XArith (_, a, b) -> (&&) (is_constx a) (is_constx b)
| XDiv (rem0, a, b) ->
  if rem0 then false else (&&) (is_constx a) (is_constx b)
| XNumT (_, _) -> true
| XBit (_, a, b) -> (&&) (is_constx a) (is_constx b)
| XUn (neg, a) -> if neg then false else is_constx a
| _ -> false

type gk =
| GVar of ety
| GPtr of bool * ety
| GBuf of ety
| GReg
| GLit
| GObj of string

type gtab = (string * gk) list

(** val load_nn : sdecl list -> gtab -> sx -> bool **)

let load_nn ss a src =
  let lf = fun t f ->
    match leaf_of ss t f with
    | Some p ->
      let (_, l) = p in
      (match l with
       | LL (_, opt, _) -> if opt then false else true
       | _ -> false)
    | None -> false
  in
  (match src with
   | XGet e ->
     (match e with
      | XArrow (p, f) ->
        (match assoc a p with
         | Some g -> (match g with
                      | GPtr (_, pt0) -> lf pt0 f
                      | _ -> false)
         | None -> false)
      | XIndexF (b, _, f) ->
        (match assoc a b with
         | Some g -> (match g with
                      | GBuf bt -> lf bt f
                      | _ -> false)
         | None -> false)
      | _ -> false)
   | _ -> false)

(** val obj_gk : sdecl list -> string -> string -> gtab **)

let obj_gk ss s x =
  (x, (GObj
    s)) :: (map (fun pl ->
             match snd pl with
             | KScal t -> ((dot x (fst pl)), (GVar t))
             | KPtr t -> ((dot x (fst pl)), (GPtr (true, t)))
             | KBufk t -> ((dot x (fst pl)), (GBuf t))) (lfs ss s))

(** val gk_item : sdecl list -> gtab -> item -> gtab **)

let rec gk_item ss a it =
  let gl =
    let rec gl a0 = function
    | [] -> a0
    | x :: r -> gl (gk_item ss a0 x) r
    in gl
  in
  (match it with
   | IScope o -> (o, GReg) :: a
   | IScratch o -> (o, GReg) :: a
   | IBuf (t, o) -> (o, (GBuf t)) :: a
   | IVar (t, x, _) -> (x, (GVar t)) :: a
   | IPtrNull (t, p) -> (p, (GPtr (true, t))) :: a
   | IPtrMake (t, p, _, _) -> (p, (GPtr (false, t))) :: a
   | IPtrAddr (t, p, _, _) -> (p, (GPtr (false, t))) :: a
   | IPtrCopy (t, p, q) ->
     (p, (GPtr
       ((match assoc a q with
         | Some g -> (match g with
                      | GPtr (n0, _) -> n0
                      | _ -> true)
         | None -> true), t))) :: a
   | IIf (_, t, f) -> gl (gl a t) f
   | IFor (k, _, _, b) -> gl ((k, (GVar TyInt)) :: a) b
   | IWhile (_, b) -> gl a b
   | IPtrField (t, q, _, _) -> (q, (GPtr (false, t))) :: a
   | IPtrAddrF (t, q, _, _, _) -> (q, (GPtr (false, t))) :: a
   | ILocal (s, x, _) -> app (obj_gk ss s x) a
   | ICall (_, _, d, _) ->
     (match d with
      | DVar (t, x) -> (x, (GVar t)) :: a
      | DPtr (t, p) -> (p, (GPtr (true, t))) :: a
      | DObj (s, x) -> app (obj_gk ss s x) a
      | _ -> a)
   | ILit (x, _) -> (x, GLit) :: a
   | IArr (t, o, _, _) -> (o, (GBuf t)) :: a
   | IPtrLoad (t, decl, q, src) ->
     if decl then (q, (GPtr ((negb (load_nn ss a src)), t))) :: a else a
   | IIsland (_, ds, _) -> app (map (fun d -> (d, (GVar TyInt))) ds) a
   | IObjCopy (s, x, _) -> app (obj_gk ss s x) a
   | IPool (t, o) -> (o, (GBuf t)) :: a
   | IPoolMake (t, p, _, _) -> (p, (GPtr (false, t))) :: a
   | IForEach (_, _, _, hs, dflt) ->
     let binds = fun k rb ->
       flat_map (fun fd ->
         match fd with
         | FScalar (t, f, _) -> ((dot rb f), (GVar t)) :: []
         | FText (_, f) -> ((dot rb f), (GBuf TyChar)) :: []
         | FArrF (t, _, f) -> ((dot rb f), (GBuf t)) :: []
         | _ -> [])
         (match find_struct ss k with
          | Some d -> d.sd_fields
          | None -> [])
     in
     let hb =
       let rec hb a0 = function
       | [] -> a0
       | p :: r ->
         let (p0, b) = p in
         let (k, rb) = p0 in hb (gl (app (binds k rb) a0) b) r
       in hb
     in
     let a1 = hb a hs in (match dflt with
                          | Some b -> gl a1 b
                          | None -> a1)
   | _ -> a)

(** val gk_list : sdecl list -> gtab -> item list -> gtab **)

let rec gk_list ss a = function
| [] -> a
| x :: r -> gk_list ss (gk_item ss a x) r

(** val param_gk : sdecl list -> param list -> gtab **)

let param_gk ss ps =
  flat_map (fun p ->
    match p with
    | PVal (t, x) -> (x, (GVar t)) :: []
    | PRef (t, x) -> (x, (GVar t)) :: []
    | PPtr (t, x) -> (x, (GPtr (true, t))) :: []
    | PBuf (t, x) -> (x, (GBuf t)) :: []
    | PStruct (s, x) -> obj_gk ss s x
    | PObjV (s, x) -> obj_gk ss s x
    | PFn (_, _, x) -> (x, (GVar TyInt)) :: []
    | PPool (t, x) -> (x, (GBuf t)) :: []) ps

(** val fn_gk : sdecl list -> string option -> fn -> gtab **)

let fn_gk ss this h =
  gk_list ss
    (app (rev (param_gk ss h.fn_params))
      (match this with
       | Some s -> rev (obj_gk ss s "this")
       | None -> []))
    (app h.fn_body (match h.fn_kind with
                    | FObj _ -> []
                    | _ -> ret_items ss h))

(** val renull_item : sdecl list -> gtab -> item -> string list **)

let rec renull_item ss a it =
  let rl =
    let rec rl = function
    | [] -> []
    | x :: r -> app (renull_item ss a x) (rl r)
    in rl
  in
  let nul = fun q ->
    match assoc a q with
    | Some g -> (match g with
                 | GPtr (n0, _) -> n0
                 | _ -> true)
    | None -> true
  in
  (match it with
   | IPtrCopy (_, p, q) -> if nul q then p :: [] else []
   | IPtrSet (_, p, q) -> if nul q then p :: [] else []
   | IPtrSetNull (_, p) -> p :: []
   | IIf (_, t, f) -> app (rl t) (rl f)
   | IFor (_, _, _, b) -> rl b
   | IWhile (_, b) -> rl b
   | ICall (_, _, d, _) -> (match d with
                            | DPtrSet (_, p) -> p :: []
                            | _ -> [])
   | IPtrLoad (_, decl, q, src) ->
     if decl then [] else if load_nn ss a src then [] else q :: []
   | IReadOr (_, b) -> rl b
   | IGuard (_, b) -> rl b
   | IForEach (_, _, _, hs, dflt) ->
     app
       (let rec hb = function
        | [] -> []
        | p :: r -> let (_, b) = p in app (rl b) (hb r)
        in hb hs) (match dflt with
                   | Some b -> rl b
                   | None -> [])
   | _ -> [])

(** val renull_pass : sdecl list -> gtab -> item list -> gtab **)

let renull_pass ss a b =
  let r = flat_map (renull_item ss a) b in
  map (fun e ->
    match snd e with
    | GPtr (nullable, t) ->
      if nullable
      then e
      else if existsb ((=) (fst e)) r then ((fst e), (GPtr (true, t))) else e
    | _ -> e) a

(** val needs_drop : int -> sdecl list -> string -> bool **)

let rec needs_drop fuel ss s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> false)
    (fun fu ->
    match find_struct ss s with
    | Some d ->
      (match d.sd_dtor with
       | Some _ -> true
       | None ->
         existsb (fun fd ->
           match fd with
           | FStruct (s', _) -> needs_drop fu ss s'
           | _ -> false) d.sd_fields)
    | None -> false)
    fuel

(** val needs_init : int -> sdecl list -> string -> bool **)

let rec needs_init fuel ss s =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> false)
    (fun fu ->
    match find_struct ss s with
    | Some d ->
      (match d.sd_ctor with
       | Some _ -> true
       | None ->
         existsb (fun fd ->
           match fd with
           | FStruct (s', _) -> needs_init fu ss s'
           | _ -> false) d.sd_fields)
    | None -> false)
    fuel

(** val obj_args : sdecl list -> string -> string -> string list **)

let obj_args ss s x =
  map (fun pl -> gv (dot x (fst pl))) (lfs ss s)

(** val drop_call : sdecl list -> string -> string -> string **)

let drop_call ss s x =
  if needs_drop (sfuel ss) ss s
  then (^) "h_"
         ((^) (gsan s)
           ((^) "__drop(" ((^) (sepj (obj_args ss s x)) ((^) ");" nl))))
  else ""

(** val nondet : ety -> string **)

let nondet = function
| TyU32 -> "nondet_u()"
| TyI64 -> "nondet_l()"
| TyU64 -> "nondet_w()"
| TyBool -> "nondet_b()"
| TyI8 -> "(nondet_i() as! i8)"
| TyU8 -> "(nondet_i() as! u8)"
| TyI16 -> "(nondet_i() as! i16)"
| TyU16 -> "(nondet_i() as! u16)"
| _ -> "nondet_i()"

(** val makes_item : item -> ety list **)

let rec makes_item it =
  let ml =
    let rec ml = function
    | [] -> []
    | x :: r -> app (makes_item x) (ml r)
    in ml
  in
  (match it with
   | IPtrMake (t, _, _, _) -> t :: []
   | IIf (_, t, f) -> app (ml t) (ml f)
   | IFor (_, _, _, b) -> ml b
   | IWhile (_, b) -> ml b
   | IReadOr (_, b) -> ml b
   | IGuard (_, b) -> ml b
   | _ -> [])

(** val rv_name : string -> string **)

let rv_name s =
  (^) "rv__" (gsan s)

(** val rv_decl : sdecl list -> string -> string **)

let rv_decl ss s =
  (^) "struct "
    ((^) (rv_name s)
      ((^) " { "
        ((^)
          (sepj
            (map (fun nft ->
              (^) "l"
                ((^) (string_of_nat (fst nft))
                  ((^) ": " (gty (snd (snd nft))))))
              (combine (seq 0 (length (sleaves ss s))) (sleaves ss s))))
          ((^) " }" nl))))

(** val rv_value : sdecl list -> string -> string -> string **)

let rv_value ss s x =
  (^) (rv_name s)
    ((^) " { "
      ((^) (sepj (map (fun ft -> gv (dot x (fst ft))) (sleaves ss s))) " }"))

(** val rv_take :
    sdecl list -> string -> string -> string -> bool -> string **)

let rv_take ss s x tmp decl =
  concat_map (fun nft ->
    (^)
      (if decl
       then (^) "var "
              ((^) (gv (dot x (fst (snd nft))))
                ((^) ": " ((^) (gty (snd (snd nft))) " = ")))
       else (^) (gv (dot x (fst (snd nft)))) " = ")
      ((^) tmp ((^) ".l" ((^) (string_of_nat (fst nft)) ((^) ";" nl)))))
    (combine (seq 0 (length (sleaves ss s))) (sleaves ss s))

(** val rec_ty : string list -> string **)

let rec_ty ks =
  (^) "R" (concat_map (fun k -> (^) "_" k) ks)

(** val hmark : string **)

let hmark =
  (^) "// handler"
    ((* If this appears, you're using String internals. Please don't *)
  (fun (c, s) -> String.make 1 c ^ s)

    ((ascii_of_nat (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ
       (Stdlib.Int.succ (Stdlib.Int.succ (Stdlib.Int.succ 0))))))))))), ""))

(** val gsty : sdecl list -> gtab -> fn list -> sx -> ety **)

let gsty ss a fs =
  let var_t = fun x ->
    match assoc a x with
    | Some g -> (match g with
                 | GVar t -> t
                 | _ -> TyInt)
    | None -> TyInt
  in
  let ptr_t = fun x ->
    match assoc a x with
    | Some g -> (match g with
                 | GPtr (_, t) -> t
                 | _ -> TyInt)
    | None -> TyInt
  in
  let buf_t = fun x ->
    match assoc a x with
    | Some g -> (match g with
                 | GBuf t -> t
                 | _ -> TyInt)
    | None -> TyInt
  in
  let leafk = fun t f ->
    match leaf_of ss t f with
    | Some p -> let (_, lf) = p in Some lf
    | None -> None
  in
  let leaf_ty = fun t f ->
    match leafk t f with
    | Some l -> (match l with
                 | LS ft -> ft
                 | _ -> TyInt)
    | None -> TyInt
  in
  let fret = fun g ->
    match find_fn fs g with
    | Some h -> (match h.fn_kind with
                 | FVal t -> t
                 | _ -> TyInt)
    | None -> TyInt
  in
  let rec gsty0 = function
  | XNum _ -> TyInt
  | XChr _ -> TyChar
  | XVar x -> var_t x
  | XDeref p -> ptr_t p
  | XIndex (b, _) ->
    (match assoc a b with
     | Some g -> (match g with
                  | GLit -> TyChar
                  | _ -> buf_t b)
     | None -> buf_t b)
  | XArith (_, a0, b) -> common_t (gsty0 a0) (gsty0 b)
  | XArrow (p, f) -> leaf_ty (ptr_t p) f
  | XIndexF (b, _, f) -> leaf_ty (buf_t b) f
  | XDiv (_, a0, b) -> common_t (gsty0 a0) (gsty0 b)
  | XFits (_, _, _) -> TyInt
  | XPtrOf _ -> TyInt
  | XNull -> TyInt
  | XSizeof _ -> TyU64
  | XCall (_, g, _) -> fret g
  | XGet _ -> TyInt
  | XNumT (t, _) -> t
  | XCast (t, _) -> t
  | XSize _ -> TyU64
  | XFlt (f, _) -> if f then TyF32 else TyF64
  | XBit (o, a0, b) ->
    (match o with
     | SShl -> prom_t (gsty0 a0)
     | SShr -> prom_t (gsty0 a0)
     | _ -> common_t (gsty0 a0) (gsty0 b))
  | XUn (neg, a0) ->
    if neg then common_t TyInt (gsty0 a0) else prom_t (gsty0 a0)
  | XIdxOf (_, _) -> TyU64
  | XCond (t, _, _, _) -> t
  | _ -> TyBool
  in gsty0

(** val isbool : sdecl list -> gtab -> fn list -> sx -> bool **)

let isbool ss a fs e =
  ety_eqb (gsty ss a fs e) TyBool

(** val pg : sdecl list -> gtab -> fn list -> sx -> string **)

let pg ss a fs =
  let ptr_t = fun x ->
    match assoc a x with
    | Some g -> (match g with
                 | GPtr (_, t) -> t
                 | _ -> TyInt)
    | None -> TyInt
  in
  let buf_t = fun x ->
    match assoc a x with
    | Some g -> (match g with
                 | GBuf t -> t
                 | _ -> TyInt)
    | None -> TyInt
  in
  let leafk = fun t f ->
    match leaf_of ss t f with
    | Some p -> let (_, lf) = p in Some lf
    | None -> None
  in
  let fchar = fun t f ->
    match leafk t f with
    | Some l ->
      (match l with
       | LS ft -> (match ft with
                   | TyChar -> true
                   | _ -> small_t ft)
       | _ -> false)
    | None -> false
  in
  let isc = fun x ->
    match assoc a x with
    | Some g ->
      (match g with
       | GVar t -> (match t with
                    | TyChar -> true
                    | _ -> small_t t)
       | GPtr (_, t) -> (match t with
                         | TyChar -> true
                         | _ -> small_t t)
       | GBuf t -> (match t with
                    | TyChar -> true
                    | _ -> small_t t)
       | GLit -> true
       | _ -> false)
    | None -> false
  in
  let rec pg0 e =
    let tob = fun x ->
      if isbool ss a fs x
      then pg0 x
      else (match x with
            | XNum _ -> (^) "(" ((^) (pg0 x) " != 0)")
            | XChr _ -> (^) "(" ((^) (pg0 x) " != 0)")
            | XVar _ -> (^) "(" ((^) (pg0 x) " != 0)")
            | XDeref _ -> (^) "(" ((^) (pg0 x) " != 0)")
            | XIndex (_, _) -> (^) "(" ((^) (pg0 x) " != 0)")
            | XArith (_, _, _) -> (^) "(" ((^) (pg0 x) " != 0)")
            | XArrow (_, _) -> (^) "(" ((^) (pg0 x) " != 0)")
            | XIndexF (_, _, _) -> (^) "(" ((^) (pg0 x) " != 0)")
            | XDiv (_, _, _) -> (^) "(" ((^) (pg0 x) " != 0)")
            | XSizeof _ -> (^) "(" ((^) (pg0 x) " != 0)")
            | XCall (_, _, _) -> (^) "(" ((^) (pg0 x) " != 0)")
            | XNumT (_, _) -> (^) "(" ((^) (pg0 x) " != 0)")
            | XCast (_, _) -> (^) "(" ((^) (pg0 x) " != 0)")
            | XSize _ -> (^) "(" ((^) (pg0 x) " != 0)")
            | XBit (_, _, _) -> (^) "(" ((^) (pg0 x) " != 0)")
            | XUn (_, _) -> (^) "(" ((^) (pg0 x) " != 0)")
            | _ -> pg0 x)
    in
    let typed = fun x ->
      if is_constx x
      then (^) "(("
             ((^) (pg0 x) ((^) ") as " ((^) (gty (gsty ss a fs e)) ")")))
      else pg0 x
    in
    let lhs = fun a0 b ->
      if (&&) (is_constx a0) (is_constx b)
      then (^) "("
             ((^) (pg0 a0) ((^) " as " ((^) (gty (gsty ss a fs e)) ")")))
      else pg0 a0
    in
    let asint = fun s c -> if c then (^) "(" ((^) s " as i32)") else s in
    (match e with
     | XNum z0 -> (^) "(" ((^) (string_of_Z z0) ")")
     | XChr z0 -> (^) "(" ((^) (string_of_Z z0) ")")
     | XVar x -> asint (gv x) (isc x)
     | XLt (a0, b) -> (^) "(" ((^) (pg0 a0) ((^) " < " ((^) (pg0 b) ")")))
     | XLe (a0, b) -> (^) "(" ((^) (pg0 a0) ((^) " <= " ((^) (pg0 b) ")")))
     | XGt (a0, b) -> (^) "(" ((^) (pg0 a0) ((^) " > " ((^) (pg0 b) ")")))
     | XGe (a0, b) -> (^) "(" ((^) (pg0 a0) ((^) " >= " ((^) (pg0 b) ")")))
     | XEq (a0, b) -> (^) "(" ((^) (pg0 a0) ((^) " == " ((^) (pg0 b) ")")))
     | XNe (a0, b) -> (^) "(" ((^) (pg0 a0) ((^) " != " ((^) (pg0 b) ")")))
     | XAnd (a0, b) -> (^) "(" ((^) (tob a0) ((^) " && " ((^) (tob b) ")")))
     | XNot a0 -> (^) "(!" ((^) (tob a0) ")")
     | XLtSize (a0, b) ->
       (^) "("
         ((^) (pg0 a0)
           ((^) " >= 0 && " ((^) (pg0 a0) ((^) " < " ((^) (gv b) ".len)")))))
     | XDeref p -> asint (gv p) (isc p)
     | XIndex (b, i) -> asint ((^) (gv b) ((^) "[" ((^) (pg0 i) "]"))) (isc b)
     | XArith (o, a0, b) ->
       (match o with
        | AAdd -> (^) "(" ((^) (lhs a0 b) ((^) " + " ((^) (pg0 b) ")")))
        | ASub -> (^) "(" ((^) (lhs a0 b) ((^) " - " ((^) (pg0 b) ")")))
        | AMul -> (^) "(" ((^) (lhs a0 b) ((^) " * " ((^) (pg0 b) ")"))))
     | XArrow (p, f) -> asint ((^) (gv p) ((^) "." f)) (fchar (ptr_t p) f)
     | XIndexF (b, i, f) ->
       asint ((^) (gv b) ((^) "[" ((^) (pg0 i) ((^) "]." f))))
         (fchar (buf_t b) f)
     | XNotNull p -> (^) "(" ((^) (gv p) " != null)")
     | XDiv (rem0, a0, b) ->
       if rem0
       then (^) "rem(("
              ((^) (pg0 a0)
                ((^) ") as "
                  ((^) (gty (gsty ss a fs e))
                    ((^) ", ("
                      ((^) (pg0 b)
                        ((^) ") as " ((^) (gty (gsty ss a fs e)) ")")))))))
       else (^) "(" ((^) (lhs a0 b) ((^) " / " ((^) (pg0 b) ")")))
     | XFits (_, _, _) -> "(1)"
     | XPtrOf p -> gv p
     | XNull -> "null"
     | XSizeof s -> (^) "(" ((^) (gv s) ".len as i32)")
     | XLtSizeof (a0, s) ->
       (^) "("
         ((^) (pg0 a0)
           ((^) " >= 0 && " ((^) (pg0 a0) ((^) " < " ((^) (gv s) ".len)")))))
     | XOr (a0, b) -> (^) "(" ((^) (tob a0) ((^) " || " ((^) (tob b) ")")))
     | XCall (_, g, args) ->
       let pts =
         match find_fn fs g with
         | Some h ->
           map (fun p -> match p with
                         | PVal (t, _) -> t
                         | _ -> TyInt) h.fn_params
         | None -> []
       in
       let ga =
         let rec ga ts = function
         | [] -> []
         | x :: r ->
           (match ts with
            | [] -> pg0 x
            | t :: _ ->
              (match t with
               | TyChar ->
                 (match x with
                  | XChr z0 -> (^) "(" ((^) (string_of_Z z0) ")")
                  | XVar v -> gv v
                  | _ -> pg0 x)
               | _ ->
                 if (&&) (is_num_t t) (small_t (gsty ss a fs x))
                 then (match x with
                       | XVar v -> gv v
                       | XDeref p -> gv p
                       | XIndex (b, i) ->
                         (^) (gv b) ((^) "[" ((^) (pg0 i) "]"))
                       | XArrow (p, f) -> (^) (gv p) ((^) "." f)
                       | XIndexF (b, i, f) ->
                         (^) (gv b) ((^) "[" ((^) (pg0 i) ((^) "]." f)))
                       | _ -> pg0 x)
                 else pg0 x)) :: (ga (tl ts) r)
         in ga
       in
       let call =
         (^) "h_" ((^) (gsan g) ((^) "(" ((^) (sepj (ga pts args)) ")")))
       in
       (match find_fn fs g with
        | Some h ->
          (match h.fn_kind with
           | FVal t ->
             (match t with
              | TyChar -> (^) "(" ((^) call " as i32)")
              | _ -> if small_t t then (^) "(" ((^) call " as i32)") else call)
           | _ -> call)
        | None -> call)
     | XGet a0 -> pg0 a0
     | XNumT (t, z0) ->
       (^) "((" ((^) (string_of_Z z0) ((^) ") as " ((^) (gty t) ")")))
     | XBool b -> if b then "true" else "false"
     | XCast (t, a0) ->
       (^) "((" ((^) (pg0 a0) ((^) ") as! " ((^) (gty t) ")")))
     | XSize b -> (^) "(" ((^) (gv b) ".len as u64)")
     | XFlt (f, t) ->
       (^) "((" ((^) t ((^) ") as " ((^) (if f then "f32" else "f64") ")")))
     | XBit (o, a0, b) ->
       (match o with
        | SAnd -> (^) "(" ((^) (typed a0) ((^) " & " ((^) (typed b) ")")))
        | SOr -> (^) "(" ((^) (typed a0) ((^) " | " ((^) (typed b) ")")))
        | SXor -> (^) "(" ((^) (typed a0) ((^) " ^ " ((^) (typed b) ")")))
        | SShl -> (^) "(" ((^) (typed a0) ((^) " << " ((^) (pg0 b) ")")))
        | SShr -> (^) "(" ((^) (typed a0) ((^) " >> " ((^) (pg0 b) ")"))))
     | XUn (neg, a0) ->
       if neg
       then if is_flt_t (gsty ss a fs a0)
            then (^) "(-" ((^) (pg0 a0) ")")
            else (^) "("
                   ((^)
                     (if is_constx a0
                      then (^) "((0) as " ((^) (gty (gsty ss a fs e)) ")")
                      else "(0)") ((^) " - " ((^) (pg0 a0) ")")))
       else (^) "(~" ((^) (typed a0) ")")
     | XIdxOf (o, p) ->
       (^) "(" ((^) (gv o) ((^) ".index_of(" ((^) (gv p) ") as u64)")))
     | XStr t -> (^) quote ((^) t quote)
     | XEmpty o -> (^) "(" ((^) (gv o) ".len == 0)")
     | XCond (_, c, a0, b) ->
       (^) "(if "
         ((^) (tob c)
           ((^) " { " ((^) (pg0 a0) ((^) " } else { " ((^) (pg0 b) " })")))))
     | _ -> "0")
  in pg0

(** val pgc : sdecl list -> gtab -> fn list -> sx -> string **)

let pgc ss a fs e = match e with
| XChr z0 -> (^) "(" ((^) (string_of_Z z0) ")")
| XVar x -> gv x
| XDeref p -> gv p
| XIndex (b, i) -> (^) (gv b) ((^) "[" ((^) (pg ss a fs i) "]"))
| XArrow (p, f) -> (^) (gv p) ((^) "." f)
| XIndexF (b, i, f) -> (^) (gv b) ((^) "[" ((^) (pg ss a fs i) ((^) "]." f)))
| XCall (_, _, _) -> (^) "(" ((^) (pg ss a fs e) " as u8)")
| _ -> pg ss a fs e

(** val praw : sdecl list -> gtab -> fn list -> sx -> string option **)

let praw ss a fs e = match e with
| XVar x -> Some (gv x)
| XDeref p -> Some (gv p)
| XIndex (b, i) -> Some ((^) (gv b) ((^) "[" ((^) (pg ss a fs i) "]")))
| XArrow (p, f) -> Some ((^) (gv p) ((^) "." f))
| XIndexF (b, i, f) ->
  Some ((^) (gv b) ((^) "[" ((^) (pg ss a fs i) ((^) "]." f))))
| XCall (_, _, _) ->
  Some
    ((^) "("
      ((^) (pg ss a fs e) ((^) " as " ((^) (gty (gsty ss a fs e)) ")"))))
| _ -> None

(** val pt : sdecl list -> gtab -> fn list -> ety -> sx -> string **)

let pt ss a fs t e =
  match t with
  | TyChar -> pgc ss a fs e
  | _ ->
    if (&&) (is_num_t t) (small_t (gsty ss a fs e))
    then (match praw ss a fs e with
          | Some r -> r
          | None -> pg ss a fs e)
    else pg ss a fs e

(** val pg_cond : sdecl list -> gtab -> fn list -> sx -> string **)

let pg_cond ss a fs e =
  if isbool ss a fs e
  then pg ss a fs e
  else (match e with
        | XNum _ -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XChr _ -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XVar _ -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XDeref _ -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XIndex (_, _) -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XArith (_, _, _) -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XArrow (_, _) -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XIndexF (_, _, _) -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XDiv (_, _, _) -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XSizeof _ -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XCall (_, _, _) -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XNumT (_, _) -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XCast (_, _) -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XSize _ -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XBit (_, _, _) -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | XUn (_, _) -> (^) "(" ((^) (pg ss a fs e) " != 0)")
        | _ -> pg ss a fs e)

(** val gop : aop -> string **)

let gop = function
| AAdd -> " + "
| ASub -> " - "
| AMul -> " * "

(** val wide : sdecl list -> gtab -> fn list -> sx -> string **)

let wide ss a fs a0 =
  (^) "((" ((^) (pg ss a fs a0) ") as i64)")

(** val ginit_struct :
    sdecl list -> gtab -> fn list -> int -> string -> sx list -> string * sx
    list **)

let rec ginit_struct ss a fs fuel s es =
  (fun fO fS n -> if n=0 then fO () else fS (n-1))
    (fun _ -> ("", es))
    (fun fu ->
    match find_struct ss s with
    | Some d ->
      let go =
        let rec go l es0 =
          match l with
          | [] -> ([], es0)
          | f0 :: r ->
            (match f0 with
             | FScalar (t, f, _) ->
               (match es0 with
                | [] -> go r []
                | e :: es1 ->
                  let (ts, es2) = go r es1 in
                  ((((^) f ((^) ": " (pt ss a fs t e))) :: ts), es2))
             | FPtr (_, f) ->
               (match es0 with
                | [] -> go r []
                | e :: es1 ->
                  let (ts, es2) = go r es1 in
                  ((((^) f
                      ((^) ": " (if is_self e then "self" else pg ss a fs e))) :: ts),
                  es2))
             | FStruct (s', f) ->
               let (t, es1) = ginit_struct ss a fs fu s' es0 in
               let (ts, es2) = go r es1 in ((((^) f ((^) ": " t)) :: ts), es2)
             | FLink (_, _, _, f, _) ->
               (match es0 with
                | [] -> go r []
                | e :: es1 ->
                  let (ts, es2) = go r es1 in
                  ((((^) f
                      ((^) ": " (if is_self e then "self" else pg ss a fs e))) :: ts),
                  es2))
             | FText (_, f) ->
               (match es0 with
                | [] -> go r []
                | e :: es1 ->
                  let (ts, es2) = go r es1 in
                  ((((^) f
                      ((^) ": " (if is_self e then "self" else pg ss a fs e))) :: ts),
                  es2))
             | FArrF (t, _, f) ->
               (match es0 with
                | [] -> go r []
                | s0 :: es1 ->
                  (match s0 with
                   | XCall (_, _, vs) ->
                     let (ts, es2) = go r es1 in
                     ((((^) f ((^) ": [" ((^) (sep (pt ss a fs t) vs) "]"))) :: ts),
                     es2)
                   | _ -> go r es1))
             | FFn (_, _, f, _) ->
               (match es0 with
                | [] -> go r []
                | e :: es1 ->
                  let (ts, es2) = go r es1 in
                  ((((^) f
                      ((^) ": " (if is_self e then "self" else pg ss a fs e))) :: ts),
                  es2))
             | _ -> go r es0)
        in go
      in
      let (parts, rest) = go d.sd_fields es in
      (((^) s ((^) " { " ((^) (sepj parts) " }"))), rest)
    | None -> ("", es))
    fuel

(** val ginit : sdecl list -> gtab -> fn list -> ety -> sx list -> string **)

let ginit ss a fs t es =
  match t with
  | TyStruct s -> fst (ginit_struct ss a fs (sfuel ss) s es)
  | _ -> (match es with
          | [] -> ""
          | e :: _ -> pt ss a fs t e)

(** val region_arr : string -> ety -> string **)

let region_arr o = function
| TyInt -> gv o
| TyChar -> (^) "c_" (dots o)
| TyStruct s -> (^) "s_" ((^) (gsan s) ((^) "__" (dots o)))
| TyU32 -> (^) "u_" (dots o)
| TyI64 -> (^) "l_" (dots o)
| TyU64 -> (^) "w_" (dots o)
| TyBool -> (^) "b_" (dots o)
| TyF32 -> (^) "f_" (dots o)
| TyF64 -> (^) "d_" (dots o)
| TyI8 -> (^) "i8_" (dots o)
| TyU8 -> (^) "u8_" (dots o)
| TyI16 -> (^) "i16_" (dots o)
| TyU16 -> (^) "u16_" (dots o)

(** val gargs :
    sdecl list -> gtab -> fn list -> param list -> arg list -> string list **)

let gargs ss a fs ps args =
  flat_map (fun pa ->
    match fst pa with
    | PVal (t, _) ->
      (match snd pa with
       | AExp e -> (pt ss a fs t e) :: []
       | AName y -> (gv y) :: []
       | ANull -> "null" :: [])
    | PStruct (s, _) ->
      (match snd pa with
       | AExp e -> (pg ss a fs e) :: []
       | AName y -> obj_args ss s y
       | ANull -> "null" :: [])
    | PObjV (s, _) ->
      (match snd pa with
       | AExp e -> (pg ss a fs e) :: []
       | AName y -> obj_args ss s y
       | ANull -> "null" :: [])
    | PPool (_, _) ->
      (match snd pa with
       | AExp e -> (pg ss a fs e) :: []
       | AName y -> (gv y) :: (((^) (gv y) "__free") :: [])
       | ANull -> "null" :: [])
    | _ ->
      (match snd pa with
       | AExp e -> (pg ss a fs e) :: []
       | AName y -> (gv y) :: []
       | ANull -> "null" :: [])) (combine ps args)

(** val pdecl : gtab -> string -> ety -> string -> string **)

let pdecl a =
  let nullable = fun x ->
    match assoc a x with
    | Some g -> (match g with
                 | GPtr (n0, _) -> n0
                 | _ -> false)
    | None -> false
  in
  (fun p t init ->
  if nullable p
  then (^) "var "
         ((^) (gv p)
           ((^) ": "
             ((^) (gty t)
               ((^) "? = null;"
                 ((^) nl ((^) (gv p) ((^) " .= " ((^) init ((^) ";" nl)))))))))
  else (^) "var "
         ((^) (gv p)
           ((^) ": " ((^) (gty t) ((^) "& = " ((^) init ((^) ";" nl)))))))

(** val fail_branch : string -> string -> string **)

let fail_branch ret dr =
  (^) "if nondet_fail() {" ((^) nl ((^) dr ((^) ret ((^) nl ((^) "}" nl)))))

(** val maybe_fail : string -> string -> string **)

let maybe_fail ret dr =
  if (=) dr "" then "" else fail_branch ret dr

(** val local_text :
    sdecl list -> gtab -> fn list -> string -> string -> arg list -> string **)

let local_text ss a fs s x args =
  if (&&) (agg_ok ss s) (negb ((=) (length args) 0))
  then concat_map (fun fa ->
         match snd fa with
         | AExp e ->
           let v = gv (dot x (fst (fst fa))) in
           let t = snd (fst fa) in
           (^) "var "
             ((^) v
               ((^) ": "
                 ((^) (gty t) ((^) " = " ((^) (pt ss a fs t e) ((^) ";" nl))))))
         | _ -> "") (combine (sleaves ss s) args)
  else (^)
         (concat_map (fun pl0 ->
           let v = gv (dot x (fst pl0)) in
           (match snd pl0 with
            | KScal t ->
              let e =
                match assoc (sinits (sfuel ss) ss s) (fst pl0) with
                | Some e -> e
                | None -> XNum Zbig.zero
              in
              (^) "var "
                ((^) v
                  ((^) ": "
                    ((^) (gty t)
                      ((^) " = "
                        ((^)
                          (match e with
                           | XNum z0 -> (^) "(" ((^) (string_of_Z z0) ")")
                           | XChr z0 -> (^) "(" ((^) (string_of_Z z0) ")")
                           | XNumT (_, z0) ->
                             (^) "(" ((^) (string_of_Z z0) ")")
                           | XBool b -> if b then "true" else "false"
                           | _ -> pg ss a fs e) ((^) ";" nl))))))
            | KPtr t ->
              (^) "var " ((^) v ((^) ": " ((^) (gty t) ((^) "? = null;" nl))))
            | KBufk t ->
              (^) "var "
                ((^) v ((^) ": " ((^) (gty t) ((^) "[>..] = [];" nl))))))
           (lfs ss s))
         (if needs_init (sfuel ss) ss s
          then (^) "h_"
                 ((^) (gsan s)
                   ((^) "__init("
                     ((^)
                       (sepj
                         (app (obj_args ss s x)
                           (match find_struct ss s with
                            | Some d ->
                              (match d.sd_ctor with
                               | Some c -> gargs ss a fs c.fn_params args
                               | None -> [])
                            | None -> []))) ((^) ");" nl))))
          else "")

(** val pi_goose :
    sdecl list -> gtab -> string -> string list -> fn list -> ety list ->
    string -> string -> item -> string **)

let pi_goose ss a ret structs fs used =
  let var_t = fun x ->
    match assoc a x with
    | Some g -> (match g with
                 | GVar t -> t
                 | _ -> TyInt)
    | None -> TyInt
  in
  let ptr_t = fun x ->
    match assoc a x with
    | Some g -> (match g with
                 | GPtr (_, t) -> t
                 | _ -> TyInt)
    | None -> TyInt
  in
  let buf_t = fun x ->
    match assoc a x with
    | Some g -> (match g with
                 | GBuf t -> t
                 | _ -> TyInt)
    | None -> TyInt
  in
  let nullable = fun x ->
    match assoc a x with
    | Some g -> (match g with
                 | GPtr (n0, _) -> n0
                 | _ -> false)
    | None -> false
  in
  let fixedrec = fun o ->
    match assoc a ((^) "#fixed" o) with
    | Some _ -> true
    | None -> false
  in
  let leafk = fun t f ->
    match leaf_of ss t f with
    | Some p -> let (_, lf) = p in Some lf
    | None -> None
  in
  let fptr = fun t f ->
    match leafk t f with
    | Some l -> (match l with
                 | LS _ -> false
                 | _ -> true)
    | None -> false
  in
  let rec pi_goose0 dr dl it =
    let pl =
      let rec pl dr0 dl0 = function
      | [] -> ""
      | y :: r ->
        (match y with
         | ILocal (s, x, _) ->
           let here = drop_call ss s x in
           (^) (pi_goose0 dr0 dl0 y)
             ((^) (pl ((^) here dr0) ((^) here dl0) r) here)
         | _ -> (^) (pi_goose0 dr0 dl0 y) (pl dr0 dl0 r))
      in pl
    in
    (match it with
     | IScope o ->
       (^) "var "
         ((^) (gv o)
           ((^) ": i32[>..] = [];"
             ((^) nl
               ((^) "var c_"
                 ((^) (dots o)
                   ((^) ": u8[>..] = [];"
                     ((^) nl
                       ((^)
                         (concat_map (fun t ->
                           if existsb (ety_eqb t) used
                           then (^) "var "
                                  ((^) (region_arr o t)
                                    ((^) ": "
                                      ((^) (gty t) ((^) "[>..] = [];" nl))))
                           else "")
                           (TyU32 :: (TyI64 :: (TyU64 :: (TyBool :: (TyI8 :: (TyU8 :: (TyI16 :: (TyU16 :: [])))))))))
                         (concat_map (fun s ->
                           (^) "var s_"
                             ((^) (gsan s)
                               ((^) "__"
                                 ((^) (dots o)
                                   ((^) ": "
                                     ((^) (gsan s) ((^) "[>..] = [];" nl)))))))
                           structs)))))))))
     | IScratch o ->
       (^) "var "
         ((^) (gv o)
           ((^) ": i32[>..] = [];"
             ((^) nl
               ((^) "var c_"
                 ((^) (dots o)
                   ((^) ": u8[>..] = [];"
                     ((^) nl
                       ((^)
                         (concat_map (fun t ->
                           if existsb (ety_eqb t) used
                           then (^) "var "
                                  ((^) (region_arr o t)
                                    ((^) ": "
                                      ((^) (gty t) ((^) "[>..] = [];" nl))))
                           else "")
                           (TyU32 :: (TyI64 :: (TyU64 :: (TyBool :: (TyI8 :: (TyU8 :: (TyI16 :: (TyU16 :: [])))))))))
                         (concat_map (fun s ->
                           (^) "var s_"
                             ((^) (gsan s)
                               ((^) "__"
                                 ((^) (dots o)
                                   ((^) ": "
                                     ((^) (gsan s) ((^) "[>..] = [];" nl)))))))
                           structs)))))))))
     | IBuf (t, o) ->
       (^) "var " ((^) (gv o) ((^) ": " ((^) (gty t) ((^) "[>..] = [];" nl))))
     | IVar (t, x, e) ->
       (^) "var "
         ((^) (gv x)
           ((^) ": "
             ((^) (gty t)
               ((^) " = "
                 ((^) (pt ss a fs t e)
                   ((^) ";"
                     ((^) nl ((^) "print(" ((^) (gv x) ((^) ");" nl))))))))))
     | ISet (x, e) ->
       (^) (gv x)
         ((^) " = "
           ((^) (pt ss a fs (var_t x) e)
             ((^) ";" ((^) nl ((^) "print(" ((^) (gv x) ((^) ");" nl)))))))
     | IRead x ->
       (^) (maybe_fail ret dr)
         ((^) (gv x)
           ((^) " = "
             ((^) (nondet (var_t x))
               ((^) ";" ((^) nl ((^) "print(" ((^) (gv x) ((^) ");" nl))))))))
     | IArith (op, x, a0, b) ->
       let w =
         (^) "("
           ((^) (wide ss a fs a0) ((^) (gop op) ((^) (wide ss a fs b) ")")))
       in
       (^) "if !("
         ((^) w
           ((^) " >= -2147483648 && "
             ((^) w
               ((^) " <= 2147483647) {"
                 ((^) nl
                   ((^) dr
                     ((^) ret
                       ((^) nl
                         ((^) "}"
                           ((^) nl
                             ((^) (gv x)
                               ((^) " = "
                                 ((^) w
                                   ((^) " as i32;"
                                     ((^) nl
                                       ((^) "print("
                                         ((^) (gv x) ((^) ");" nl))))))))))))))))))
     | IPtrNull (t, p) ->
       (^) "var " ((^) (gv p) ((^) ": " ((^) (gty t) ((^) "? = null;" nl))))
     | IPtrMake (t, p, o, es) ->
       let arr =
         match assoc a o with
         | Some g -> (match g with
                      | GReg -> region_arr o t
                      | _ -> gv o)
         | None -> gv o
       in
       (^) (maybe_fail ret dr)
         (pdecl a p t ((^) arr ((^) ".push(" ((^) (ginit ss a fs t es) ")"))))
     | IPush (o, es) ->
       (^) (maybe_fail ret dr)
         ((^) (gv o)
           ((^) ".push(" ((^) (ginit ss a fs (buf_t o) es) ((^) ");" nl))))
     | IPtrAddr (t, p, o, i) ->
       pdecl a p t ((^) (gv o) ((^) "[" ((^) (pg ss a fs i) "]")))
     | IPtrCopy (t, p, q) ->
       if nullable q
       then (^) "var "
              ((^) (gv p)
                ((^) ": "
                  ((^) (gty t) ((^) "? = " ((^) (gv q) ((^) ";" nl))))))
       else pdecl a p t (gv q)
     | IPtrSet (_, p, q) -> (^) (gv p) ((^) " .= " ((^) (gv q) ((^) ";" nl)))
     | IPtrSetNull (_, p) -> (^) (gv p) ((^) " .= null;" nl)
     | IStore (p, e) ->
       (^) (gv p)
         ((^) " = "
           ((^) (pt ss a fs (ptr_t p) e)
             ((^) ";" ((^) nl ((^) "print(" ((^) (gv p) ((^) ");" nl)))))))
     | IWrite (o, i, e) ->
       (^) (gv o)
         ((^) "["
           ((^) (pg ss a fs i)
             ((^) "] = "
               ((^) (pt ss a fs (buf_t o) e)
                 ((^) ";"
                   ((^) nl
                     ((^) "print("
                       ((^) (gv o)
                         ((^) "[" ((^) (pg ss a fs i) ((^) "]);" nl)))))))))))
     | ITrunc (o, n0) ->
       (^) "assert("
         ((^) (pg ss a fs n0)
           ((^) " >= 0 && "
             ((^) (pg ss a fs n0)
               ((^) " <= "
                 ((^) (gv o)
                   ((^) ".len);"
                     ((^) nl
                       ((^) (gv o)
                         ((^) ".resize(" ((^) (pg ss a fs n0) ((^) ");" nl)))))))))))
     | IClear o -> (^) (gv o) ((^) ".clear();" nl)
     | IIf (c, t, f) ->
       (^) "if "
         ((^) (pg_cond ss a fs c)
           ((^) " {"
             ((^) nl
               ((^) (pl dr dl t)
                 ((^) "} else {" ((^) nl ((^) (pl dr dl f) ((^) "}" nl))))))))
     | IFor (k, n0, _, body0) ->
       let hd0 = fun s0 ->
         (^) "for "
           ((^) (gv k)
             ((^) ": i32 in "
               ((^) s0 ((^) ".." ((^) (pg ss a fs n0) ((^) " {" nl))))))
       in
       (match body0 with
        | [] -> (^) (hd0 "0") ((^) (pl dr "" body0) ((^) "}" nl))
        | i :: body ->
          (match i with
           | IIf (c, t, f) ->
             (match c with
              | XLt (a0, b) ->
                (match a0 with
                 | XVar k' ->
                   (match b with
                    | XNum s0 ->
                      (match t with
                       | [] ->
                         (^) (hd0 "0") ((^) (pl dr "" body0) ((^) "}" nl))
                       | i0 :: l ->
                         (match i0 with
                          | IContinue ->
                            (match l with
                             | [] ->
                               (^) (hd0 "0")
                                 ((^) (pl dr "" body0) ((^) "}" nl))
                             | i1 :: l0 ->
                               (match i1 with
                                | IContinue ->
                                  (match l0 with
                                   | [] ->
                                     (match f with
                                      | [] ->
                                        if (&&) ((=) k k') (Z.leb Zbig.one s0)
                                        then (^) (hd0 (string_of_Z s0))
                                               ((^) (pl dr "" body)
                                                 ((^) "}" nl))
                                        else (^) (hd0 "0")
                                               ((^) (pl dr "" body0)
                                                 ((^) "}" nl))
                                      | _ :: _ ->
                                        (^) (hd0 "0")
                                          ((^) (pl dr "" body0) ((^) "}" nl)))
                                   | _ :: _ ->
                                     (^) (hd0 "0")
                                       ((^) (pl dr "" body0) ((^) "}" nl)))
                                | _ ->
                                  (^) (hd0 "0")
                                    ((^) (pl dr "" body0) ((^) "}" nl))))
                          | _ ->
                            (^) (hd0 "0") ((^) (pl dr "" body0) ((^) "}" nl))))
                    | _ -> (^) (hd0 "0") ((^) (pl dr "" body0) ((^) "}" nl)))
                 | _ -> (^) (hd0 "0") ((^) (pl dr "" body0) ((^) "}" nl)))
              | _ -> (^) (hd0 "0") ((^) (pl dr "" body0) ((^) "}" nl)))
           | _ -> (^) (hd0 "0") ((^) (pl dr "" body0) ((^) "}" nl))))
     | IWhile (c, body) ->
       (^) "while "
         ((^) (pg_cond ss a fs c)
           ((^) " {" ((^) nl ((^) (pl dr "" body) ((^) "}" nl)))))
     | IArrowSet (p, f, e) ->
       if fptr (ptr_t p) f
       then (^) (gv p)
              ((^) "." ((^) f ((^) " .= " ((^) (pg ss a fs e) ((^) ";" nl)))))
       else let ft =
              match leafk (ptr_t p) f with
              | Some l -> (match l with
                           | LS t -> t
                           | _ -> TyInt)
              | None -> TyInt
            in
            (^) (gv p)
              ((^) "."
                ((^) f
                  ((^) " = "
                    ((^) (pt ss a fs ft e)
                      ((^) ";"
                        ((^) nl
                          ((^) "print("
                            ((^) (gv p) ((^) "." ((^) f ((^) ");" nl)))))))))))
     | IWriteF (o, i, f, e) ->
       if fptr (buf_t o) f
       then (^) (gv o)
              ((^) "["
                ((^) (pg ss a fs i)
                  ((^) "]."
                    ((^) f ((^) " .= " ((^) (pg ss a fs e) ((^) ";" nl)))))))
       else let ft =
              match leafk (buf_t o) f with
              | Some l -> (match l with
                           | LS t -> t
                           | _ -> TyInt)
              | None -> TyInt
            in
            (^) (gv o)
              ((^) "["
                ((^) (pg ss a fs i)
                  ((^) "]."
                    ((^) f
                      ((^) " = "
                        ((^) (pt ss a fs ft e)
                          ((^) ";"
                            ((^) nl
                              ((^) "print("
                                ((^) (gv o)
                                  ((^) "["
                                    ((^) (pg ss a fs i)
                                      ((^) "]." ((^) f ((^) ");" nl)))))))))))))))
     | IPtrField (t, q, p, f) -> pdecl a q t ((^) (gv p) ((^) "." f))
     | IPtrAddrF (t, q, o, i, f) ->
       pdecl a q t ((^) (gv o) ((^) "[" ((^) (pg ss a fs i) ((^) "]." f))))
     | ILocal (s, x, args) -> local_text ss a fs s x args
     | ICall (site, c, d, args) ->
       let target =
         match c with
         | CFree g ->
           (match find_fn fs g with
            | Some h -> Some ((h, ((^) "h_" (gsan g))), [])
            | None -> None)
         | CMeth (s, r, m) ->
           (match find_method ss s m with
            | Some h ->
              Some ((h, ((^) "h_" ((^) (gsan s) ((^) "__" m)))),
                (obj_args ss s r))
            | None -> None)
       in
       (match target with
        | Some p ->
          let (p0, this_args) = p in
          let (h, gname) = p0 in
          let ct =
            (^) gname
              ((^) "("
                ((^) (sepj (app this_args (gargs ss a fs h.fn_params args)))
                  ")"))
          in
          (match d with
           | DBool ->
             (^) "if !"
               ((^) ct
                 ((^) " {" ((^) nl ((^) dr ((^) ret ((^) nl ((^) "}" nl)))))))
           | DNone -> (^) ct ((^) ";" nl)
           | DVar (t, x) ->
             (^) "var "
               ((^) (gv x)
                 ((^) ": "
                   ((^) (gty t)
                     ((^) " = "
                       ((^) ct
                         ((^) ";"
                           ((^) nl ((^) "print(" ((^) (gv x) ((^) ");" nl))))))))))
           | DAuto x ->
             (^) "var " ((^) (gv x) ((^) " = " ((^) ct ((^) ";" nl))))
           | DSet x ->
             (^) (gv x)
               ((^) " = "
                 ((^) ct
                   ((^) ";"
                     ((^) nl ((^) "print(" ((^) (gv x) ((^) ");" nl)))))))
           | DPtr (t, p1) ->
             (^) "var "
               ((^) (gv p1)
                 ((^) ": " ((^) (gty t) ((^) "? = " ((^) ct ((^) ";" nl))))))
           | DPtrSet (_, p1) -> (^) (gv p1) ((^) " .= " ((^) ct ((^) ";" nl)))
           | DObj (st, x) ->
             (^) "let "
               ((^) (gv x)
                 ((^) "__rv = "
                   ((^) ct
                     ((^) ";"
                       ((^) nl (rv_take ss st x ((^) (gv x) "__rv") true))))))
           | DObjSet (st, x) ->
             (^) "let "
               ((^) (gv x)
                 ((^) "__rv"
                   ((^) (string_of_nat site)
                     ((^) " = "
                       ((^) ct
                         ((^) ";"
                           ((^) nl
                             (rv_take ss st x
                               ((^) (gv x) ((^) "__rv" (string_of_nat site)))
                               false)))))))))
        | None -> "")
     | IFail -> (^) dr ((^) ret nl)
     | IDivCk (m, x, a0, b) ->
       (^) "if ("
         ((^) (gv b)
           ((^) " <= (0)) {"
             ((^) nl
               ((^) dr
                 ((^) ret
                   ((^) nl
                     ((^) "}"
                       ((^) nl
                         ((^) (gv x)
                           ((^) " = "
                             ((^) (pg ss a fs (XDiv (m, a0, (XVar b))))
                               ((^) ";"
                                 ((^) nl
                                   ((^) "print(" ((^) (gv x) ((^) ");" nl))))))))))))))))
     | ILit (x, s) ->
       (^) "let "
         ((^) (gv x)
           ((^) ": u8[] = ["
             ((^) (sep string_of_Z (app (codes s) (Zbig.zero :: [])))
               ((^) "];" nl))))
     | IArr (t, x, n0, es) ->
       (^) "var "
         ((^) (gv x)
           ((^) ": "
             ((^) (gty t)
               ((^) "["
                 ((^) (string_of_nat n0)
                   ((^) "] = ["
                     ((^)
                       (sep (pt ss a fs t)
                         (app es (repeat (zero_of t) (sub n0 (length es)))))
                       ((^) "];" nl))))))))
     | IPtrLoad (t, decl, q, src) ->
       if decl
       then if load_nn ss a src
            then pdecl a q t (pg ss a fs src)
            else (^) "var "
                   ((^) (gv q)
                     ((^) ": "
                       ((^) (gty t)
                         ((^) "? = " ((^) (pg ss a fs src) ((^) ";" nl))))))
       else (^) (gv q) ((^) " .= " ((^) (pg ss a fs src) ((^) ";" nl)))
     | IBreak -> (^) dl ((^) "break;" nl)
     | IContinue -> (^) dl ((^) "continue;" nl)
     | IIsland (_, ds, os) ->
       (^) "if nondet_fail() {"
         ((^) nl
           ((^) dr
             ((^) ret
               ((^) nl
                 ((^) "}"
                   ((^) nl
                     ((^)
                       (concat_map (fun d ->
                         (^) "var "
                           ((^) (gv d)
                             ((^) ": i32 = nondet_i();"
                               ((^) nl
                                 ((^) "print(" ((^) (gv d) ((^) ");" nl)))))))
                         ds)
                       (concat_map (fun o ->
                         (^) (gv o)
                           ((^) " = nondet_i();"
                             ((^) nl
                               ((^) "print(" ((^) (gv o) ((^) ");" nl))))))
                         os))))))))
     | IRet a0 ->
       (^) dr
         ((^)
           (match a0 with
            | AExp e ->
              (^) "return "
                ((^)
                  (match assoc a "$rt" with
                   | Some g ->
                     (match g with
                      | GVar t -> pt ss a fs t e
                      | _ -> pg ss a fs e)
                   | None -> pg ss a fs e) ";")
            | AName p ->
              (match assoc a p with
               | Some g ->
                 (match g with
                  | GObj st -> (^) "return " ((^) (rv_value ss st p) ";")
                  | _ -> (^) "return " ((^) (gv p) ";"))
               | None -> (^) "return " ((^) (gv p) ";"))
            | ANull ->
              (match index 0 hmark dr with
               | Some _ -> "return;"
               | None ->
                 if (=) ret "return false;" then "return true;" else ret)) nl)
     | IObjCopy (st, a0, b) ->
       concat_map (fun ft ->
         (^) "var "
           ((^) (gv (dot a0 (fst ft)))
             ((^) ": "
               ((^) (gty (snd ft))
                 ((^) " = " ((^) (gv (dot b (fst ft))) ((^) ";" nl)))))))
         (sleaves ss st)
     | IObjSet (st, a0, b) ->
       concat_map (fun ft ->
         (^) (gv (dot a0 (fst ft)))
           ((^) " = " ((^) (gv (dot b (fst ft))) ((^) ";" nl))))
         (sleaves ss st)
     | IPool (t, o) ->
       (^) "var "
         ((^) (gv o)
           ((^) ": "
             ((^) (gty t)
               ((^) "[>..] = [];"
                 ((^) nl
                   ((^) "var "
                     ((^) (gv o) ((^) "__free: i64[>..<] = [];" nl))))))))
     | IPoolMake (t, p, o, es) ->
       let k = (^) (gv p) "__k" in
       let inr =
         (^) "assert("
           ((^) k
             ((^) " >= 0 && "
               ((^) k ((^) " < " ((^) (gv o) ((^) ".len);" nl))))))
       in
       (^) (maybe_fail ret dr)
         ((^) "var "
           ((^) k
             ((^) ": i64 = 0;"
               ((^) nl
                 ((^) "if ("
                   ((^) (gv o)
                     ((^) "__free.len > 0) {"
                       ((^) nl
                         ((^) k
                           ((^) " = "
                             ((^) (gv o)
                               ((^) "__free.pop();"
                                 ((^) nl
                                   ((^) inr
                                     ((^) (gv o)
                                       ((^) "["
                                         ((^) k
                                           ((^) "] = "
                                             ((^) (ginit ss a fs t es)
                                               ((^) ";"
                                                 ((^) nl
                                                   ((^) "} else {"
                                                     ((^) nl
                                                       ((^) (gv o)
                                                         ((^) ".push("
                                                           ((^)
                                                             (ginit ss a fs t
                                                               es)
                                                             ((^) ");"
                                                               ((^) nl
                                                                 ((^) k
                                                                   ((^) " = "
                                                                    ((^)
                                                                    (gv o)
                                                                    ((^)
                                                                    ".len - 1;"
                                                                    ((^) nl
                                                                    ((^) "}"
                                                                    ((^) nl
                                                                    ((^) inr
                                                                    (pdecl a
                                                                    p t
                                                                    ((^)
                                                                    (gv o)
                                                                    ((^) "["
                                                                    ((^) k
                                                                    "]"))))))))))))))))))))))))))))))))))))))))
     | IFree (o, a0) ->
       let v =
         match a0 with
         | AExp e -> (^) "((" ((^) (pg ss a fs e) ") as! i64)")
         | AName p -> (^) (gv o) ((^) ".index_of(" ((^) (gv p) ")"))
         | ANull -> "(-1)"
       in
       (^) "assert("
         ((^) v
           ((^) " >= 0 && "
             ((^) v
               ((^) " < "
                 ((^) (gv o)
                   ((^) ".len);"
                     ((^) nl
                       ((^) (gv o) ((^) "__free.push(" ((^) v ((^) ");" nl)))))))))))
     | IRecBuf (o, ks) ->
       (^) "var "
         ((^) (gv o)
           ((^) ": "
             ((^) (rec_ty ks)
               ((^) (if fixedrec o then "[>..]" else "..[>..]")
                 ((^) " = [];" nl)))))
     | IRecPush (o, ks, k, es) ->
       (^) (gv o)
         ((^) ".push("
           ((^) (rec_ty ks)
             ((^) "."
               ((^)
                 (match find_struct ss k with
                  | Some d ->
                    if is_nil d.sd_fields
                    then k
                    else fst (ginit_struct ss a fs (sfuel ss) k es)
                  | None -> k) ((^) ");" nl)))))
     | IForEach (site, o, ks, hs, dflt) ->
       let hn = fun j ->
         (^) "h_"
           ((^) (dots o) ((^) "__fe" ((^) (string_of_nat site) ((^) "_" j))))
       in
       let flds = fun k ->
         match find_struct ss k with
         | Some d -> d.sd_fields
         | None -> []
       in
       let prologue = fun rb k ->
         concat_map (fun fd ->
           match fd with
           | FScalar (t, f, _) ->
             (^) "var "
               ((^) (gv (dot rb f))
                 ((^) ": "
                   ((^) (gty t)
                     ((^) " = " ((^) (gv rb) ((^) "." ((^) f ((^) ";" nl))))))))
           | FText (_, f) ->
             (^) "let "
               ((^) (gv (dot rb f))
                 ((^) " .= " ((^) (gv rb) ((^) "." ((^) f ((^) ";" nl))))))
           | FArrF (_, _, f) ->
             (^) "let "
               ((^) (gv (dot rb f))
                 ((^) " .= " ((^) (gv rb) ((^) "." ((^) f ((^) ";" nl))))))
           | _ -> "") (flds k)
       in
       let editing =
         existsb (fun h ->
           (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
             "#" (snd (fst h))) hs
       in
       let epilogue = fun rb k ->
         if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
              "#" rb
         then if fixedrec o
              then if is_nil (flds k)
                   then ""
                   else (^) (gv o)
                          ((^) "__e = "
                            ((^) (rec_ty ks)
                              ((^) "."
                                ((^) k
                                  ((^) " { "
                                    ((^)
                                      (sepj
                                        (flat_map (fun fd ->
                                          match fd with
                                          | FScalar (_, f, _) ->
                                            ((^) f ((^) ": " (gv (dot rb f)))) :: []
                                          | _ -> []) (flds k)))
                                      ((^) " };" nl)))))))
              else concat_map (fun fd ->
                     match fd with
                     | FScalar (_, f, _) ->
                       (^) (gv rb)
                         ((^) "."
                           ((^) f
                             ((^) " = " ((^) (gv (dot rb f)) ((^) ";" nl)))))
                     | _ -> "") (flds k)
         else ""
       in
       let wb = fun rb ->
         (&&) (fixedrec o)
           ((fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
             "#" rb)
       in
       let fns =
         let rec fns j = function
         | [] -> ""
         | p :: r ->
           let (p0, b) = p in
           let (k, rb) = p0 in
           (^) "fn "
             ((^) (hn (string_of_nat j))
               ((^) "("
                 ((^)
                   (if is_nil (flds k)
                    then ""
                    else (^) (gv rb)
                           ((^) ": "
                             ((^) (rec_ty ks)
                               ((^) "."
                                 ((^) k
                                   ((^) (if fixedrec o then "" else "&")
                                     (if wb rb
                                      then (^) ", "
                                             ((^) (gv o)
                                               ((^) "__e: "
                                                 ((^) (rec_ty ks) "&")))
                                      else "")))))))
                   ((^) ") {"
                     ((^) nl
                       ((^) (prologue rb k)
                         ((^)
                           (if (fun s1 s2 ->
     let l1 = String.length s1 and l2 = String.length s2 in
     l1 <= l2 && String.sub s2 0 l1 = s1)
                                 "#" rb
                            then (^) "fn "
                                   ((^) (hn (string_of_nat j))
                                     ((^) "_b() {"
                                       ((^) nl
                                         ((^) (pl hmark "" b)
                                           ((^) "}"
                                             ((^) nl
                                               ((^) (hn (string_of_nat j))
                                                 ((^) "_b();" nl))))))))
                            else pl hmark "" b)
                           ((^) (epilogue rb k)
                             ((^) "}" ((^) nl (fns (Stdlib.Int.succ j) r)))))))))))
         in fns
       in
       let arms =
         let rec arms j = function
         | [] -> ""
         | p :: r ->
           let (p0, _) = p in
           let (k, rb) = p0 in
           (^)
             (if is_nil (flds k)
              then (^) k ((^) " => { " ((^) (hn (string_of_nat j)) "(); },"))
              else (^) k
                     ((^) (if fixedrec o then " " else " &")
                       ((^) (gv rb)
                         ((^) " => { "
                           ((^) (hn (string_of_nat j))
                             ((^) "("
                               ((^) (gv rb)
                                 ((^)
                                   (if wb rb
                                    then (^) ", " ((^) (gv o) "__e")
                                    else "") "); },"))))))))
             ((^) nl (arms (Stdlib.Int.succ j) r))
         in arms
       in
       let rest_kinds =
         filter (fun k -> negb (existsb (fun h -> (=) (fst (fst h)) k) hs)) ks
       in
       let dflt_fn =
         match dflt with
         | Some b ->
           (^) "fn "
             ((^) (hn "d")
               ((^) "() {" ((^) nl ((^) (pl hmark "" b) ((^) "}" nl)))))
         | None -> ""
       in
       let jn = (^) o "$j" in
       let usesj =
         (||)
           (existsb (fun h -> existsb ((=) jn) (flat_map item_names (snd h)))
             hs)
           (match dflt with
            | Some b -> existsb ((=) jn) (flat_map item_names b)
            | None -> false)
       in
       (^)
         (if usesj then (^) "var " ((^) (gv jn) ((^) ": i32 = 0;" nl)) else "")
         ((^) (fns 0 hs)
           ((^) dflt_fn
             ((^) "for "
               ((^) (if editing then "&" else "")
                 ((^) (gv o)
                   ((^) "__e in "
                     ((^) (gv o)
                       ((^) " {"
                         ((^) nl
                           ((^) "match "
                             ((^) (gv o)
                               ((^) "__e {"
                                 ((^) nl
                                   ((^) (arms 0 hs)
                                     ((^)
                                       (if is_nil rest_kinds
                                        then ""
                                        else (^) "_ => { "
                                               ((^) (hn "d")
                                                 ((^) "(); }," nl)))
                                       ((^) "}"
                                         ((^) nl
                                           ((^)
                                             (if usesj
                                              then (^) (gv jn)
                                                     ((^) " = "
                                                       ((^) (gv jn)
                                                         ((^) " + 1;" nl)))
                                              else "") ((^) "}" nl)))))))))))))))))))
     | IHRet -> (^) "return;" nl
     | IRecMark (o, m, _) ->
       (^) "let " ((^) (gv m) ((^) ": i64 = " ((^) (gv o) ((^) ".len;" nl))))
     | IRecTrunc (o, m, _) ->
       (^) "assert("
         ((^) (gv m)
           ((^) " >= 0 && "
             ((^) (gv m)
               ((^) " <= "
                 ((^) (gv o)
                   ((^) ".len);"
                     ((^) nl
                       ((^) (gv o)
                         ((^) ".resize(" ((^) (gv m) ((^) ");" nl)))))))))))
     | IRecClear (o, _) -> (^) (gv o) ((^) ".clear();" nl)
     | ICheck c -> (^) "assert(" ((^) (pg ss a fs c) ((^) ");" nl))
     | _ -> "")
  in pi_goose0

(** val print_goose_block :
    sdecl list -> gtab -> string -> string list -> fn list -> ety list ->
    string -> item list -> string **)

let rec print_goose_block ss a ret structs fs used dr = function
| [] -> ""
| y :: r ->
  (match y with
   | ILocal (s, x, _) ->
     let here = drop_call ss s x in
     (^) (pi_goose ss a ret structs fs used dr "" y)
       ((^) (print_goose_block ss a ret structs fs used ((^) here dr) r) here)
   | _ ->
     (^) (pi_goose ss a ret structs fs used dr "" y)
       (print_goose_block ss a ret structs fs used dr r))

(** val gparam : sdecl list -> param -> string list **)

let gparam ss = function
| PVal (t, x) -> ((^) "var " ((^) (gv x) ((^) ": " (gty t)))) :: []
| PRef (t, x) -> ((^) (gv x) ((^) ": " ((^) (gty t) "&"))) :: []
| PPtr (t, x) -> ((^) "var " ((^) (gv x) ((^) ": " ((^) (gty t) "?")))) :: []
| PBuf (t, x) -> ((^) (gv x) ((^) ": " ((^) (gty t) "[>..]&"))) :: []
| PStruct (s, x) ->
  map (fun pl ->
    match snd pl with
    | KScal t -> (^) (gv (dot x (fst pl))) ((^) ": " ((^) (gty t) "&"))
    | KPtr t ->
      (^) "var " ((^) (gv (dot x (fst pl))) ((^) ": " ((^) (gty t) "?")))
    | KBufk t -> (^) (gv (dot x (fst pl))) ((^) ": " ((^) (gty t) "[>..]&")))
    (lfs ss s)
| PObjV (s, x) ->
  map (fun ft ->
    (^) "var " ((^) (gv (dot x (fst ft))) ((^) ": " (gty (snd ft)))))
    (sleaves ss s)
| PFn (_, _, x) -> ((^) "var " ((^) (gv x) ": i32")) :: []
| PPool (t, x) ->
  ((^) (gv x) ((^) ": " ((^) (gty t) "[>..]&"))) :: (((^) (gv x)
                                                       "__free: i64[>..<]&") :: [])

(** val gstruct : sdecl -> string **)

let gstruct d =
  (^) "struct "
    ((^) (gsan d.sd_name)
      ((^) " { "
        ((^)
          (sepj
            (flat_map (fun fd ->
              match fd with
              | FScalar (t, f, _) -> ((^) f ((^) ": " (gty t))) :: []
              | FPtr (t, f) -> ((^) f ((^) ": " ((^) (gty t) "?"))) :: []
              | FStruct (s, f) -> ((^) f ((^) ": " (gsan s))) :: []
              | FLink (_, o, t, f, _) ->
                ((^) f
                  ((^) ": "
                    ((^) (gty t) ((^) "&<u64>" (if o then "?" else ""))))) :: []
              | FText (lt, f) ->
                ((^) f ((^) ": u8[" ((^) (gty lt) "]"))) :: []
              | FArrF (t, lt, f) ->
                ((^) f ((^) ": " ((^) (gty t) ((^) "[" ((^) (gty lt) "]"))))) :: []
              | FFn (_, _, f, _) -> ((^) f ": i32") :: []
              | _ -> []) d.sd_fields)) ((^) " }" nl))))

(** val recbufs_item : item -> string list list **)

let rec recbufs_item it =
  let rl =
    let rec rl = function
    | [] -> []
    | x :: r -> app (recbufs_item x) (rl r)
    in rl
  in
  (match it with
   | IIf (_, t, f) -> app (rl t) (rl f)
   | IFor (_, _, _, b) -> rl b
   | IWhile (_, b) -> rl b
   | IGuard (_, b) -> rl b
   | IRecBuf (_, ks) -> ks :: []
   | _ -> [])

(** val dedup_ks : string list list -> string list list **)

let rec dedup_ks = function
| [] -> []
| x :: r ->
  if existsb (fun y -> (=) (rec_ty x) (rec_ty y)) r
  then dedup_ks r
  else x :: (dedup_ks r)

(** val genum : sdecl list -> string list -> string **)

let genum ss ks =
  (^) "enum "
    ((^) (rec_ty ks)
      ((^) " {"
        ((^) nl
          ((^)
            (concat_map (fun k ->
              match find_struct ss k with
              | Some d ->
                if is_nil d.sd_fields
                then (^) k ((^) "," nl)
                else (^) k
                       ((^) " { "
                         ((^)
                           (sepj
                             (flat_map (fun fd ->
                               match fd with
                               | FScalar (t, f, _) ->
                                 ((^) f ((^) ": " (gty t))) :: []
                               | FText (lt, f) ->
                                 ((^) f ((^) ": u8[" ((^) (gty lt) "]"))) :: []
                               | FArrF (t, lt, f) ->
                                 ((^) f
                                   ((^) ": "
                                     ((^) (gty t)
                                       ((^) "[" ((^) (gty lt) "]"))))) :: []
                               | _ -> []) d.sd_fields)) ((^) " }," nl)))
              | None -> "") ks) ((^) "}" nl)))))

(** val gret : fkind -> string **)

let gret = function
| FBool -> " -> bool"
| FVal t -> (^) " -> " (gty t)
| FPtrT t -> (^) " -> " ((^) (gty t) "?")
| FObj s -> (^) " -> " (rv_name s)
| _ -> ""

(** val gtail : fn -> string **)

let gtail h =
  match h.fn_kind with
  | FBool -> (^) "return true;" nl
  | FVal _ -> (^) "return " ((^) (gv "$ret") ((^) ";" nl))
  | FPtrT _ -> (^) "return " ((^) (gv "$ret") ((^) ";" nl))
  | _ -> ""

(** val gtail_obj : sdecl list -> fn -> string **)

let gtail_obj ss h =
  match h.fn_kind with
  | FObj s ->
    (match h.fn_ret with
     | AName x -> (^) "return " ((^) (rv_value ss s x) ((^) ";" nl))
     | _ -> gtail h)
  | _ -> gtail h

(** val plain_structs : sdecl list -> string list **)

let plain_structs ss =
  map (fun s -> s.sd_name)
    (filter (fun d -> plain (sfuel ss) ss d.sd_name) ss)

(** val print_goose_fn_as :
    file -> string option -> string -> fn -> string **)

let print_goose_fn_as f this gname h =
  let ss = f.fl_structs in
  let body =
    app h.fn_body (match h.fn_kind with
                   | FObj _ -> []
                   | _ -> ret_items ss h)
  in
  let a0 =
    renull_pass ss
      (renull_pass ss (renull_pass ss (fn_gk ss this h) body) body) body
  in
  let a1 = match h.fn_kind with
           | FVal t -> ("$rt", (GVar t)) :: a0
           | _ -> a0 in
  let a =
    app
      (map (fun o -> (((^) "#fixed" o), (GVar TyBool)))
        (flat_map (marks_item false) body)) a1
  in
  let thisps =
    match this with
    | Some s -> gparam ss (PStruct (s, "this"))
    | None -> []
  in
  let ps = app thisps (flat_map (gparam ss) h.fn_params) in
  let r =
    match h.fn_kind with
    | FBool -> "return false;"
    | FPtrT _ -> "return null;"
    | _ -> "return;"
  in
  (^)
    (if match this with
        | Some s -> mrecursive (methods_of ss s) h
        | None -> recursive f.fl_fns None h
     then "checkfree recursive fn "
     else "checkfree fn ")
    ((^) gname
      ((^) "("
        ((^) (sepj ps)
          ((^) ")"
            ((^) (gret h.fn_kind)
              ((^) " {"
                ((^) nl
                  ((^)
                    (print_goose_block ss a r (plain_structs ss) f.fl_fns
                      (flat_map makes_item body) "" body)
                    ((^) (gtail_obj ss h) ((^) "}" nl))))))))))

(** val print_goose_obj : file -> sdecl -> string **)

let print_goose_obj f d =
  let ss = f.fl_structs in
  let s = d.sd_name in
  let thisps = gparam ss (PStruct (s, "this")) in
  let member_inits =
    concat_map (fun fd ->
      match fd with
      | FStruct (s', f0) ->
        if needs_init (sfuel ss) ss s'
        then (^) "h_"
               ((^) (gsan s')
                 ((^) "__init("
                   ((^) (sepj (obj_args ss s' (dot "this" f0))) ((^) ");" nl))))
        else ""
      | _ -> "") d.sd_fields
  in
  let member_drops =
    concat_map (fun fd ->
      match fd with
      | FStruct (s', f0) -> drop_call ss s' (dot "this" f0)
      | _ -> "") (rev d.sd_fields)
  in
  (^)
    (if needs_init (sfuel ss) ss s
     then (match d.sd_ctor with
           | Some c ->
             (^)
               (print_goose_fn_as f (Some s)
                 ((^) "h_" ((^) (gsan s) "__ctor")) c)
               ((^) "checkfree fn h_"
                 ((^) (gsan s)
                   ((^) "__init("
                     ((^)
                       (sepj (app thisps (flat_map (gparam ss) c.fn_params)))
                       ((^) ") {"
                         ((^) nl
                           ((^) member_inits
                             ((^) "h_"
                               ((^) (gsan s)
                                 ((^) "__ctor("
                                   ((^)
                                     (sepj
                                       (app (obj_args ss s "this")
                                         (map gv (param_names c.fn_params))))
                                     ((^) ");" ((^) nl ((^) "}" nl))))))))))))))
           | None ->
             (^) "checkfree fn h_"
               ((^) (gsan s)
                 ((^) "__init("
                   ((^) (sepj thisps)
                     ((^) ") {" ((^) nl ((^) member_inits ((^) "}" nl))))))))
     else "")
    ((^)
      (if needs_drop (sfuel ss) ss s
       then (^)
              (match d.sd_dtor with
               | Some b ->
                 print_goose_fn_as f (Some s)
                   ((^) "h_" ((^) (gsan s) "__dtor")) (dtor_fn b)
               | None -> "")
              ((^) "checkfree fn h_"
                ((^) (gsan s)
                  ((^) "__drop("
                    ((^) (sepj thisps)
                      ((^) ") {"
                        ((^) nl
                          ((^)
                            (match d.sd_dtor with
                             | Some _ ->
                               (^) "h_"
                                 ((^) (gsan s)
                                   ((^) "__dtor("
                                     ((^) (sepj (obj_args ss s "this"))
                                       ((^) ");" nl))))
                             | None -> "") ((^) member_drops ((^) "}" nl)))))))))
       else "")
      (concat_map (fun m ->
        print_goose_fn_as f (Some s)
          ((^) "h_" ((^) (gsan s) ((^) "__" m.fn_name))) m) d.sd_methods))

(** val print_goose_body : file -> string **)

let print_goose_body f =
  let ss = f.fl_structs in
  let roots =
    filter (fun h -> match h.fn_kind with
                     | FRoot -> true
                     | _ -> false) f.fl_fns
  in
  (^) "extern fn nondet_i() -> i32;"
    ((^) nl
      ((^) "extern fn nondet_fail() -> bool;"
        ((^) nl
          ((^) "extern fn nondet_u() -> u32;"
            ((^) nl
              ((^) "extern fn nondet_l() -> i64;"
                ((^) nl
                  ((^) "extern fn nondet_w() -> u64;"
                    ((^) nl
                      ((^) "extern fn nondet_b() -> bool;"
                        ((^) nl
                          ((^)
                            (concat_map gstruct
                              (filter (fun d ->
                                plain (sfuel ss) ss d.sd_name) ss))
                            ((^)
                              (concat_map (genum ss)
                                (dedup_ks
                                  (flat_map (fun h ->
                                    flat_map recbufs_item h.fn_body) f.fl_fns)))
                              ((^)
                                (concat_map (fun d -> rv_decl ss d.sd_name)
                                  (filter (fun d ->
                                    vplain (sfuel ss) ss d.sd_name) ss))
                                ((^) (concat_map (print_goose_obj f) ss)
                                  ((^)
                                    (concat_map (fun h ->
                                      print_goose_fn_as f None
                                        ((^)
                                          (match h.fn_kind with
                                           | FRoot -> "f_"
                                           | _ -> "h_") (gsan h.fn_name)) h)
                                      f.fl_fns)
                                    ((^) "fn main() {"
                                      ((^) nl
                                        ((^)
                                          (concat_map (fun h ->
                                            (^) "f_"
                                              ((^) h.fn_name
                                                ((^) "("
                                                  ((^)
                                                    (sep (fun p ->
                                                      match p with
                                                      | PVal (t, _) ->
                                                        nondet t
                                                      | _ -> "nondet_i()")
                                                      h.fn_params)
                                                    ((^) ");" nl))))) roots)
                                          ((^) "}" nl))))))))))))))))))))

(** val print_goose : file -> string **)

let print_goose f =
  let body = print_goose_body f in
  (match index 0 "rem(" body with
   | Some _ -> (^) "import std;" ((^) nl body)
   | None -> body)

(** val sx_wrap : sx -> bool **)

let rec sx_wrap = function
| XLt (a, b) -> (||) (sx_wrap a) (sx_wrap b)
| XLe (a, b) -> (||) (sx_wrap a) (sx_wrap b)
| XGt (a, b) -> (||) (sx_wrap a) (sx_wrap b)
| XGe (a, b) -> (||) (sx_wrap a) (sx_wrap b)
| XEq (a, b) -> (||) (sx_wrap a) (sx_wrap b)
| XNe (a, b) -> (||) (sx_wrap a) (sx_wrap b)
| XAnd (a, b) -> (||) (sx_wrap a) (sx_wrap b)
| XNot a -> sx_wrap a
| XLtSize (a, _) -> sx_wrap a
| XIndex (_, a) -> sx_wrap a
| XArith (_, _, _) -> true
| XIndexF (_, a, _) -> sx_wrap a
| XDiv (_, a, b) -> (||) (sx_wrap a) (sx_wrap b)
| XLtSizeof (a, _) -> sx_wrap a
| XOr (a, b) -> (||) (sx_wrap a) (sx_wrap b)
| XCall (_, _, args) -> existsb sx_wrap args
| XCast (_, a) -> sx_wrap a
| XBit (_, a, b) -> (||) (sx_wrap a) (sx_wrap b)
| XUn (neg, a) -> if neg then true else sx_wrap a
| XCond (_, c, a, b) -> (||) ((||) (sx_wrap c) (sx_wrap a)) (sx_wrap b)
| _ -> false

(** val arg_wrap : arg -> bool **)

let arg_wrap = function
| AExp e -> sx_wrap e
| _ -> false

(** val item_wrap : item -> bool **)

let rec item_wrap it =
  let lw0 =
    let rec lw0 = function
    | [] -> false
    | x :: r -> (||) (item_wrap x) (lw0 r)
    in lw0
  in
  (match it with
   | IVar (_, _, e) -> sx_wrap e
   | ISet (_, e) -> sx_wrap e
   | IArith (_, _, a, b) -> (||) (sx_wrap a) (sx_wrap b)
   | IPtrMake (_, _, _, es) -> existsb sx_wrap es
   | IPush (_, es) -> existsb sx_wrap es
   | IPtrAddr (_, _, _, i) -> sx_wrap i
   | IStore (_, e) -> sx_wrap e
   | IWrite (_, a, b) -> (||) (sx_wrap a) (sx_wrap b)
   | ITrunc (_, e) -> sx_wrap e
   | IIf (c, t, f) -> (||) ((||) (sx_wrap c) (lw0 t)) (lw0 f)
   | IFor (_, n0, _, b) -> (||) (sx_wrap n0) (lw0 b)
   | IWhile (c, b) -> (||) (sx_wrap c) (lw0 b)
   | IArrowSet (_, _, e) -> sx_wrap e
   | IWriteF (_, a, _, b) -> (||) (sx_wrap a) (sx_wrap b)
   | IPtrAddrF (_, _, _, i, _) -> sx_wrap i
   | ILocal (_, _, args) -> existsb arg_wrap args
   | ICall (_, _, _, args) -> existsb arg_wrap args
   | IDivCk (_, _, a, _) -> sx_wrap a
   | IPtrLoad (_, _, _, e) -> sx_wrap e
   | IRet a -> arg_wrap a
   | IPoolMake (_, _, _, es) -> existsb sx_wrap es
   | IFree (_, a) -> (match a with
                      | AExp e -> sx_wrap e
                      | _ -> false)
   | IRecPush (_, _, _, es) -> existsb sx_wrap es
   | IForEach (_, _, _, hs, dflt) ->
     (||)
       (let rec hb = function
        | [] -> false
        | p :: r -> let (_, b) = p in (||) (lw0 b) (hb r)
        in hb hs) (match dflt with
                   | Some b -> lw0 b
                   | None -> false)
   | _ -> false)

(** val fn_wrap : fn -> bool **)

let fn_wrap h =
  (||) (existsb item_wrap h.fn_body) (arg_wrap h.fn_ret)

(** val uses_rec : file -> bool **)

let uses_rec f =
  (||) (existsb (recursive f.fl_fns None) f.fl_fns)
    (existsb (fun d -> existsb (mrecursive d.sd_methods) d.sd_methods)
      f.fl_structs)

(** val uses_wrap : file -> bool **)

let uses_wrap f =
  (||) (existsb fn_wrap f.fl_fns)
    (existsb (fun d ->
      (||)
        ((||) (existsb fn_wrap d.sd_methods)
          (match d.sd_ctor with
           | Some c -> fn_wrap c
           | None -> false))
        (match d.sd_dtor with
         | Some b -> existsb item_wrap b
         | None -> false)) f.fl_structs)

(** val active : oname option -> int -> bool **)

let active owner o =
  match owner with
  | Some expected -> (=) expected o
  | None -> false

(** val guard_view : expr -> (oname * var) option **)

let guard_view = function
| EAnd (a, b) ->
  (match a with
   | ENot a0 ->
     (match a0 with
      | ELt (a1, b0) ->
        (match a1 with
         | EVar left_index ->
           (match b0 with
            | EConst zero0 ->
              (match b with
               | ELt (a2, b1) ->
                 (match a2 with
                  | EVar right_index ->
                    (match b1 with
                     | ELen o ->
                       if (&&) (Z.eqb zero0 Zbig.zero)
                            ((=) left_index right_index)
                       then Some (o, left_index)
                       else None
                     | _ -> None)
                  | _ -> None)
               | _ -> None)
            | _ -> None)
         | _ -> None)
      | _ -> None)
   | _ -> None)
| _ -> None

(** val condition_index_guard : expr -> (oname * var) option **)

let rec condition_index_guard condition =
  match guard_view condition with
  | Some result -> Some result
  | None ->
    (match condition with
     | EAnd (lhs, rhs) ->
       (match condition_index_guard lhs with
        | Some result -> Some result
        | None -> condition_index_guard rhs)
     | _ -> None)

(** val guarded : int option -> int -> bool **)

let guarded known index0 =
  match known with
  | Some i -> (=) i index0
  | None -> false

(** val total_expr : oname option -> int option -> expr -> bool **)

let rec total_expr owner known = function
| EConst _ -> true
| EVar _ -> true
| EAdd (a, b) -> (&&) (total_expr owner known a) (total_expr owner known b)
| ELt (a, b) -> (&&) (total_expr owner known a) (total_expr owner known b)
| ENot a -> total_expr owner known a
| EAnd (a, b) -> (&&) (total_expr owner known a) (total_expr owner known b)
| ELen o -> active owner o
| EIndex (o, i) ->
  (match i with
   | EVar index0 -> (&&) (active owner o) (guarded known index0)
   | _ -> false)
| EArith (_, a, b) ->
  (&&) (total_expr owner known a) (total_expr owner known b)
| EWrap (_, a, b) ->
  (&&) (total_expr owner known a) (total_expr owner known b)
| ELin (_, _, a) -> total_expr owner known a
| ENotNull _ -> true
| EFits (_, a, b) ->
  (&&) (total_expr owner known a) (total_expr owner known b)
| EPtrVal _ -> true
| EBin (_, a, b) -> (&&) (total_expr owner known a) (total_expr owner known b)
| EMod (_, _, a) -> total_expr owner known a
| EBits (_, a, b) ->
  (&&) (total_expr owner known a) (total_expr owner known b)
| EFl (_, a, b) -> (&&) (total_expr owner known a) (total_expr owner known b)
| _ -> false

(** val forget_index : int option -> int -> int option **)

let forget_index known changed =
  if guarded known changed then None else known

(** val merge_index : int option -> int option -> int option **)

let merge_index first second =
  match first with
  | Some index0 -> if guarded second index0 then first else None
  | None -> None

(** val learn_index : oname option -> var option -> expr -> var option **)

let learn_index owner known condition =
  match condition_index_guard condition with
  | Some p ->
    let (o, index0) = p in if active owner o then Some index0 else known
  | None -> known

(** val learn_after_false :
    oname option -> var option -> expr -> var option **)

let learn_after_false owner known = function
| ENot positive0 -> learn_index owner known positive0
| _ -> known

(** val stops : stmt -> bool **)

let rec stops = function
| SSeq (a, b) -> (||) (stops a) (stops b)
| SIf (_, a, b) -> (&&) (stops a) (stops b)
| SStop -> true
| _ -> false

(** val branch_index :
    stmt -> stmt -> int option -> int option -> int option **)

let branch_index yes no after_yes after_no =
  if stops yes
  then after_no
  else if stops no then after_yes else merge_index after_yes after_no

(** val flow_check :
    oname option -> var option -> stmt -> var option option **)

let rec flow_check owner known program =
  let ensure = fun ok after -> if ok then Some after else None in
  (match program with
   | SSkip -> Some known
   | SSeq (first, second) ->
     (match flow_check owner known first with
      | Some after -> flow_check owner after second
      | None -> None)
   | SIf (c, yes, no) ->
     (match flow_check owner (learn_index owner known c) yes with
      | Some y ->
        (match flow_check owner (learn_after_false owner known c) no with
         | Some n0 ->
           ensure (total_expr owner known c) (branch_index yes no y n0)
         | None -> None)
      | None -> None)
   | SWhile (c, body) ->
     (match flow_check owner (learn_index owner None c) body with
      | Some _ -> ensure (total_expr owner None c) None
      | None -> None)
   | SAssign (x, e) ->
     ensure (total_expr owner known e) (forget_index known x)
   | SInput x -> Some (forget_index known x)
   | SOwner (o, _, _, body) ->
     (match owner with
      | Some _ -> None
      | None -> option_map (fun _ -> None) (flow_check (Some o) None body))
   | SAlloc (_, o, e) ->
     ensure ((&&) (active owner o) (total_expr owner known e)) known
   | SCopy (_, _) -> Some known
   | SNull _ -> Some known
   | SWriteIdx (o, i, e) ->
     (match i with
      | EVar index0 ->
        ensure
          ((&&) ((&&) (active owner o) (guarded known index0))
            (total_expr owner known e)) known
      | _ -> None)
   | STruncate (o, e) ->
     ensure ((&&) (active owner o) (total_expr owner known e)) None
   | SIsland _ -> Some known
   | SStop -> Some known
   | SInputOr (x, fallback) ->
     option_map (merge_index (forget_index known x))
       (flow_check owner known fallback)
   | _ -> None)

(** val direct_check : oname option -> stmt -> bool **)

let direct_check owner program =
  match flow_check owner None program with
  | Some _ -> true
  | None -> false

(** val direct_root_check : file -> fn -> bool **)

let direct_root_check f root =
  match root.fn_kind with
  | FRoot -> direct_check None (elab_root f root)
  | _ -> true
