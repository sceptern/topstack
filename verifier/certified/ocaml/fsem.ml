(* The IEEE 754 meaning of the model's float operations (Core.v, [fop]), for running the
   model (tscert run) side by side with the real C++ and Goose programs. NOT trusted, and
   not needed by any proof: the theorems hold for every meaning of the float operations.
   A float is its bit pattern, as a non-negative integer (32 bits for float, 64 for double). *)
open Tscore

let of_bits64 z = Int64.float_of_bits (Zbig.to_int64 (Zbig.signed_extract z 0 64))
let to_bits64 d = Zbig.extract (Zbig.of_int64 (Int64.bits_of_float d)) 0 64
let of_bits32 z = Int32.float_of_bits (Int32.of_int (Zbig.to_int (Zbig.signed_extract z 0 32)))
let to_bits32 d = Zbig.extract (Zbig.of_int32 (Int32.bits_of_float d)) 0 32   (* rounds to single *)

let get f32 z = if f32 then of_bits32 z else of_bits64 z
let put f32 d = if f32 then to_bits32 d else to_bits64 d
let b x = if x then Zbig.one else Zbig.zero

(* the double nearest to an integer (exact below 2^53, which is all the tests use) *)
let int_to_float z = Zbig.to_float z

let wrapr lo m z = Zbig.add lo (let r = Zbig.erem (Zbig.sub z lo) m in r)

(* V70: math functions (Surface.v, [math_call]): the constant of f is -(i+1); that times x is f(x),
   or for a function of two arguments a code for f and x, which times y is f(x, y) *)
let math1 = [| "sqrt", sqrt; "exp", exp; "log", log; "log2", Float.log2; "log10", log10; "sin", sin; "cos", cos; "tan", tan; "asin", asin;
  "acos", acos; "atan", atan; "sinh", sinh; "cosh", cosh; "tanh", tanh; "cbrt", Float.cbrt; "floor", floor; "ceil", ceil;
  "trunc", Float.trunc; "round", Float.round; "fabs", Float.abs; "abs", Float.abs |]
let math2 = [| "pow", ( ** ); "atan2", Float.atan2; "fmod", Float.rem; "hypot", Float.hypot |]
let index a n = let r = ref (-1) in Array.iteri (fun i (m, _) -> if m = n then r := i) a; !r
let math_const t =
  let n = String.sub t 2 (String.length t - 2) in
  let i = index math1 n in Zbig.of_int (- (1 + (if i >= 0 then i else 100 + index math2 n)))
let math_apply f32 k y =
  let k = Zbig.sub (Zbig.neg k) Zbig.one in
  let i = Zbig.to_int (Zbig.erem k (Zbig.of_int 1000)) and x = Zbig.div k (Zbig.of_int 1000) in
  if i < 100 then put f32 ((snd math1.(i)) (get f32 y))
  else if i < 200 then Zbig.neg (Zbig.add (Zbig.mul y (Zbig.of_int 1000)) (Zbig.of_int (i + 101)))
  else put f32 ((snd math2.(i - 200)) (get f32 x) (get f32 y))

let fsem (o : fop) (x : Zbig.t) (y : Zbig.t) : Zbig.t =
  match o with
  | FLit (_, text) when text.[0] = '$' -> math_const text
  | FMul f32 when Zbig.sign x < 0 -> math_apply f32 x y
  | FLit (f32, text) -> put f32 (float_of_string text)
  | FAdd f32 -> put f32 (get f32 x +. get f32 y)     (* a float sum rounded from the double sum is exact *)
  | FSub f32 -> put f32 (get f32 x -. get f32 y)
  | FMul f32 -> put f32 (get f32 x *. get f32 y)
  | FDiv f32 -> put f32 (get f32 x /. get f32 y)
  | FNeg f32 -> put f32 (-. (get f32 x))
  | FLt f32 -> b (get f32 x < get f32 y)
  | FLe f32 -> b (get f32 x <= get f32 y)
  | FEq f32 -> b (get f32 x = get f32 y)
  | FOfInt f32 -> put f32 (int_to_float x)
  | FCvt f32 -> if f32 then to_bits32 (of_bits64 x) else to_bits64 (of_bits32 x)
  | FToInt (f32, lo, m) ->
      (* Goose's meaning; C++ converts only where the value fits (the checker's guard) *)
      let d = get f32 x in
      let d = if Float.is_nan d then 0.0 else d in
      if Float.is_integer d || Float.abs d < 1e300 then
        (match Float.classify_float d with
         | FP_infinite -> Zbig.zero
         | _ -> wrapr lo m (Zbig.of_float (Float.trunc d)))
      else Zbig.zero
