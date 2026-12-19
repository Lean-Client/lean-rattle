"""Generate the entry point for a fixed-width Solana aligned-loader instruction."""

ACCOUNT_DATA = 96
REALLOC_PADDING = 10_240
MAX_WORDS = 64


def emit(inputs: int, outputs: int, signer: bool = False, stateful: bool = False) -> str:
    """Return LLVM IR calling void @rt_main(ptr out, ptr in[, ptr state]).

    Lengths count 64-bit words, including the output status. In stateful mode
    the signed account's snapshot and replacement both have outputs words.
    The loader must supply a complete aligned buffer. See ABI.md.
    """
    for name, count in (("inputs", inputs), ("outputs", outputs)):
        if type(count) is not int or not 1 <= count <= MAX_WORDS:
            raise ValueError(f"{name} must be an integer in 1..{MAX_WORDS}")
    if type(signer) is not bool:
        raise TypeError("signer must be a bool")
    if type(stateful) is not bool:
        raise TypeError("stateful must be a bool")
    if stateful and not signer:
        raise ValueError("stateful mode requires signer=True")

    # All data sizes are multiples of eight. The rent epoch follows the
    # expansion allowance and precedes the length-prefixed instruction.
    data_len = 8 * outputs
    ix_len_at = ACCOUNT_DATA + data_len + REALLOC_PADDING + 8
    ix_at = ix_len_at + 8
    program_at = ix_at + 8 * inputs

    ir = [
        "define i64 @entrypoint(ptr %base) {",
        "entry:",
        f"  %out = alloca [{outputs} x i64], align 8",
        *([f"  %state = alloca [{outputs} x i64], align 8"] if stateful else []),
        "  %addr = ptrtoint ptr %base to i64",
        "  %nonnull = icmp ne i64 %addr, 0",
        "  %low = and i64 %addr, 7",
        "  %aligned = icmp eq i64 %low, 0",
        "  %valid = and i1 %nonnull, %aligned",
        "  br i1 %valid, label %header, label %invalid",
        "header:",
    ]

    def read(name, offset, bits=64):
        ir.extend([
            f"  %{name}.addr = getelementptr i8, ptr %base, i64 {offset}",
            f"  %{name} = load volatile i{bits}, ptr %{name}.addr, align {bits // 8}",
        ])

    def check(name, offset, expected, bits=64, predicate="eq"):
        read(name, offset, bits)
        ir.extend([
            f"  %{name}.ok = icmp {predicate} i{bits} %{name}, {expected}",
            f"  br i1 %{name}.ok, label %{name}.next, label %invalid",
            f"{name}.next:",
        ])

    # Do not speculate a load past a variable-length record. In particular,
    # a duplicate account has no owner or data-length field.
    check("count", 0, 1)
    check("unique", 8, 255, 8)
    check("signed", 9, 1, 8, "eq" if signer else "ule")
    check("writable", 10, 1, 8)
    check("executable", 11, 0, 8)
    check("data.len", 88, data_len)
    check("ix.len", ix_len_at, 8 * inputs)
    for i in range(4):
        read(f"program{i}", program_at + 8 * i)
        check(f"owner{i}", 48 + 8 * i, f"%program{i}")

    # The callee receives scratch output, never the result account. Explicit
    # initialization also gives a failed status if it omits the first word.
    for i in range(outputs):
        ir.extend([
            f"  %word{i} = getelementptr i64, ptr %out, i64 {i}",
            f"  store volatile i64 0, ptr %word{i}, align 8",
        ])
    # Copy only the checked account data, never lending the kernel a pointer
    # to live state. No write to the account precedes the success branch.
    if stateful:
        for i in range(outputs):
            read(f"old{i}", ACCOUNT_DATA + 8 * i)
            ir.extend([
                f"  %snapshot{i} = getelementptr i64, ptr %state, i64 {i}",
                f"  store volatile i64 %old{i}, ptr %snapshot{i}, align 8",
            ])
    state_arg = ", ptr %state" if stateful else ""
    ir.extend([
        f"  %in = getelementptr i8, ptr %base, i64 {ix_at}",
        f"  call void @rt_main(ptr %out, ptr %in{state_arg})",
        "  %result0 = load i64, ptr %word0, align 8",
        "  %accepted = icmp ne i64 %result0, 0",
        "  br i1 %accepted, label %commit, label %rejected",
        "commit:",
    ])
    for i in range(outputs):
        if i:
            ir.append(f"  %result{i} = load i64, ptr %word{i}, align 8")
        ir.extend([
            f"  %dest{i} = getelementptr i8, ptr %base, i64 {ACCOUNT_DATA + 8 * i}",
            f"  store volatile i64 %result{i}, ptr %dest{i}, align 8",
        ])
    ir.extend([
        "  ret i64 0",
        "invalid:",
        "  ret i64 1",
        "rejected:",
        "  ret i64 2",
        "}",
    ])
    return "\n".join(ir) + "\n"
