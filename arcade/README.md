[Lean × Rattle](../README.md)  /  [Arcade](README.md)  ·  [Challenges](guide.md)  ·  [Compute quiz](benchmarks.md)

![Byte has 7 points. Nibble has 5.](assets/07.svg)

<p align="center">
<a href="boards/05.md"><img width="39%" src="assets/two.svg" alt="Pass 2 points"></a> &nbsp; <a href="boards/04.md"><img width="39%" src="assets/three.svg" alt="Pass 3 points"></a>
</p>

**Byte passes to Nibble.** The player with more points always gives away 2 or 3. Get them to six each.

Can you do it in **two moves**? Pick a button above. Each one opens the next board right here on GitHub.

[Restart](README.md) · [10–2 challenge](boards/10.md) · [12–0 challenge](boards/12.md)

<details><summary>Peek at both outcomes and their Solana compute costs</summary>

| Move | Byte after | Nibble after | LiteSVM |
|---|---:|---:|---:|
| Pass 2 | 5 | 7 | [104 CU](moves.tsv#L14) |
| Pass 3 | 4 | 8 | [104 CU](moves.tsv#L15) |

The [Rattle program](../backend/examples/arcade.rt) sees the sender first. The [test harness](../backend/vm/README.md) tried each move with both signatures, then with each signature missing. Both scores stayed unchanged when a signature was missing.

</details>

Local simulation · [How this works](guide.md) · No wallet or network transaction
