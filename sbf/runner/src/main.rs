// Tiny local Solana program harness. No external endpoints or filesystem keypairs.
use litesvm::LiteSVM;
use solana_account::Account;
use solana_address::Address;
use solana_instruction::{AccountMeta, Instruction};
use solana_instruction_error::InstructionError;
use solana_keypair::Keypair;
use solana_message::Message;
use solana_signer::Signer;
use solana_transaction::Transaction;
use solana_transaction_error::TransactionError;
use std::io::{self, BufRead};

fn signed(vm: &LiteSVM, payer: &Keypair, ix: Instruction) -> Transaction {
    let msg = Message::new(&[ix], Some(&payer.pubkey()));
    Transaction::new(&[payer], msg, vm.latest_blockhash())
}

fn bytes(row: &[u64]) -> Vec<u8> {
    row.iter().flat_map(|v| v.to_le_bytes()).collect()
}

fn main() {
    let paths: Vec<_> = std::env::args().skip(1).collect();
    assert_eq!(paths.len(), 2, "sbf-pairs LEAN.so SHARED_RUST.so");
    let payer = Keypair::new();
    let program = Address::new_unique();
    let addr = Address::new_unique();
    let mut vm = LiteSVM::new();
    vm.airdrop(&payer.pubkey(), 1_000_000_000).unwrap();
    let output = Account {
        lamports: vm.minimum_balance_for_rent_exemption(48),
        data: vec![0xa5; 48],
        owner: program,
        ..Default::default()
    };
    vm.set_account(addr, output.clone()).unwrap();
    let mut machines = vec![];
    for path in paths {
        let mut image = vm.clone();
        image
            .add_program(program, &std::fs::read(path).unwrap())
            .unwrap();
        machines.push(image);
    }
    let make_ix = |data| Instruction {
        program_id: program,
        accounts: vec![AccountMeta::new(addr, false)],
        data,
    };
    println!("op\tcase\taccepted\tlean_cu\tshared_rust_cu");
    let mut counts = [0; 10];
    for row in io::stdin().lock().lines() {
        let line = row.unwrap();
        let mut fields = line.split_whitespace();
        let case = fields.next().unwrap();
        let row: Vec<u64> = fields.map(|s| s.parse().unwrap()).collect();
        assert_eq!(row.len(), 16);
        let status = row[10];
        assert!(status <= 1);
        let op = row[0];
        assert!((1..=10).contains(&op));
        counts[op as usize - 1] += 1;
        let tx = signed(&vm, &payer, make_ix(bytes(&row[..10])));
        let expected = bytes(&row[10..]);
        let mut units = [0; 2];
        for (idx, image) in machines.iter().enumerate() {
            for _ in 0..3 {
                let mut trial = image.clone();
                let outcome = trial.send_transaction(tx.clone());
                if status == 0 {
                    assert_eq!(row[10..], [0; 6]);
                    let err = outcome
                        .expect_err(&format!("accepted image {idx}, op {op}, case {case}"))
                        .err;
                    assert!(
                        matches!(
                            (&err, idx),
                            (
                                TransactionError::InstructionError(
                                    0,
                                    InstructionError::Custom(_)
                                        | InstructionError::ArithmeticOverflow
                                        | InstructionError::InvalidInstructionData
                                ),
                                0
                            ) | (
                                TransactionError::InstructionError(0, InstructionError::Custom(2)),
                                1
                            )
                        ),
                        "unexpected error for image {idx}, op {op}, case {case}: {err:?}"
                    );
                    assert_eq!(trial.get_account(&addr).unwrap(), output);
                    continue;
                }
                let result = outcome
                    .unwrap_or_else(|e| panic!("image {idx}, op {op}, case {case}: {:?}", e.err));
                let observed = trial.get_account(&addr).unwrap();
                assert_eq!(observed.data, expected, "image {idx}, op {op}, case {case}");
                assert_eq!(observed.owner, program);
                assert_eq!(observed.lamports, output.lamports);
                assert!(result.compute_units_consumed > 0);
                if units[idx] == 0 {
                    units[idx] = result.compute_units_consumed;
                }
                assert_eq!(units[idx], result.compute_units_consumed);
            }
        }
        if status == 1 {
            println!("{op}\t{case}\t1\t{}\t{}", units[0], units[1]);
        } else {
            println!("{op}\t{case}\t0\t-\t-");
        }
    }
    assert!(counts.iter().all(|n| *n > 0));
    // Identical malformed envelopes must fail without changing the output.
    for image in &machines {
        for mutation in 0..5 {
            let mut trial = image.clone();
            let mut ix = make_ix(bytes(&[1, 10_000_000, 0, 200, 0, 1, 0, 0, 0, 0]));
            let mut acc = output.clone();
            match mutation {
                0 => ix.accounts.clear(),
                1 => ix.accounts[0].is_writable = false,
                2 => ix.data.truncate(79),
                3 => acc.data.truncate(40),
                _ => acc.owner = Address::new_unique(),
            }
            trial.set_account(addr, acc.clone()).unwrap();
            let tx = signed(&trial, &payer, ix);
            assert!(trial.send_transaction(tx).is_err());
            assert_eq!(trial.get_account(&addr).unwrap(), acc);
        }
    }
}
