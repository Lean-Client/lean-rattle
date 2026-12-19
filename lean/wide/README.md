# Optional CPU control for widened arithmetic

Run `./lean/wide/build.sh` from the study root with Lean 4.36.0 installed. Use the resulting `build/lean-wide` with the same binary fixtures and runner as `build/lean-native`.

The script copies [Main.lean](../Main.lean) into the ignored build directory and adds one line, `@[extern "study_wide_mul_div"]`, above `Study.mulDiv`. Lean retains the original arbitrary-precision definition. The generated native program calls [a C implementation](mul_div.c) using unsigned 128-bit arithmetic. The script checks for that call in the generated C. Both native builds use `leanc -O3`. Input decoding, dispatch, other arithmetic, repetition order and output stay unchanged.

For nonzero denominators, the product plus the optional ceiling adjustment fits in 128 bits even with all inputs at their maximum. The C implementation returns `none` for a zero denominator or a quotient above the UInt64 maximum. It keeps the original boxed `Option UInt64` representation, including allocation on success.

A timing difference estimates the effect of replacing this one helper, including the change in intermediate allocations, division implementation and native call boundary. Other uses of Lean `Nat` remain. The C routine is trusted code outside Lean's proof checker. Agreement on a finite test set does not prove the binding correct or establish a Solana compute-unit cost.
