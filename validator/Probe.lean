import Solana.Leader

/- Synthetic inputs for the upstream client. All arithmetic decisions below
   are delegated to Solana.Leader and Solana.Bank from the pinned checkout. -/

namespace Probe
abbrev Args := Nat → UInt64

def flag (b : Bool) : UInt64 := if b then 1 else 0

def bytes (size : Nat) (v : UInt8 := 0) : ByteArray := ⟨Array.replicate size v⟩

def rent (r : Args) : Array UInt64 :=
  let bank := Bank.create default
  let threshold := if r 6 == 1 then 0x3FF0000000000000 else 0x4000000000000000
  let rentData := (Bank.u64 (r 5) ++ Bank.u64 threshold).push 50
  let sysvars := { bank.machine.sysvars with rent := rentData }
  let bank := { bank with machine := { bank.machine with sysvars } }
  let before := (r 2).toNat
  let after := (r 4).toNat
  #[1, Bank.minimumBalance bank before, Bank.minimumBalance bank after,
    flag (Bank.rentAllowed bank (r 1) before (r 3) after), 0, 0]

def config (limit loaded heap fee : UInt64) : ByteArray :=
  let data := Wire.putU64 (Wire.putU32 .empty 31) fee
  Wire.putU32 (Wire.putU32 (Wire.putU32 data limit) loaded) heap

def ix (tag : UInt8) (x : UInt64) (pos : Nat) : Tx.Compiled :=
  let data := ByteArray.empty.push tag
  ⟨pos, .empty, if tag == 3 then Wire.putU64 data x else Wire.putU32 data x⟩

def budget (r : Args) : IO (Array UInt64) := do
  let v1 := r 1 == 1
  let n := (r 6).toNat
  let keys := ((Array.range n).map fun i => bytes 32 (i + 1).toUInt8).push Sbpf.computeBudgetProgram
  let instructions := if v1 then #[] else
    #[ix 1 (r 4) n, ix 2 (r 2) n, ix 3 (r 5) n, ix 4 (r 3) n]
  let cfg := if v1 then config (r 2) (r 3) (r 4) (r 5) else ByteArray.empty
  let m : Tx.Message := ⟨v1, n, 0, 1, keys, bytes 32, instructions, #[], v1, cfg⟩
  let b := Bank.budget m m.keys
  if b.error != "" then return #[0, 0, 0, 0, 0, 0]
  -- An empty bank reaches fee computation but cannot debit a payer.
  let tx : Tx.Transaction := ⟨Array.replicate n (bytes 64), m, .empty, ""⟩
  let receipt := (Bank.create default).process tx false
  unless receipt.error == "AccountNotFound" && !receipt.charged do
    throw <| IO.userError s!"Unexpected bank outcome: {receipt.error}"
  return #[1, b.limit, b.loadedLimit, b.priority, receipt.fee, 0]

def ranking (r : Args) : Array UInt64 := Id.run do
  let signers := (r 1).toNat
  let writes := (r 5).toNat
  let n := max signers writes
  let keys := (Array.range n).map fun i => bytes 32 (i + 1).toUInt8
  let keys := keys ++ #[Bank.ed25519Program, Bank.secp256k1Program, Bank.secp256r1Program]
  -- The cost model reads just the first count byte and the data length.
  let mut instructions : Array Tx.Compiled := #[]
  for j in [:2] do
    if r (j + 2) != 0 then
      instructions := instructions.push ⟨n+j, .empty, ByteArray.empty.push (r (j + 2)).toUInt8⟩
  let left := (r 6).toNat - instructions.size
  if left > 0 then
    let data := (ByteArray.empty.push (r 4).toUInt8) ++ bytes (left - 1)
    instructions := instructions.push ⟨n+2, .empty, data⟩
  let cfg := config (r 7) (r 8) 32768 (r 9)
  let m : Tx.Message :=
    ⟨true, signers, signers - writes, 3, keys, bytes 32, instructions, #[], true, cfg⟩
  let tx : Tx.Transaction := ⟨#[], m, .empty, ""⟩
  return #[1, Leader.cost tx (r 7) (r 8), Leader.priority tx, 0, 0, 0]

def capacity (r : Args) : Array UInt64 :=
  let c : Leader.Costs := ⟨r 1, r 2, #[11, 22, 33], #[0, r 3, Leader.accountUnits]⟩
  -- A new account, a cold one and the hottest touched one. The full account
  -- at 33 is deliberately absent from this write set.
  let accounts := #[44, 11, 22]
  let fits := c.fits (r 4) (r 5) accounts
  let next := c.add (r 4) (r 5) accounts
  #[1, flag fits, next.total, next.allocated, next.units[1]!, 0]

end Probe

def main : IO Unit := do
  let input ← (← IO.getStdin).readBinToEnd
  let mut output := ByteArray.empty
  for i in [:input.size / 80] do
    let r := fun j => Wire.u64 input (80 * i + 8 * j)
    let fields ← match r 0 with
      | 11 => pure (Probe.rent r)
      | 12 => Probe.budget r
      | 13 => pure (Probe.ranking r)
      | 14 => pure (Probe.capacity r)
      | _ => throw (IO.userError "Unsupported selector")
    for x in fields do output := Wire.putU64 output x
  (← IO.getStdout).write output
