/- Standalone arithmetic models over natural numbers. -/
namespace Settlement

-- Op 7. Invert a 5% fee with integer truncation.
def net (gross : Nat) := gross - gross / 20
def grossLimit (spent : Nat) := spent + spent / 19

theorem exactSpend (spent : Nat) : net (grossLimit spent) = spent := by
  unfold net grossLimit
  omega

theorem largestGross (spent gross : Nat) (h : net gross ≤ spent) :
    gross ≤ grossLimit spent := by
  unfold net at h
  unfold grossLimit
  omega

theorem booking (spent budget : Nat) (h : spent ≤ net budget) :
    net (min budget (grossLimit spent)) = spent := by
  unfold net at *
  unfold grossLimit
  omega

-- Ops 3 and 4. LP fees compounded into reserves are counted only once.
def compound (lp bps : Nat) := lp * bps / 10000

theorem compoundBound (lp bps : Nat) (h : bps ≤ 10000) : compound lp bps ≤ lp := by
  have := Nat.mul_le_mul_left lp h
  unfold compound
  omega

theorem feeBook (amount fee proto bps : Nat) (p : proto ≤ fee) (q : fee ≤ amount)
    (r : bps ≤ 10000) :
    amount - fee + compound (fee - proto) bps +
      (fee - proto - compound (fee - proto) bps) + proto = amount := by
  have := compoundBound (fee - proto) bps r
  omega

-- Op 10. One side, independently applicable to each vault.
def surplus (balance reserve owed proto : Nat) := balance - (reserve + owed + proto)

theorem covered (balance reserve owed proto : Nat) (h : reserve + owed + proto ≤ balance) :
    surplus balance reserve owed proto + reserve + owed + proto = balance := by
  unfold surplus
  omega

theorem overflowRejected (balance reserve owed proto : Nat)
    (h : balance ≤ 18446744073709551615) (k : 18446744073709551615 < reserve + owed + proto) :
    balance < reserve + owed + proto := by omega

-- Op 14. A valid block can accept a transaction iff all three capacities suffice.
def room (used hot : Nat) := min (50000000 - used) (20000000 - hot)

theorem fits (used hot allocated cost bytes : Nat) (h : used ≤ 50000000)
    (i : hot ≤ 20000000) (j : allocated ≤ 50000000)
    (k : cost ≤ room used hot) (l : bytes ≤ 50000000 - allocated) :
    used + cost ≤ 50000000 ∧ hot + cost ≤ 20000000 ∧ allocated + bytes ≤ 50000000 := by
  unfold room at k
  omega

theorem necessary (used hot allocated cost bytes : Nat) (h : used + cost ≤ 50000000)
    (i : hot + cost ≤ 20000000) (j : allocated + bytes ≤ 50000000) :
    cost ≤ room used hot ∧ bytes ≤ 50000000 - allocated := by
  unfold room
  omega

-- Op 2. Two receipts cover the whole raise. Either allocation may be split:
-- substitute the purchased tokens or the excess quote amount for total.
def share (paid raised total : Nat) := paid * total / raised

theorem floorBounds (n d : Nat) (h : 0 < d) :
    n / d * d ≤ n ∧ n < (n / d + 1) * d := by
  constructor
  · exact Nat.div_mul_le_self n d
  · exact (Nat.div_lt_iff_lt_mul h).mp (Nat.lt_succ_self _)

theorem splitBound (a b total : Nat) (h : 0 < a + b) :
    share a (a + b) total + share b (a + b) total ≤ total ∧
    total ≤ share a (a + b) total + share b (a + b) total + 1 := by
  let d := a + b
  let paid := share a d total + share b d total
  have ha := floorBounds (a * total) d h
  have hb := floorBounds (b * total) d h
  have eq : total * d = a * total + b * total := by rw [Nat.mul_comm, Nat.add_mul]
  have parts : paid * d = (a * total / d) * d + (b * total / d) * d := Nat.add_mul _ _ _
  constructor
  · apply Nat.le_of_mul_le_mul_right _ h
    change paid * d ≤ total * d
    omega
  · have upper : total * d < (paid + 2) * d := by
      rw [Nat.add_mul paid]
      simp only [Nat.add_mul, Nat.one_mul] at ha hb
      omega
    have : total < paid + 2 := Nat.lt_of_mul_lt_mul_right upper
    change total ≤ paid + 1
    omega

-- Ops 3 and 4. Effective reserves immediately across the curve alone.
-- netIn is after any input fee. out is before any output fee.
def curveOut (x y netIn : Nat) := netIn * y / (x + netIn)

theorem curveInvariant (x y netIn : Nat) (h : 0 < x) :
    x * y ≤ (x + netIn) * (y - curveOut x y netIn) ∧
    (x + netIn) * (y - curveOut x y netIn) < x * y + (x + netIn) := by
  let d := x + netIn
  let out := curveOut x y netIn
  have hd : 0 < d := by omega
  have floor : out * d ≤ netIn * y ∧ netIn * y < (out + 1) * d :=
    floorBounds (netIn * y) d hd
  have eq : d * y = x * y + netIn * y := Nat.add_mul _ _ _
  have within : out ≤ y := by
    apply Nat.le_of_mul_le_mul_right _ hd
    rw [Nat.mul_comm y d]
    omega
  have split : d * y = d * (y - out) + out * d := by
    rw [Nat.mul_comm out, ← Nat.mul_add, Nat.sub_add_cancel within]
  rw [Nat.add_mul, Nat.one_mul] at floor
  change x * y ≤ d * (y - out) ∧ d * (y - out) < x * y + d
  omega

-- Op 1. The point-in-time limit never decreases as the raise grows.
def walletLimit (soft raised bps : Nat) := max soft raised * bps / 10000

theorem walletMonotone (soft a b bps : Nat) (h : a ≤ b) :
    walletLimit soft a bps ≤ walletLimit soft b bps := by
  have := Nat.mul_le_mul_right bps (show max soft a ≤ max soft b by omega)
  unfold walletLimit
  omega

-- Ops 5 and 6. Hold reserves and total shares fixed across the two quotes.
theorem liquiditySpread (shares reserve supply : Nat) (h : 0 < supply) :
    shares * reserve / supply ≤ (shares * reserve + (supply - 1)) / supply ∧
    (shares * reserve + (supply - 1)) / supply ≤ shares * reserve / supply + 1 := by
  let n := shares * reserve
  let m := n + (supply - 1)
  have lo := floorBounds n supply h
  have hi := floorBounds m supply h
  have lower : n / supply < m / supply + 1 := by
    apply Nat.lt_of_mul_lt_mul_right (a := supply)
    omega
  have upper : m / supply < n / supply + 2 := by
    apply Nat.lt_of_mul_lt_mul_right (a := supply)
    simp only [Nat.add_mul, Nat.one_mul] at lo hi ⊢
    omega
  change n / supply ≤ m / supply ∧ m / supply ≤ n / supply + 1
  omega

-- Op 8. Equivalent piecewise rate written with min and saturating subtraction.
def protocol (rate : Nat) := min (rate / 2) 2500000 + (rate - 10000000) / 10

theorem protocolBound (rate : Nat) : protocol rate ≤ rate / 2 := by
  unfold protocol
  omega

-- Op 9. Once the cliff is reached, count only completed periods.
theorem vestMonotone (initial per periods a b : Nat) (h : a ≤ b) :
    initial + per * min periods a ≤ initial + per * min periods b := by
  exact Nat.add_le_add_left (Nat.mul_le_mul_left per (by omega)) initial

-- Op 11. The two modeled rent thresholds fit in a 64-bit balance.
theorem rentFits (bytes rate threshold : Nat) (h : bytes ≤ 10485760)
    (i : rate ≤ 4294967295) (j : threshold ≤ 2) :
    (bytes + 128) * rate * threshold ≤ 18446744073709551615 := by
  have bound := Nat.mul_le_mul (Nat.mul_le_mul (Nat.add_le_add_right h 128) i) j
  exact Nat.le_trans bound (by decide)

-- Op 12. Use the priority fee already computed by the client.
def charge (priority signatures : Nat) :=
  min 18446744073709551615 (priority + 5000 * signatures)

theorem chargeBound (priority signatures : Nat) (h : priority ≤ 18446744073709551615) :
    priority ≤ charge priority signatures ∧ charge priority signatures ≤ 18446744073709551615 := by
  unfold charge
  omega

-- Op 13. Hold the leader reward fixed after its wrapping and cap.
def score (reward cost : Nat) := reward * 1000000 / (cost + 1)

theorem scoreOrder (reward a b : Nat) (h : a ≤ b) : score reward b ≤ score reward a := by
  unfold score
  apply (Nat.le_div_iff_mul_le (by omega : 0 < a + 1)).mpr
  exact Nat.le_trans (Nat.mul_le_mul_left _ (Nat.add_le_add_right h 1))
    (Nat.div_mul_le_self _ _)

end Settlement
