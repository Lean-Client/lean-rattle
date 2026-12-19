import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import {
  buildInstruction, decodeArgs, decodeResult, decodeResultAccounts,
  encodeArgs, encodeResult, validateManifest,
} from './client.mjs'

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

const quota = manifest({ accounts: 2, inputs: 3, outputs: 4 })
const accounts = [key(2), key(3)]
const instructionOptions = {
  TransactionInstruction: Instruction, programId: key(1),
  resultAccounts: accounts, args: [7n, 5n, 3n],
}

test('two accounts require signed state, an even total width and a supported count', () => {
  assert.deepEqual(validateManifest(manifest()), manifest().abi)
  assert.deepEqual(validateManifest(quota), quota.abi)
  for (const accounts of [0, 1, 3, -1, 2.1, '2', true, null, undefined]) {
    assert.throws(() => validateManifest(manifest({ accounts })))
  }
  for (const patch of [{ signer: false }, { stateful: false }, { stateful: false, signer: false },
    { outputs: 1 }, { outputs: 3 }, { outputs: 63 }, { outputs: 66 }]) {
    assert.throws(() => validateManifest(manifest({ accounts: 2, ...patch })))
  }
  for (const outputs of [2, 4, 64]) {
    const m = manifest({ accounts: 2, outputs })
    const perAccount = new Uint8Array(outputs * 4)
    assert.deepEqual(decodeResultAccounts(m, [perAccount, perAccount]), Array(outputs).fill(0n))
  }
})

test('quota keeps both writable signers in caller order and encodes three words', () => {
  const ix = buildInstruction(quota, instructionOptions)
  assert.deepEqual(ix.keys, accounts.map(pubkey => ({ pubkey, isWritable: true, isSigner: true })))
  assert.deepEqual(decodeArgs(quota, ix.data), [7n, 5n, 3n])
  const balances = [1n, 4n, 1n, 8n]
  const data = encodeResult(quota, balances)
  assert.deepEqual(decodeResult(quota, data), balances)
  assert.deepEqual(decodeResultAccounts(quota, [data.subarray(0, 16), data.subarray(16)]), balances)
  assert.deepEqual(decodeResultAccounts(manifest(), [data.subarray(16)]), [1n, 8n])
  for (const split of [0, 8, 15, 17, 24, 32]) {
    assert.throws(() => decodeResultAccounts(quota, [data.subarray(0, split), data.subarray(split)]))
  }
  for (const invalid of [data, [data], Array(2), [data, data, data]]) {
    assert.throws(() => decodeResultAccounts(quota, invalid))
  }
})

test('two distinct public keys are mandatory and neither can be the program', () => {
  for (const resultAccounts of [null, undefined, [], [key(2)], [key(2), key(3), key(4)],
    [key(1), key(2)], [key(2), key(1)], [key(2), key(2)], [accounts[0], accounts[0]],
    [key(2), null], Array(2), [key(2), { toBytes: () => new Uint8Array(33) }]]) {
    assert.throws(() => buildInstruction(quota, { ...instructionOptions, resultAccounts }))
  }
  for (const patch of [{ signer: false }, { isSigner: false }, { resultAccount: key(4) }]) {
    assert.throws(() => buildInstruction(quota, { ...instructionOptions, ...patch }))
  }
  assert.throws(() => buildInstruction(manifest(), { ...options, resultAccounts: accounts }))
})

test('quota fixture matches the two signed quota updates or an all-zero rejection', () => {
  const cases = readFileSync(new URL('./examples/quota.txt', import.meta.url), 'utf8').trim().split(/\r?\n/)
  const labels = new Set()
  let successes = 0
  for (const line of cases) {
    const [label, ...fields] = line.split(/\s+/)
    assert.equal(fields.length, 11, label)
    assert.ok(!labels.has(label))
    labels.add(label)
    const words = fields.map(BigInt)
    const args = words.slice(0, 3)
    const initial = words.slice(3, 7)
    const expected = words.slice(7)
    const ix = buildInstruction(quota, { ...instructionOptions, args })
    const [wantedLeft, wantedRight, amount] = decodeArgs(quota, ix.data)
    const encoded = encodeResult(quota, initial)
    const [leftVersion, left, rightVersion, right] =
      decodeResultAccounts(quota, [encoded.subarray(0, 16), encoded.subarray(16)])
    const valid = leftVersion === 1n && rightVersion === 1n && left === wantedLeft && right === wantedRight &&
      amount > 0n && left - amount >= 0n && right + amount < (1n << 64n)
    assert.deepEqual(expected, valid ? [1n, left - amount, 1n, right + amount] : Array(4).fill(0n), label)
    if (valid) {
      successes++
      assert.equal(expected[1] + expected[3], left + right, label)
    }
  }
  assert.ok(successes > 0 && successes < cases.length)
})
