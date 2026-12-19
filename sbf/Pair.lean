import LeanLaunch.PumpMath
import LeanAmmV2.Program

/- Offline benchmark only. Successful operations share the ten-word input
and six-word output of kernels.rt. Lean errors abort the instruction. -/
open LeanSVM Kit LeanSVM.Math
namespace Pair

@[inline] def check (ok : Bool) : SolanaM Unit :=
  SolanaM.require ok Err.invalidInstructionData

@[inline] def emit (d x y z w t : UInt64) : SolanaM Unit := do
  storeU64 d 0 1
  storeU64 d 8 x
  storeU64 d 16 y
  storeU64 d 24 z
  storeU64 d 32 w
  storeU64 d 40 t

@[noinline] def wallet (i d : Ptr) : SolanaM Unit := do
  let soft ← loadU64 i 8
  let raised ← loadU64 i 16
  let bps ← loadU64 i 24
  let paid ← loadU64 i 32
  let amount ← loadU64 i 40
  check (soft >= 10000000 && bps > 0 && bps <= 10000)
  let cap ← mulDiv64 (LeanLaunch.Creator.capBasis soft raised) bps 10000
  let left := if cap > paid then cap - paid else 0
  emit d cap left (if amount <= left then 1 else 0) 0 0

@[noinline] def claim (i d : Ptr) : SolanaM Unit := do
  let paid ← loadU64 i 8
  let raised ← loadU64 i 16
  check (raised > 0 && paid <= raised)
  let tmp ← stackAlloc 280
  storeU64 tmp LeanLaunch.lRaised raised
  storeU64 tmp LeanLaunch.lUsed (← loadU64 i 24)
  storeU64 tmp LeanLaunch.lPresale (← loadU64 i 32)
  let (tokens, back) ← LeanLaunch.shares tmp paid
  emit d tokens back 0 0 0

@[noinline] def swap (i d : Ptr) : SolanaM Unit := do
  let fee ← loadU64 i 48
  check (fee >= 500000 && fee <= 890000000)
  let (out, ni, no, lp, pf) ← LeanAmmV2.swapStep (← loadU64 i 8) (← loadU64 i 16)
    (← loadU64 i 24) (← loadU64 i 32) (← loadU64 i 40) fee
    (LeanAmmV2.Fees.protocolRate fee) (← loadU64 i 56) ((← loadU64 i 0) == 3)
  emit d out ni no lp pf

@[noinline] def add (i d : Ptr) : SolanaM Unit := do
  let (shares, a, b) ← LeanAmmV2.addStep (← loadU64 i 8) (← loadU64 i 16)
    (← loadU64 i 24) (← loadU64 i 32) (← loadU64 i 40) (← loadU64 i 48)
  emit d shares a b 0 0

@[noinline] def remove (i d : Ptr) : SolanaM Unit := do
  let (a, b) ← LeanAmmV2.removeStep (← loadU64 i 8) (← loadU64 i 16)
    (← loadU64 i 24) (← loadU64 i 32) (← loadU64 i 40) (← loadU64 i 48)
  emit d a b 0 0 0

@[noinline] def pump (i d : Ptr) : SolanaM Unit := do
  let raised ← loadU64 i 8
  let hard ← loadU64 i 16
  check (raised >= 10000000 && hard >= 10000000 && hard <= 91492610144)
  let tmp ← stackAlloc 656
  let p := LeanLaunch.Pump.params
  storeU64 tmp p 1073000000000000
  storeU64 tmp (p + 8) 30000000000
  storeU64 tmp (p + 16) 793100000000000
  storeU64 tmp (p + 24) 1000000000000000
  storeU64 tmp (p + 32) 195
  storeU64 tmp (p + 40) 30
  let budget := if raised < hard then raised else hard
  let spent ← LeanLaunch.Pump.purchase tmp budget
  let gross ← LeanLaunch.Pump.grossLimit spent
  let used := if gross < budget then gross else budget
  emit d (← loadU64 tmp LeanLaunch.lPresale) used (LeanLaunch.feeOf used) spent (raised - used)

@[noinline] def schedule (i d : Ptr) : SolanaM Unit := do
  let mode ← loadU64 i 8
  let cliff ← loadU64 i 16
  let periods ← loadU64 i 24
  let reduction ← loadU64 i 40
  let va ← loadU64 i 64
  let vfc ← loadU64 i 72
  check (mode <= 2 && cliff >= 500000 && cliff <= 890000000 && periods <= 65535)
  check (va <= 16777215 && vfc <= 16777215)
  if mode == 1 && periods > 0 then check (reduction <= cliff / periods)
  if mode == 2 then check (reduction <= 10000)
  let base ← LeanAmmV2.Fees.baseFee mode.toUInt8 cliff periods (← loadU64 i 32)
    reduction (← loadU64 i 48) (← loadU64 i 56)
  let dynamic ← LeanAmmV2.Fees.variableFee va vfc
  let rate := LeanAmmV2.Fees.lpRate base dynamic
  emit d base dynamic rate (LeanAmmV2.Fees.protocolRate rate) 0

@[noinline] def vest (i d : Ptr) : SolanaM Unit := do
  let cliff ← loadU64 i 8
  let freq ← loadU64 i 16
  let initial ← loadU64 i 24
  let per ← loadU64 i 32
  let periods ← loadU64 i 40
  let now ← loadU64 i 48
  if now >= cliff && per > 0 then
    let elapsed := LeanAmmV2.released cliff freq 0 1 periods now
    check (elapsed <= (0xffffffffffffffff - initial) / per)
  emit d (LeanAmmV2.released cliff freq initial per periods now) 0 0 0 0

-- Same checked additions as LeanAmmV2.requireCovered. The benchmark
-- takes raw balances instead of token accounts and returns each surplus.
@[inline] def surplus (i : Ptr) : SolanaM UInt64 := do
  let amount ← loadU64 i 0
  let base ← checkedAdd64 (← loadU64 i 8) (← loadU64 i 16)
  let required ← checkedAdd64 base (← loadU64 i 24)
  check (amount >= required)
  return amount - required

def entrypoint (input : Ptr) : SolanaM Unit := do
  check ((← loadU64 input 0) == 1)
  let acc := input + 8
  AccountView.requireNonDup acc
  requireWritable acc
  check ((← AccountView.dataLen acc) == 48)
  check ((← loadU64 input 10392) == 80)
  requireOwner acc (input + 10480) Err.illegalOwner
  let i := input + 10400
  let d := input + 96
  let op ← loadU64 i 0
  if op == 1 then wallet i d
  else if op == 2 then claim i d
  else if op == 3 || op == 4 then swap i d
  else if op == 5 then add i d
  else if op == 6 then remove i d
  else if op == 7 then pump i d
  else if op == 8 then schedule i d
  else if op == 9 then vest i d
  else if op == 10 then emit d (← surplus (i + 8)) (← surplus (i + 40)) 0 0 0
  else check false
end Pair
