#![no_std]

// Rust compatibility experiment only. The Rust compiler reads the actual
// shared .rt source. It does not import a Rattle proof or emit verified SBF.
#[allow(dead_code)]
mod math {
    include!(env!("KERNELS_RT"));

    // Dedicated dispatch keeps the off-chain validator cases out of this ELF.
    pub fn economic(v: [u64; 10]) -> [u64; 6] {
        match v[0] {
            1 => allowance(v[1], v[2], v[3], v[4], v[5]),
            2 => claim(v[1], v[2], v[3], v[4]),
            3 => swap(v, true),
            4 => swap(v, false),
            5 => add_liquidity(v),
            6 => remove_liquidity(v),
            7 => pump(v[1], v[2]),
            8 => schedule(v),
            9 => released(v),
            10 => coverage(v),
            _ => BAD,
        }
    }
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop()
    }
}

// The fixed ABI below requires one program-owned 48-byte writable account
// and 80 instruction bytes. No token access, CPI or persistent state machine.
// Only the Solana loader can call this entry point with this serialized layout.
#[no_mangle]
pub unsafe extern "C" fn entrypoint(start: *mut u8) -> u64 {
    let words = start.cast::<u64>();
    const LEN: usize = 8 + 88 + 48 + 10_240 + 8;
    if words.read() != 1
        || start.add(8).read() != 255
        || start.add(10).read() == 0
        || words.add(88 / 8).read() != 48
        || words.add(LEN / 8).read() != 80
    {
        return 1;
    }
    let args = words.add(LEN / 8 + 1);
    let program = args.add(10);
    let owner = words.add(48 / 8);
    for i in 0..4 {
        if owner.add(i).read() != program.add(i).read() {
            return 1;
        }
    }
    let v = core::array::from_fn(|n| args.add(n).read_volatile());
    let result = math::economic(v);
    if result[0] == 0 {
        return 2;
    }
    for (n, value) in result.into_iter().enumerate() {
        words.add(96 / 8 + n).write_volatile(value);
    }
    0
}
