// Native CPU control. Preserve the Lean 4.36.0 Option UInt64 ABI.
#include <lean/lean.h>
#include <stdint.h>

#ifndef __SIZEOF_INT128__
#error "This optional control requires a compiler with unsigned 128-bit integers."
#endif

lean_object *study_wide_mul_div(uint64_t a, uint64_t b, uint64_t den, uint8_t up) {
    if (den == 0) {
        return lean_box(0); // none
    }

    // With M = 2^64 - 1, M*M + M - 1 = 2^128 - 2^64 - 1.
    // The widened product and the optional ceiling adjustment both fit.
    __uint128_t numerator = (__uint128_t)a * b;
    if (up) {
        numerator += den - 1;
    }
    const __uint128_t quotient = numerator / den;
    if (quotient > UINT64_MAX) {
        return lean_box(0);
    }
    lean_object *some = lean_alloc_ctor(1, 1, 0);
    lean_ctor_set(some, 0, lean_box_uint64((uint64_t)quotient));
    return some;
}
