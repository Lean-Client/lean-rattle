// No RPC, filesystem wallets or persistent accounts. Every trial starts from
// an unmodified snapshot and uses the exact same transaction as its repeats.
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

const USAGE: &str =
    "usage: backend/vm/run.sh PROGRAM.so INPUT_COUNT OUTPUT_COUNT [--signer [--stateful]] < fixtures.txt";

fn bytes(row: &[u64]) -> Vec<u8> {
    row.iter().flat_map(|v| v.to_le_bytes()).collect()
}

fn rejected(code: u32) -> TransactionError {
    TransactionError::InstructionError(0, InstructionError::Custom(code))
}

struct Harness {
    vm: LiteSVM,
    program: Address,
    payer: Keypair,
    result: Keypair,
    original: Account,
    signer: bool,
}

impl Harness {
    fn new(path: &str, outputs: usize, signer: bool) -> Self {
        let program = Address::new_unique();
        let payer = Keypair::new();
        let result = Keypair::new();
        let mut vm = LiteSVM::new();
        vm.add_program(program, &std::fs::read(path).expect("cannot read the ELF"))
            .expect("LiteSVM program loading failed");
        vm.airdrop(&payer.pubkey(), 1_000_000_000).unwrap();
        let original = Account {
            lamports: vm.minimum_balance_for_rent_exemption(8 * outputs),
            data: vec![0xa5; 8 * outputs],
            owner: program,
            rent_epoch: u64::MAX, // rent-exempt fixture
            ..Default::default()
        };
        vm.set_account(result.pubkey(), original.clone()).unwrap();
        Self {
            vm,
            program,
            payer,
            result,
            original,
            signer,
        }
    }

    fn instruction(&self, data: Vec<u8>) -> Instruction {
        Instruction {
            program_id: self.program,
            accounts: vec![AccountMeta::new(self.result.pubkey(), self.signer)],
            data,
        }
    }

    fn signed(&self, ix: Instruction) -> Transaction {
        let sign_result = ix.accounts.iter().any(|a| a.is_signer);
        let msg = Message::new(&[ix], Some(&self.payer.pubkey()));
        let hash = self.vm.latest_blockhash();
        if sign_result {
            Transaction::new(&[&self.payer, &self.result], msg, hash)
        } else {
            Transaction::new(&[&self.payer], msg, hash)
        }
    }

    fn test_row(&self, case: &str, args: &[u64], prior: &[u64], expected: &[u64]) -> Option<u64> {
        let tx = self.signed(self.instruction(bytes(args)));
        let success = expected[0] != 0;
        let mut before = self.original.clone();
        if !prior.is_empty() {
            before.data = bytes(prior);
            // Check that a missing result signature fails for these exact
            // instructions and previously stored bytes, including valid updates.
            let mut unsigned = self.vm.clone();
            unsigned
                .set_account(self.result.pubkey(), before.clone())
                .unwrap();
            let mut ix = self.instruction(bytes(args));
            ix.accounts[0].is_signer = false;
            let err = unsigned
                .send_transaction(self.signed(ix))
                .expect_err("stateful operation accepted without result signer")
                .err;
            assert_eq!(err, rejected(1), "case {case}: unsigned state update");
            assert_eq!(
                unsigned.get_account(&self.result.pubkey()).unwrap(),
                before,
                "case {case}: missing rollback after unsigned update"
            );
        }
        let mut after = before.clone();
        if success {
            after.data = bytes(expected);
        } else {
            assert!(
                expected.iter().all(|&x| x == 0),
                "case {case}: rejected fixture must be entirely zero"
            );
        }
        let mut units = None;
        for _ in 0..3 {
            let mut trial = self.vm.clone();
            if !prior.is_empty() {
                trial
                    .set_account(self.result.pubkey(), before.clone())
                    .unwrap();
            }
            let outcome = trial.send_transaction(tx.clone());
            let consumed = if success {
                outcome
                    .unwrap_or_else(|e| panic!("case {case}: {:?}", e.err))
                    .compute_units_consumed
            } else {
                let failure = outcome.expect_err("rejected fixture was accepted");
                assert_eq!(failure.err, rejected(2), "case {case}: wrong rejection");
                failure.meta.compute_units_consumed
            };
            assert!(consumed > 0);
            assert_eq!(
                *units.get_or_insert(consumed),
                consumed,
                "case {case}: unstable CU"
            );
            let actual = trial.get_account(&self.result.pubkey()).unwrap();
            assert_eq!(
                actual.data.len(),
                after.data.len(),
                "case {case}: result length"
            );
            assert_eq!(
                actual, after,
                "case {case}: output or account state mismatch"
            );
        }
        if success {
            units
        } else {
            None
        }
    }

    fn malformed(&self, inputs: usize) {
        // A well-formed but unsuccessful operation would return code 2. Require
        // code 1 so a bad envelope cannot slip through to the arithmetic.
        for mutation in 0..(7 + usize::from(self.signer)) {
            let mut trial = self.vm.clone();
            let mut ix = self.instruction(vec![0; 8 * inputs]);
            let mut acc = self.original.clone();
            match mutation {
                0 => ix.accounts.clear(),
                1 => ix.accounts.push(ix.accounts[0].clone()),
                2 => ix.accounts[0].is_writable = false,
                3 => ix.data.truncate(ix.data.len() - 1),
                4 => ix.data.push(0),
                5 => acc.data.truncate(acc.data.len() - 1),
                6 => acc.owner = Address::new_unique(),
                7 => ix.accounts[0].is_signer = false,
                _ => unreachable!(),
            }
            trial
                .set_account(self.result.pubkey(), acc.clone())
                .unwrap();
            let tx = self.signed(ix);
            let failure = trial
                .send_transaction(tx)
                .expect_err("malformed envelope accepted");
            assert_eq!(
                failure.err,
                rejected(1),
                "malformed envelope {mutation}: wrong rejection"
            );
            assert_eq!(
                trial.get_account(&self.result.pubkey()).unwrap(),
                acc,
                "malformed envelope {mutation}: missing rollback"
            );
        }
    }
}

fn main() {
    let argv: Vec<_> = std::env::args().skip(1).collect();
    let (signer, stateful) = match argv.as_slice() {
        [_, _, _] => (false, false),
        [_, _, _, flag] if flag == "--signer" => (true, false),
        [_, _, _, flag, state] if flag == "--signer" && state == "--stateful" => (true, true),
        _ => {
            eprintln!("{USAGE}");
            std::process::exit(2);
        }
    };
    let count = |text: &str| {
        let n = text.parse::<usize>().expect(USAGE);
        assert!((1..=64).contains(&n), "ABI requires 1..=64 words");
        n
    };
    let inputs = count(&argv[1]);
    let outputs = count(&argv[2]);
    let prior_words = if stateful { outputs } else { 0 };
    let h = Harness::new(&argv[0], outputs, signer);
    h.malformed(inputs);
    println!("op\tcase\taccepted\tcu");
    let mut rows = 0;
    for (n, line) in io::stdin().lock().lines().enumerate() {
        let line = line.expect("cannot read fixture");
        let mut parts = line.split_whitespace();
        let Some(case) = parts.next() else {
            continue;
        };
        let numbers: Vec<u64> = parts
            .map(|field| {
                field
                    .parse()
                    .unwrap_or_else(|_| panic!("fixture line {}: expected decimal u64", n + 1))
            })
            .collect();
        assert_eq!(
            numbers.len(),
            inputs + prior_words + outputs,
            "fixture line {}: wrong word count",
            n + 1
        );
        let (args, rest) = numbers.split_at(inputs);
        let (prior, expected) = rest.split_at(prior_words);
        let op = args[0];
        match h.test_row(case, args, prior, expected) {
            Some(cu) => println!("{op}\t{case}\t1\t{cu}"),
            None => println!("{op}\t{case}\t0\t-"),
        }
        rows += 1;
    }
    assert_ne!(rows, 0, "no fixtures supplied");
}
