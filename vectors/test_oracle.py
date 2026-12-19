"""Offline reference checks. Run with python3 -B vectors/test_oracle.py."""
import unittest

from oracle import HARD_MAX, REJECT, U64, oracle


class OracleChecks(unittest.TestCase):
    def test_router_quotes(self):
        # Lean-Client/lean-amm@84e3b1b tests/fixtures/router-v2.json
        # Reserves from the captured pool at slot 481607431. Fees in B.
        a, b, vb = 943_541_840_472_176, 5_174_829_672, 86_482_952_088
        pools = {3: (b, a, vb, 0), 4: (a, b, 0, vb)}
        for op, amount, received, charged, protocol in (
            (4, 1_000_000_000, 97_093, 49, 25),
            (3, 10_000_000, 102_879_125_346, 5_000, 2_500),
            (4, 500_000_000_000, 48_521_129, 24_273, 12_137),
            (3, 13_000_000, 133_738_488_295, 6_500, 3_250),
        ):
            ok, out, _, _, lp, fee = oracle((op, *pools[op], amount, 500_000, 0))
            self.assertEqual((ok, out, lp + fee, fee), (1, received, charged, protocol))
        for op in pools:
            self.assertEqual(oracle((op, *pools[op], 1, 500_000, 0)), REJECT)

    def test_pump_settlement(self):
        # Lean-Client/lean-launch@6336c53 web/test/replay-fair-launch.mjs
        self.assertEqual(oracle((7, 100_000_000_000, HARD_MAX)),
                         (1, 793_100_000_000_000, 91_492_610_144,
                          4_574_630_507, 86_917_979_637, 8_507_389_856))
        # tests/src/pump.rs replay_settlement exercises two one-lamport
        # increases that neither buy more tokens nor increase the fee.
        for extra in range(3):
            self.assertEqual(oracle((7, 10_763_157_894 + extra, HARD_MAX)),
                             (1, 268_249_999_999_999, 10_763_157_894,
                              538_157_894, 10_225_000_000, extra))

    def test_wallet_and_claim(self):
        self.assertEqual(oracle((1, 10_000_000, 15_000_000, 200, 299_999, 2)),
                         (1, 300_000, 1, 0, 0, 0))
        self.assertEqual(oracle((2, 2, 3, 1, 5)), (1, 3, 1, 0, 0, 0))
        self.assertEqual(oracle((2, U64, U64, 0, U64)), (1, U64, U64, 0, 0, 0))
        self.assertEqual(oracle((2, 1, 0, 0, 1)), REJECT)

    def test_liquidity_rounding(self):
        self.assertEqual(oracle((5, 5, 6, 10, 11, 7, 3)), (1, 3, 5, 5, 0, 0))
        self.assertEqual(oracle((6, 3, 10, 11, 7, 4, 4)), (1, 4, 4, 0, 0, 0))
        self.assertEqual(oracle((6, 3, 10, 11, 7, 5, 4)), REJECT)
        self.assertEqual(oracle((5, U64, 1, 1, 1, 2, 0)), REJECT)

    def test_fees_and_vesting(self):
        # A pre-activation clock counts all periods in Fees.baseFee.
        self.assertEqual(oracle((8, 2, 20_000_000, 2, 10, 5000, 100, 99, 1, 1)),
                         (1, 5_000_000, 1, 5_000_001, 2_500_000, 0))
        self.assertEqual(oracle((9, 100, 10, 4, 5, 10, 129)), (1, 14, 0, 0, 0, 0))
        self.assertEqual(oracle((9, 100, 0, U64, 1, 1, 100)), REJECT)

    def test_solvency(self):
        self.assertEqual(oracle((10, 9, 7, 1, 1, 11, 5, 3, 1)), (1, 0, 2, 0, 0, 0))
        self.assertEqual(oracle((10, 9, 7, 1, 1, U64, U64, 0, 1)), REJECT)

    def test_rent(self):
        self.assertEqual(oracle((11, 10, 165, 9, 165, 2575, 1)),
                         (1, 754_475, 754_475, 1, 0, 0))
        self.assertEqual(oracle((11, 10, 165, 9, 744, 2575, 1)),
                         (1, 754_475, 2_245_400, 0, 0, 0))

    def test_budget(self):
        self.assertEqual(oracle((12, 0, 200_000, 1, 32_768, 18, 2)),
                         (1, 200_000, 1, 4, 10_004, 0))
        self.assertEqual(oracle((12, 1, 200_000, 0, 32_768, 18, 2)),
                         (1, 200_000, 0, 18, 10_018, 0))
        # The source rounds in UInt64 after checking the price product.
        cutoff = 13_176_245_766_935
        self.assertEqual(oracle((12, 0, 1_400_000, 1, 32_768, cutoff, 1)),
                         (1, 1_400_000, 1, 0, 5000, 0))
        self.assertEqual(oracle((12, 0, 1_400_000, 1, 32_768, cutoff + 1, 1)),
                         (1, 1_400_000, 1, U64, U64, 0))

    def test_leader(self):
        self.assertEqual(oracle((13, 1, 0, 0, 0, 0, 0, 0, 32_769, 0)),
                         (1, 736, 3_392_130, 0, 0, 0))
        self.assertEqual(oracle((13, 1, 0, 0, 0, 0, 0, 0, 1, U64)),
                         (1, 728, 3_427_983, 0, 0, 0))
        self.assertEqual(oracle((14, 49_999_999, 0, 19_999_999, 1, 0)),
                         (1, 1, 50_000_000, 0, 20_000_000, 0))
        self.assertEqual(oracle((14, 49_999_999, 0, 20_000_000, 1, 0)),
                         (1, 0, 50_000_000, 0, 20_000_001, 0))


if __name__ == "__main__":
    unittest.main()
