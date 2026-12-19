; Linker fixture for a 10-word instruction with 6-word output.
; Input: [ignored, a, b, denominator, ...]. Output: [1, floor(a*b/d), ...].
target datalayout = "e-m:e-p:64:64-i64:64-n32:64-S128"
target triple = "sbf"

define internal void @rt_main(ptr %out, ptr %in) {
entry:
  %a.ptr = getelementptr i64, ptr %in, i64 1
  %b.ptr = getelementptr i64, ptr %in, i64 2
  %d.ptr = getelementptr i64, ptr %in, i64 3
  %a = load i64, ptr %a.ptr, align 8
  %b = load i64, ptr %b.ptr, align 8
  %d = load i64, ptr %d.ptr, align 8
  %reject = icmp eq i64 %d, 0
  br i1 %reject, label %end, label %divide
divide:
  %a128 = zext i64 %a to i128
  %b128 = zext i64 %b to i128
  %den128 = zext i64 %d to i128
  %prod = mul i128 %a128, %b128
  %quot = udiv i128 %prod, %den128
  %overflow = icmp ugt i128 %quot, 18446744073709551615
  br i1 %overflow, label %end, label %write
write:
  %small = trunc i128 %quot to i64
  %dest = getelementptr i64, ptr %out, i64 1
  store i64 %small, ptr %dest, align 8
  store i64 1, ptr %out, align 8
  br label %end
end:
  ret void
}
