"""Build a GitHub Markdown quiz from the recorded three-way CU comparison."""
import argparse
import csv
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "backend/results/comparison.tsv"
PAGE = HERE / "benchmarks.md"
BUILDS = ("Lean", "Rust", "Rattle")
FIELDS = ("lean_cu", "shared_rust_cu", "rattle_cu")
OPS = (
    "Wallet allowance", "Receipt claim", "Input-fee swap", "Output-fee swap",
    "Add liquidity", "Remove liquidity", "Pump purchase", "Fee schedule",
    "Vesting", "Vault coverage",
)


def read_samples():
    samples = {op: {} for op in range(1, len(OPS) + 1)}
    with SOURCE.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source, delimiter="\t"):
            case = row["case"]
            if case.startswith("edge-"):
                continue
            op = int(row["op"])
            costs = tuple(int(row[field]) for field in FIELDS)
            if row["accepted"] != "1" or case in samples[op] or min(costs) <= 0:
                raise ValueError(f"Unexpected comparison row {op}/{case}")
            samples[op][case] = costs
    labels = {f"sample-{i:02}" for i in range(1, 65)}
    for op, group in samples.items():
        if group.keys() != labels:
            raise ValueError(f"Expected exactly 64 matched samples for operation {op}")
    return samples


def number(x):
    return f"{x:,.1f}".removesuffix(".0")


def reveal(question, options, answer):
    return f"""## {question}

{options}

<details>
<summary>Reveal the answer</summary>

{answer}

</details>"""


def render():
    samples = read_samples()
    med = {op: tuple(map(median, zip(*group.values()))) for op, group in samples.items()}
    table = []
    for op, name in enumerate(OPS, 1):
        best = min(med[op])
        cells = [f"**{number(x)}**" if x == best else number(x) for x in med[op]]
        table.append(f"| {name} | " + " | ".join(cells) + " |")

    # Keep the answer choices meaningful if a later run changes the results.
    swap_gap = [abs(a - b) for a, b in zip(med[3], med[4])]
    liquidity_ratio = med[5][2] / med[6][2]
    peak_case, peak_row = max(samples[8].items(), key=lambda item: item[1][0])
    peak_ratio = peak_row[0] / med[8][0]
    wins = [0, 0, 0]
    for group in samples.values():
        for row in group.values():
            if row.count(min(row)) == 1:
                wins[row.index(min(row))] += 1
    if (len(set(swap_gap)) != 3 or round(liquidity_ratio, 2) in (0.5, 1)
            or round(peak_ratio) in (2, 20) or wins.count(max(wins)) != 1 or sum(wins) != 640):
        raise ValueError("Review the quiz choices for the new benchmark results")
    gaps = " · ".join(f"**{number(n)} CU**" for n in sorted(swap_gap))
    leader = wins.index(max(wins))
    questions = [
        reveal(
            "1. How far apart are the two Rattle swap medians?",
            gaps,
            f"**{number(swap_gap[2])} CU.** The input-fee swap used {number(med[3][2])} CU "
            f"at the median and the output-fee swap used {number(med[4][2])}. The other two "
            f"choices are the gaps for Rust ({number(swap_gap[1])}) and Lean ({number(swap_gap[0])}). "
            "Both Rattle paths use the [same swap function](../kernels.rt#L51-L80). "
            "Each direction had its own batch of inputs, so the gap alone cannot tell us "
            "the cost of moving the fee.",
        ),
        reveal(
            "2. In Rattle, how much compute does adding liquidity take compared with removing it?",
            f"**0.50×** · **1.00×** · **{liquidity_ratio:.2f}×**",
            f"**{liquidity_ratio:.2f}×.** The medians were {number(med[5][2])} and {number(med[6][2])} CU. "
            "[Adding liquidity](../kernels.rt#L83-L108) works out "
            "how many shares each side can cover, picks the smaller number, then calculates "
            "both deposits. Removing liquidity starts with a known share count.",
        ),
        reveal(
            f"3. Lean’s fee schedule had a median of {number(med[8][0])} CU. How high did one sample go?",
            f"**2× the median** · **20×** · **{peak_ratio:.0f}×**",
            f"**About {peak_ratio:.0f}×.** `{peak_case}` took {peak_row[0]:,} CU. "
            "The [fee schedule](../kernels.rt#L131-L160) mixes fixed, linear and exponential rules. "
            "The exponential rule loops over the bits of the period count and rounds after "
            "each multiplication. A single median hides that spread.",
        ),
        reveal(
            "4. Which build used the fewest CU most often across all 640 matchups?",
            "**Lean** · **Rust** · **Rattle**",
            f"**{BUILDS[leader]}**, with {wins[leader]} wins. Each input gets one vote. "
            + " · ".join(f"{label} **{n}**" for label, n in zip(BUILDS, wins))
            + ". The ten operations get equal weight here. A different mix could change the order.",
        ),
    ]
    return "\n\n".join([
        "[Play the game](README.md) · [Home](../README.md)",
        "# Guess the compute cost",
        "Four guesses. One point each. Pick an answer before you open the reveal.",
        "Solana counts work in **compute units (CU)**. We ran the same inputs through three "
        "builds in LiteSVM, a local Solana simulator. Lower numbers mean less compute for that instruction.",
        *questions,
        "## The scorecard",
        "Median CU for 64 successful samples per operation. **Bold** marks the lowest median in each row.",
        "\n".join(["| Operation | Lean | Rust | Rattle |", "|---|---:|---:|---:|", *table]),
        "## Reading the results",
        "Lean used lean-svm. Rust and Rattle started with [the same source](../kernels.rt). "
        "Rust used Solana’s rustc. Rattle used its own frontend and an experimental LLVM backend. "
        "The Rattle build handles 14 operations and includes extra runtime checks. The other two "
        "handle 10, so dispatch and validation also affect the totals.",
        "These measurements cover isolated calculations, including reading inputs and writing "
        "results. For a compute budget, check the [observed ranges](../backend/results/REPORT.md) "
        "and test the inputs you expect to use.",
        "[Raw measurements](../backend/results/comparison.tsv) · [Lean source](../sbf/Pair.lean) · "
        "[Rust adapter](../sbf/adapter.rs) · [Replay the benchmark](../backend/BENCHMARK.md)",
    ]) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if benchmarks.md is stale")
    args = parser.parse_args()
    data = render().encode("utf-8")
    if args.check:
        if not PAGE.exists() or PAGE.read_bytes() != data:
            parser.error("Run python3 arcade/benchmarks.py to refresh benchmarks.md")
    else:
        PAGE.write_bytes(data)
