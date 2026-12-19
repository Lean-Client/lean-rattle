/- Native arithmetic benchmark. Each row evaluates one operation, independent of
   account layouts, signatures and transfers. A rejected row has six zero words. -/
namespace Study

structure Row where
  op : UInt64
  a : UInt64
  b : UInt64
  c : UInt64
  d : UInt64
  e : UInt64
  f : UInt64
  g : UInt64
  h : UInt64
  i : UInt64
  deriving Inhabited

structure Result where
  ok : UInt64
  a : UInt64
  b : UInt64
  c : UInt64
  d : UInt64
  e : UInt64

def reject : Result := ⟨0, 0, 0, 0, 0, 0⟩

@[inline] def accept (a : UInt64) (b c d e : UInt64 := 0) : Result :=
  ⟨1, a, b, c, d, e⟩

@[inline] def narrow (n : Nat) : Option UInt64 :=
  if n < UInt64.size then some n.toUInt64 else none

@[inline] def add (a b : UInt64) : Option UInt64 :=
  let s := a + b
  if s < a then none else some s

-- Widen both operands before multiplication. The ceiling adjustment also
-- fits 128 bits even when all three arguments are the largest 64-bit word.
def mulDiv (a b den : UInt64) (up : Bool := false) : Option UInt64 := do
  guard (den != 0)
  let prod := a.toNat * b.toNat
  let num := if up then prod + (den - 1).toNat else prod
  narrow (num / den.toNat)

-- Fair Launch wallet-cap preview and finalized receipt shares.
def wallet (soft raised bps contributed requested : UInt64) : Option Result := do
  guard (soft >= 10000000 && bps > 0 && bps <= 10000)
  let limit ← mulDiv (max soft raised) bps 10000
  let left := limit - min limit contributed
  return accept limit left (if requested <= left then 1 else 0)

def claim (contribution raised accepted purchased : UInt64) : Option Result := do
  guard (raised > 0 && contribution <= raised && accepted <= raised)
  let tokens ← mulDiv contribution purchased raised
  let refund ← mulDiv contribution (raised - accepted) raised
  return accept tokens refund

-- AMM v2 swap. The protocol share is part of the total fee. Each rate
-- is rounded up independently before the LP compounding split.
def protocolRate (rate : UInt64) : UInt64 :=
  if rate < 5000000 then rate / 2
  else if rate <= 10000000 then 2500000
  else 2500000 + (rate - 10000000) / 10

def feeInRange (rate : UInt64) : Bool := rate >= 500000 && rate <= 890000000

def swap (onInput : Bool) (resIn resOut virtIn virtOut netIn rate comp : UInt64) :
    Option Result := do
  guard (feeInRange rate && comp <= 10000)
  let x ← add resIn virtIn
  let y ← add resOut virtOut
  guard (x > 0 && y > 0)
  let curve (amount : UInt64) : Option UInt64 := do
    let gross ← mulDiv amount y (← add x amount)
    guard (gross > 0 && gross < resOut)
    return gross
  let basis ← if onInput then some netIn else curve netIn
  let total ← mulDiv basis rate 1000000000 true
  let proto ← mulDiv basis (protocolRate rate) 1000000000 true
  guard (proto <= total && total < basis)
  let lp := total - proto
  let compound ← mulDiv lp comp 10000
  let net := basis - total
  if onInput then
    let out ← curve net
    let newIn ← add resIn (← add net compound)
    return accept out newIn (resOut - out) (lp - compound) proto
  else
    let newOut ← add (resOut - basis) compound
    return accept net (← add resIn netIn) newOut (lp - compound) proto

def deposit (nA nB resA resB liq minL : UInt64) : Option Result := do
  guard (liq > 0 && (resA > 0 || resB > 0))
  let shares (n res : UInt64) :=
    if res == 0 then some 0xffffffffffffffff else mulDiv n liq res
  let dl := min (← shares nA resA) (← shares nB resB)
  guard (dl > 0 && dl >= minL)
  let payA ← mulDiv dl resA liq true
  let payB ← mulDiv dl resB liq true
  guard (payA <= nA && payB <= nB)
  return accept dl payA payB

def withdraw (dl resA resB liq minA minB : UInt64) : Option Result := do
  guard (dl > 0 && dl <= liq)
  let outA ← mulDiv dl resA liq
  let outB ← mulDiv dl resB liq
  guard (outA >= minA && outB >= minB)
  return accept outA outB

-- Pump Fair Launch. This fixed curve snapshot includes both fee rates.
namespace Pump
abbrev vt : UInt64 := 1073000000000000
abbrev vs : UInt64 := 30000000000
abbrev real : UInt64 := 793100000000000
abbrev protocol : UInt64 := 195
abbrev creator : UInt64 := 30

def cost (base : UInt64) : Option UInt64 := do
  let globalFee ← mulDiv base protocol 10000 true
  let creatorFee ← mulDiv base creator 10000 true
  add (← add base globalFee) creatorFee

def price (amount : UInt64) : Option UInt64 := do
  guard (amount > 0 && amount <= real)
  let base ← mulDiv vs amount (vt - amount)
  cost (← add base 1)

def purchase (net : UInt64) : Option (UInt64 × UInt64) := do
  let full ← price real
  if net >= full then return (real, full)
  let raw ← mulDiv net 10000 (10000 + protocol + creator)
  guard (raw > 2)
  -- The two independent ceilings can each overshoot by one lamport.
  let first := if (← cost raw) <= net then raw else raw - 1
  let q := if (← cost first) <= net then first else first - 1
  let ceil ← mulDiv q vt (← add q vs) true
  guard (ceil > 1)
  let tokens := ceil - 1
  let spent ← price tokens
  guard (spent <= net && net - spent <= 2)
  return (tokens, spent)

def book (raised hard : UInt64) : Option Result := do
  guard (raised >= 10000000 && hard >= 10000000 && hard <= 91492610144)
  let budget := min raised hard
  let (tokens, spent) ← purchase (budget - budget / 20)
  let used := min budget (← add spent (spent / 19))
  guard (spent <= used && used - spent == used / 20)
  return accept tokens used (used / 20) spent (raised - used)
end Pump

-- AMM v2 fees. Round down at each multiplication in the fixed-point power.
abbrev scale : UInt64 := 1000000000000000000

def decay (cliff reduction periods : UInt64) : Option UInt64 := do
  let mut factor := (10000 - reduction) * 100000000000000
  let mut acc := scale
  let mut p := periods
  for _ in [:16] do -- the caller bounds periods to 16 bits
    if p == 0 then break
    if (p &&& 1) == 1 then acc ← mulDiv acc factor scale
    factor ← mulDiv factor factor scale
    p := p >>> 1
  mulDiv cliff acc scale

def schedule (mode cliff periods freq reduction activation now va vfc : UInt64) :
    Option Result := do
  guard (mode <= 2 && feeInRange cliff && periods <= 65535 && va <= 16777215 && vfc <= 16777215)
  if mode == 1 then guard (reduction.toNat * periods.toNat <= cliff.toNat)
  if mode == 2 then guard (reduction <= 10000)
  let base ← if mode == 0 || freq == 0 then some cliff else do
    let k := if now < activation then periods else min periods ((now - activation) / freq)
    if mode == 1 then some (cliff - k * reduction) else decay cliff reduction k
  let variablePart ← mulDiv (va * va) vfc 100000000000 true
  let rate := min 890000000 (← add base variablePart)
  return accept base variablePart rate (protocolRate rate)

def released (cliff freq atCliff per periods now : UInt64) : Option Result := do
  if now < cliff then return accept 0
  let k := if freq == 0 then periods else min periods ((now - cliff) / freq)
  return accept (← narrow (atCliff.toNat + k.toNat * per.toNat))

def excess (balance reserve owed proto : UInt64) : Option UInt64 := do
  let total ← add (← add reserve owed) proto
  guard (balance >= total)
  return balance - total

-- Client arithmetic on already parsed transaction and bank fields.
namespace Client
abbrev max32 : UInt64 := 0xffffffff
abbrev max64 : UInt64 := 0xffffffffffffffff
abbrev maxUnits : UInt64 := 1400000
abbrev maxLoad : UInt64 := 67108864

def rent (oldBalance oldBytes newBalance newBytes rate threshold : UInt64) : Option Result := do
  guard (oldBytes <= 10485760 && newBytes <= 10485760 && rate <= max32)
  guard (threshold == 1 || threshold == 2)
  let minimum (bytes : UInt64) := (bytes + 128) * rate * threshold
  let before := minimum oldBytes
  let after := minimum newBytes
  let unchanged := oldBalance > 0 && oldBalance < before &&
    oldBytes == newBytes && newBalance <= oldBalance
  let allowed := newBalance == 0 || newBalance >= after || unchanged
  return accept before after (if allowed then 1 else 0)

def budget (v1 requested loaded heap priceOrFee signatures : UInt64) : Option Result := do
  guard (v1 <= 1 && requested <= max32 && loaded <= max32 && (v1 == 1 || loaded != 0))
  guard (heap >= 32768 && heap <= 262144 && heap % 1024 == 0)
  guard (signatures > 0 && signatures <= 65535)
  let limit := min requested maxUnits
  -- Keep Bank.budget's wrapping rounding adjustment, then saturate the
  -- signature fee addition separately. V1 carries a direct fee in lamports.
  let priority := if v1 == 1 then priceOrFee
    else if priceOrFee > max64 / maxUnits then max64
    else (priceOrFee * limit + 999999) / 1000000
  let fee := (add priority (5000 * signatures)).getD max64
  return accept limit (min loaded maxLoad) priority fee

def ranking (signers ed k1 r1 writes dataBytes units loaded priority : UInt64) : Option Result := do
  guard (signers > 0 && signers <= 12 && ed <= 16320 && k1 <= 16320 && r1 <= 16320)
  guard (writes <= 64 && units <= maxUnits && loaded <= maxLoad)
  let signatureCost := 720 * signers + 2400 * ed + 6690 * k1 + 4800 * r1
  let pageCost := max 8 (((loaded + 32767) / 32768) * 8)
  let cost := signatureCost + 300 * writes + (min dataBytes 65535) / 4 + units + pageCost
  -- The leader caps the reward after wrapping the sum to 64 bits.
  let reward := min 0xffffffffff (priority + 2500 * (signers + ed + k1 + r1))
  return accept cost (reward * 1000000 / (cost + 1))

def capacity (used allocated hot txCost txAlloc : UInt64) : Option Result := do
  guard (used <= 50000000 && allocated <= 50000000 && hot <= 20000000)
  guard (txCost <= max32 && txAlloc <= max32)
  let total := used + txCost
  let size := allocated + txAlloc
  let peak := hot + txCost
  let fits := total <= 50000000 && size <= 50000000 && peak <= 20000000
  return accept (if fits then 1 else 0) total size peak
end Client

def runRow (r : Row) : Option Result := do
  match r.op with
  | 1 => wallet r.a r.b r.c r.d r.e
  | 2 => claim r.a r.b r.c r.d
  | 3 | 4 => swap (r.op == 3) r.a r.b r.c r.d r.e r.f r.g
  | 5 => deposit r.a r.b r.c r.d r.e r.f
  | 6 => withdraw r.a r.b r.c r.d r.e r.f
  | 7 => Pump.book r.a r.b
  | 8 => schedule r.a r.b r.c r.d r.e r.f r.g r.h r.i
  | 9 => released r.a r.b r.c r.d r.e r.f
  | 10 =>
    let x ← excess r.a r.b r.c r.d
    let y ← excess r.e r.f r.g r.h
    return accept x y
  | 11 => Client.rent r.a r.b r.c r.d r.e r.f
  | 12 => Client.budget r.a r.b r.c r.d r.e r.f
  | 13 => Client.ranking r.a r.b r.c r.d r.e r.f r.g r.h r.i
  | 14 => Client.capacity r.a r.b r.c r.d r.e
  | _ => none

-- Decode once. In benchmark mode rerun every kernel on every pass.
def readWord (data : ByteArray) (offset : Nat) : UInt64 := Id.run do
  let mut w : UInt64 := 0
  for i in [:8] do
    w := w ||| (data[offset + i]!.toUInt64 <<< (8 * i).toUInt64)
  return w

def readRow (data : ByteArray) (offset : Nat) : Row :=
  let get := fun i => readWord data (offset + 8 * i)
  ⟨get 0, get 1, get 2, get 3, get 4, get 5, get 6, get 7, get 8, get 9⟩

def putWord (data : ByteArray) (w : UInt64) : ByteArray := Id.run do
  let mut buf := data
  for i in [:8] do
    buf := buf.push (w >>> (8 * i).toUInt64).toUInt8
  return buf

def evaluate (rows : Array Row) (passes : Nat) : ByteArray := Id.run do
  let mut sum : UInt64 := 0
  let mut out := ByteArray.emptyWithCapacity (if passes == 1 then rows.size * 48 else 8)
  for pass in [:passes] do
    for i in [:rows.size] do
      let r := (runRow rows[(i + pass) % rows.size]!).getD reject
      if passes == 1 then
        for w in [r.ok, r.a, r.b, r.c, r.d, r.e] do out := putWord out w
      else
        sum := sum + r.ok + r.a + r.b + r.c + r.d + r.e
  return if passes == 1 then out else putWord out sum
end Study

open Study

def main : IO Unit := do
  let input ← (← IO.getStdin).readBinToEnd
  if input.size < 16 then throw <| IO.userError "missing benchmark header"
  let passes := (readWord input 0).toNat
  let n := (readWord input 8).toNat
  if passes == 0 || n == 0 || n > 4096 || input.size != 16 + 80 * n then
    throw <| IO.userError "invalid benchmark input"
  let mut rows := Array.emptyWithCapacity n
  for i in [:n] do rows := rows.push (readRow input (16 + i * 80))
  (← IO.getStdout).write (evaluate rows passes)
