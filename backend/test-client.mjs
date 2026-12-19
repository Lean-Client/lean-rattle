import test from 'node:test'
import assert from 'node:assert/strict'
import { buildInstruction, decodeArgs, decodeResult, encodeArgs, encodeResult, validateManifest } from './client.mjs'

const hash = 'ab'.repeat(32)
function manifest(abi = {}) {
  return {
    target: 'sbpfv3', entry: 'run', functions: 1, bytes: 1088,
    abi: { inputs: 2, outputs: 2, signer: true, stateful: true, ...abi },
    sha256: hash, source_sha256: hash, mir_sha256: hash, llvm_sha256: hash, compiler_sha256: hash,
  }
}

// Public address and constructor doubles only. No wallet, RPC or signing.
class Instruction {
  constructor(options) { Object.assign(this, options) }
}
const key = byte => ({ toBytes: () => new Uint8Array(32).fill(byte) })
const options = { TransactionInstruction: Instruction, programId: key(1), resultAccount: key(2), args: [7n, 5n] }

test('little-endian words keep all 64 bits and respect sliced input offsets', () => {
  const m = manifest({ outputs: 1 })
  const words = [0x0807060504030201n, (1n << 64n) - 1n]
  const data = encodeArgs(m, words)
  assert.deepEqual([...data], [1, 2, 3, 4, 5, 6, 7, 8, ...Array(8).fill(255)])
  assert.deepEqual(decodeArgs(m, data), words)
  const sliced = Buffer.from([99, ...data, 88]).subarray(9, 17)
  assert.deepEqual(decodeResult(m, sliced), [words[1]])
  assert.deepEqual([...encodeResult(m, [0n])], Array(8).fill(0))
})

test('word values must be u64 BigInts, with exact input and output widths', () => {
  const m = manifest({ outputs: 1 })
  for (const x of [-1n, 1n << 64n]) assert.throws(() => encodeArgs(m, [x, 0n]), RangeError)
  for (const x of [0, 2 ** 53, '0', undefined]) assert.throws(() => encodeResult(m, [x]), TypeError)
  assert.throws(() => encodeArgs(m, Array(2)), TypeError)
  for (const row of [[1n], [1n, 2n, 3n]]) assert.throws(() => encodeArgs(m, row), RangeError)
  for (const n of [7, 9]) assert.throws(() => decodeResult(m, new Uint8Array(n)), RangeError)
  assert.throws(() => decodeArgs(m, new Uint8Array(8)), RangeError)
  assert.throws(() => decodeResult(m, new Uint16Array(4)), TypeError)
})

test('invalid target, compiler metadata and impossible layouts fail before construction', () => {
  for (const patch of [{ target: 'bpf' }, { abi: null }, { entry: '' }, { functions: 0 },
    { bytes: -1 }, { compiler_sha256: 'bad' }, { sha256: undefined }]) {
    assert.throws(() => validateManifest({ ...manifest(), ...patch }))
  }
  for (const patch of [{ inputs: 0 }, { outputs: 65 }, { inputs: 1.5 }, { signer: false },
    { signer: 1 }, { stateful: 'false' }]) {
    assert.throws(() => buildInstruction(manifest(patch), options))
  }
  const wide = manifest({ inputs: 64 })
  assert.equal(encodeArgs(wide, Array(64).fill(0n)).length, 512)
})

test('one writable result account carries the exact signer policy for each mode', () => {
  for (const [signer, stateful] of [[true, true], [true, false], [false, false]]) {
    const m = manifest({ signer, stateful })
    const ix = buildInstruction(m, options)
    assert.ok(ix instanceof Instruction)
    assert.equal(ix.programId, options.programId)
    assert.deepEqual(ix.keys, [{ pubkey: options.resultAccount, isWritable: true, isSigner: signer }])
    assert.deepEqual(decodeArgs(m, ix.data), options.args)
  }
})

test('rejects signer overrides, malformed public addresses and using the program as output', () => {
  for (const patch of [{ signer: false }, { isSigner: false }, { resultAccount: key(1) },
    { resultAccount: null }, { programId: { toBytes: () => new Uint8Array(31) } }]) {
    assert.throws(() => buildInstruction(manifest(), { ...options, ...patch }))
  }
})
