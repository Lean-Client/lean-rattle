![Lean × Rattle on Solana](arcade/assets/header.svg)

<p align="center">
  <a href="arcade/README.md"><img width="27%" src="arcade/assets/play.svg" alt="Play Pass the Points"></a>
  &nbsp;
  <a href="arcade/benchmarks.md"><img width="27%" src="arcade/assets/quiz.svg" alt="Take the compute quiz"></a>
  &nbsp;
  <a href="backend/README.md"><img width="27%" src="arcade/assets/build.svg" alt="Build a Solana program"></a>
</p>

**Can you get a snake and a robot to split 12 points evenly in two moves?** [Play on GitHub](arcade/README.md). No install or wallet required.

Underneath the game is an experimental compiler. We built a [Solana backend for Rattle](backend/README.md), ported 14 calculations from Lean and ran both languages on the same inputs. The game uses a real Rattle program that updates two Solana accounts together.

[Case study](STUDY.md) · [Solana results](backend/results/REPORT.md) · [CPU charts](results/NATIVE.md) · [Validator replay](validator/README.md) · [19 proofs](proof/README.md)

## Pick a challenge

| Time | Try it | What to look for |
|---|---|---|
| 30 sec | [Pass the Points](arcade/README.md) | Byte has seven. Nibble has five. You can only pass two or three. |
| 2 min | [Guess the compute cost](arcade/benchmarks.md) | Which compiler wins the most head-to-head rounds? Make four guesses, then reveal the results. |
| 3 min | [Break a move](arcade/guide.md#what-if-only-one-account-approves) | See what happens when a program tries to update just one of two accounts. |
| 5 min | [Follow one swap](kernels.rt#L51-L81) | Compare the [Lean implementation](lean/Main.lean#L68-L94) with the [captured quotes](backend/examples/quote.txt). |
| 10 min | [Build a signed counter](backend/README.md#signed-counter) | Compile Rattle into sBPF and exercise it locally in LiteSVM, once the tools are installed. |

## A proof you can do in your head

Two friends split **11 indivisible tokens** in a 2:1 ratio. Each rounds their own share down. How many tokens go unclaimed? Could you ever lose two this way?

<details>
<summary>Show the answer and both machine-checked proofs</summary>

The friends get **7 and 3**, leaving one token. Each rounding loses less than one token, so the two losses add up to less than two. The leftover is an integer. It can only be zero or one.

The same argument applies to any two receipts that cover the entire positive raise. Read the theorem in [Lean](proof/Settlement.lean#L77) and [AnTT](proof/src/Lib.antt#L86), or follow the [proof replay](proof/README.md). These are mathematical models. Proving the compiled program implements them is still open.

</details>

## A swap in three builds

The input-fee swap used the following median compute units across the same 64 successful inputs. Lower is cheaper for that instruction.

| Lean via lean-svm | Shared source via Rust | Rattle MIR via LLVM |
|---:|---:|---:|
| 2,528 CU | 1,122 CU | 1,143 CU |

The result changes with the workload. On vault coverage, Lean used **71 CU** and Rattle used **142 CU**. The Rattle program also includes four validator calculations and extra runtime checks. [Compare every operation and its range](backend/results/REPORT.md) or [inspect the raw runs](backend/results/comparison.tsv).

## Build it

The compiler reads Rattle’s typed intermediate representation, emits LLVM IR and links a native Solana sBPF v3 ELF. After [setting up the pinned tools](backend/README.md#setup), try the game’s program.

```bash
./rattle-sbf doctor
./rattle-sbf test backend/examples/arcade.rt arcade/moves.txt --accounts 2
./rattle-sbf inspect build/arcade.so
```

The [game program](backend/examples/arcade.rt) is **1,384 bytes** compiled. All [24 board moves](arcade/moves.tsv) used **104 CU** each in our local VM. You can also [download the offline game](https://github.com/Lean-Client/lean-rattle/raw/refs/heads/main/arcade/play.html) for keyboard controls and a move history.

**Experimental scope.** The backend handles a subset of Rattle and one or two writable accounts. CPI, token transfers and a proof of compiler correctness remain open. The tests run locally. No funds or live cluster are needed.

[Read the full study](STUDY.md) · [Reproduce the results](REPLAY.md) · [See compiler limitations](backend/README.md#supported-programs)
