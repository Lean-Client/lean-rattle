# Lean × Rattle

Can a second language reproduce the arithmetic that runs Lean Fair Launch and Lean AMM v2 on Solana? This repository separates three questions.

1. **Do the amounts match?** Feed both implementations the same integers, including boundary cases. Check every output field against an independent Python oracle before measuring performance.
2. **What does compilation buy us on a CPU?** Compare optimized native executables under the same CPU, workload, input format and process limits. Report timings, binary size and build configuration.
3. **Can this run on Solana?** Compare the [target supported by Rattle](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle) with Solana's SBF runtime. Keep measurements for any separate Rust build of shared arithmetic clearly attributed to the Rust compiler.

The case study uses [Lean AMM v2](https://github.com/Lean-Client/lean-amm/tree/48b749137ba0381ee447b7d82057b6dbaf649bba/LeanAmmV2) and [Lean Fair Launch](https://github.com/Lean-Client/lean-launch/tree/6336c53035839d27d588bab7361b10e0d1a5a0bf/LeanLaunch). This is an isolated research project. No wallet or RPC access is needed. Implementation and measurement are in progress.

See the [benchmark protocol](PROTOCOL.md) for the arithmetic and comparison rules.
