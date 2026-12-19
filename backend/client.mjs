// Fixed-width ABI for artifacts produced by rattle-sbf build/test.
// Checks the manifest's shape. Use a trusted build and independently match
// the image to the intended program ID before relying on its contents.
export function validateManifest(manifest) {
  if (manifest?.target !== 'sbpfv3' || typeof manifest.entry !== 'string' ||
      !/^[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z_][A-Za-z0-9_]*)*$/.test(manifest.entry)) {
    throw new TypeError('Expected an sbpfv3 build manifest with a named entry')
  }
  for (const key of ['functions', 'bytes']) {
    if (!Number.isSafeInteger(manifest[key]) || manifest[key] < 1) {
      throw new RangeError(`Invalid manifest ${key}`)
    }
  }
  for (const key of ['sha256', 'source_sha256', 'mir_sha256', 'llvm_sha256', 'compiler_sha256']) {
    if (typeof manifest[key] !== 'string' || !/^[0-9a-f]{64}$/.test(manifest[key])) {
      throw new TypeError(`Invalid manifest ${key}`)
    }
  }
  const { inputs, outputs, signer, stateful, accounts } = manifest.abi ?? {}
  for (const width of [inputs, outputs]) {
    if (!Number.isInteger(width) || width < 1 || width > 64) {
      throw new RangeError('ABI widths must be integers from 1 to 64')
    }
  }
  if (typeof signer !== 'boolean' || typeof stateful !== 'boolean' || (stateful && !signer)) {
    throw new TypeError('Invalid ABI flags. Stateful instructions require a signer')
  }
  const abi = { inputs, outputs, signer, stateful }
  if ('accounts' in manifest.abi) {
    if (accounts !== 2) throw new RangeError('Expected two accounts or an omitted account count')
    if (!signer || !stateful) throw new TypeError('Two accounts require signed stateful instructions')
    if (outputs % 2 !== 0) throw new RangeError('Two accounts require an even output width')
    abi.accounts = accounts
  }
  return Object.freeze(abi)
}

function encode(width, words) {
  if (!Array.isArray(words) || words.length !== width) {
    throw new RangeError(`Expected ${width} words`)
  }
  const data = new Uint8Array(width * 8)
  const view = new DataView(data.buffer)
  for (let i = 0; i < width; i++) {
    const value = words[i]
    if (typeof value !== 'bigint') throw new TypeError(`Word ${i} must be a bigint`)
    if (value < 0n || value > 0xffff_ffff_ffff_ffffn) throw new RangeError(`Word ${i} exceeds u64 range`)
    view.setBigUint64(i * 8, value, true)
  }
  return data
}

function decode(width, data) {
  if (!(data instanceof Uint8Array)) throw new TypeError('Expected Uint8Array or Buffer')
  if (data.byteLength !== width * 8) throw new RangeError(`Expected ${width * 8} bytes`)
  const view = new DataView(data.buffer, data.byteOffset, data.byteLength)
  return Array.from({ length: width }, (_, i) => view.getBigUint64(i * 8, true))
}

export const encodeArgs = (manifest, words) => encode(validateManifest(manifest).inputs, words)
export const decodeArgs = (manifest, bytes) => decode(validateManifest(manifest).inputs, bytes)
export const encodeResult = (manifest, words) => encode(validateManifest(manifest).outputs, words)
export const decodeResult = (manifest, bytes) => decode(validateManifest(manifest).outputs, bytes)

// Preserve account order and reject uneven splits, even if the total matches.
export function decodeResultAccounts(manifest, data) {
  const { outputs, accounts = 1 } = validateManifest(manifest)
  if (!Array.isArray(data) || data.length !== accounts) {
    throw new RangeError(`Expected data for ${accounts} result accounts`)
  }
  const words = []
  for (let i = 0; i < accounts; i++) words.push(...decode(outputs / accounts, data[i]))
  return words
}

function publicBytes(key) {
  const bytes = key?.toBytes?.()
  if (!(bytes instanceof Uint8Array) || bytes.length !== 32) throw new TypeError('Expected a web3 PublicKey')
  return bytes
}

// Example with an injected @solana/web3.js v1 constructor and the parsed
// counter.json build manifest. resultAccount is the public key of a writable,
// program-owned account with 8 * manifest.abi.outputs bytes. Its signature
// is required when manifest.abi.signer is true. No private material is used.
//
// const ix = buildInstruction(manifest, {
//   TransactionInstruction, programId, resultAccount, args: [7n, 5n]
// })
//
// For arcade.json use resultAccounts: [left, right], args: [7n, 5n, 3n].
// Both accounts must sign. Each holds half of the declared output words.
export function buildInstruction(manifest, options) {
  const { inputs, signer, accounts = 1 } = validateManifest(manifest)
  const { TransactionInstruction, programId, args } = options
  if ('signer' in options || 'isSigner' in options) throw new TypeError('Signer policy comes from the manifest')
  let results
  if (accounts === 2) {
    const { resultAccounts } = options
    if ('resultAccount' in options || !Array.isArray(resultAccounts) || resultAccounts.length !== 2) {
      throw new TypeError('Provide resultAccounts with exactly two public keys')
    }
    results = [resultAccounts[0], resultAccounts[1]]
  } else {
    if ('resultAccounts' in options) throw new TypeError('Provide a single resultAccount')
    results = [options.resultAccount]
  }
  const program = publicBytes(programId)
  const addresses = results.map(publicBytes)
  for (const result of addresses) {
    if (program.every((byte, i) => byte === result[i])) throw new RangeError('Result account must differ from program')
  }
  if (accounts === 2 && addresses[0].every((byte, i) => byte === addresses[1][i])) {
    throw new RangeError('Result accounts must be distinct')
  }
  const bytes = encode(inputs, args)
  return new TransactionInstruction({
    programId,
    keys: results.map(pubkey => ({ pubkey, isWritable: true, isSigner: signer })),
    data: typeof Buffer === 'undefined' ? bytes : Buffer.from(bytes),
  })
}
