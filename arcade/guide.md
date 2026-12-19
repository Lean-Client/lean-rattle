[Home](../README.md) · [Play on GitHub](README.md) · [Take the quiz](benchmarks.md)

# Pass the Points

Byte is a robot. Nibble is a rattlesnake. They have twelve points between them, and they want six each. Whoever has more points gives the other player **two or three**.

Pick a starting board. Finish in the stated number of passes without visiting the same pair of scores twice. Each challenge has exactly one solution.

| Challenge | Byte | Nibble | Exact passes |
|---|---:|---:|---:|
| [Warm-up](README.md) | 7 | 5 | 2 |
| [Switch](boards/10.md) | 10 | 2 | 3 |
| [Long run](boards/12.md) | 12 | 0 | 6 |

On GitHub each button opens another Markdown page. Keep track of your moves or use the browser’s Back button to undo. For automatic scoring, [download play.html](https://github.com/Lean-Client/lean-rattle/raw/refs/heads/main/arcade/play.html) and open it in your browser. It works offline. Press **2** or **3** to pass, **U** to undo. Sound is optional.

## Follow a move

Start at [seven and five](README.md). If Byte passes three, the [program](../backend/examples/arcade.rt) gets these values.

| What the program sees | Words | Meaning |
|---|---|---|
| Instruction | `[7, 5, 3]` | Expected sender score, expected recipient score, amount |
| Before | `[1, 7, 1, 5]` | Each account holds a status and a score |
| After | `[1, 4, 1, 8]` | Byte has four. Nibble has eight. |

Nibble now has the higher score, so the next instruction puts Nibble’s account first. The game handles that swap. The program checks that both scores match the request and that the amount fits. The [generated entrypoint](../backend/ABI.md) checks account ownership, signatures, lengths and both result statuses.

## What if only one account approves?

The [test program](../backend/tests/split.rt) deliberately returns a successful first half and a rejected second half, then tries the reverse. Neither case changes either account. The third [test case](../backend/tests/split.txt) succeeds on both sides and writes both updates.

Try the [other failure cases](../backend/examples/arcade.txt), including a stale score and a player receiving more points than fit in a 64-bit word. The local VM also drops each signature in turn to check that the program refuses the unsigned move.

## Where the game runs

Each button follows a transition tested on a local Solana VM. No button signs anything or calls a network. The game supplies the puzzle rules about the leader, move size, repeats and number of passes. The compiled program handles the two-account update. Each fixture starts from a fresh snapshot.

[Inputs for all 24 moves](moves.txt) · [Compute units](moves.tsv) · [Program hash and ABI](program.json) · [Client example](../backend/README.md#client)

### Replay it

From the repository root with the [toolchain](../backend/README.md#setup) installed, run the following.

```bash
mkdir -p build
./rattle-sbf test backend/examples/arcade.rt arcade/moves.txt --accounts 2 > build/moves.tsv
cmp arcade/moves.tsv build/moves.tsv
./rattle-sbf test backend/tests/split.rt backend/tests/split.txt --accounts 2
```

The [full test script](../backend/test.sh) also compares the ELF hash, checks rollback and replays the original benchmark suite. No cluster connection is required.

### Make your own board

[levels.py](levels.py) enumerates the moves. [art.py](art.py) draws the sprites and sky. [render.py](render.py) builds the Markdown boards and standalone game from the same records, using [browser.in](browser.in) for the browser version. Edit the sources and regenerate the files. The checks below use Python’s standard library only.

```bash
python3 -B arcade/render.py --check
python3 -B arcade/benchmarks.py --check
```

Drop `--check` to write the generated files. If the move rules change, regenerate the input rows and replay the compiled program before refreshing the artwork.
