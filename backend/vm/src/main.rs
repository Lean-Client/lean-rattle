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
    "usage: backend/vm/run.sh PROGRAM.so INPUT_COUNT OUTPUT_COUNT [--signer [--stateful [--accounts 2]]] < fixtures.txt";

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
    results: Vec<Keypair>,
    original: Account,
    signer: bool,
}

impl Harness {
    fn new(path: &str, outputs: usize, signer: bool, accounts: usize) -> Self {
        let program = Address::new_unique();
        let payer = Keypair::new();
        let results: Vec<_> = (0..accounts).map(|_| Keypair::new()).collect();
        let account_bytes = 8 * (outputs / accounts);
        let mut vm = LiteSVM::new();
        vm.add_program(program, &std::fs::read(path).expect("cannot read the ELF"))
            .expect("LiteSVM program loading failed");
        vm.airdrop(&payer.pubkey(), 1_000_000_000).unwrap();
        let original = Account {
            lamports: vm.minimum_balance_for_rent_exemption(account_bytes),
            data: vec![0xa5; account_bytes],
            owner: program,
            rent_epoch: u64::MAX, // rent-exempt fixture
            ..Default::default()
        };
        Self {
            vm,
            program,
            payer,
            results,
            original,
            signer,
        }
    }

    fn instruction(&self, data: Vec<u8>) -> Instruction {
        Instruction {
            program_id: self.program,
            accounts: self
                .results
                .iter()
                .map(|key| AccountMeta::new(key.pubkey(), self.signer))
                .collect(),
            data,
        }
    }

    fn signed(&self, ix: Instruction) -> Transaction {
        // Only include keys actually requested by the instruction. This also
        // handles deduplicated accounts and intentionally omitted signatures.
        let mut keys = vec![&self.payer];
        for key in &self.results {
            if ix
                .accounts
                .iter()
                .any(|a| a.is_signer && a.pubkey == key.pubkey())
            {
                keys.push(key);
            }
        }
        let msg = Message::new(&[ix], Some(&self.payer.pubkey()));
        Transaction::new(&keys, msg, self.vm.latest_blockhash())
    }

    fn seeded(&self, accounts: &[Account]) -> LiteSVM {
        assert_eq!(accounts.len(), self.results.len());
        let mut trial = self.vm.clone();
        for (key, acc) in self.results.iter().zip(accounts) {
            trial.set_account(key.pubkey(), acc.clone()).unwrap();
        }
        trial
    }

    fn verify(&self, trial: &LiteSVM, expected: &[Account], case: &str) {
        assert_eq!(expected.len(), self.results.len());
        for (idx, (key, acc)) in self.results.iter().zip(expected).enumerate() {
            let actual = trial
                .get_account(&key.pubkey())
                .expect("missing result account");
            assert_eq!(
                actual.data.len(),
                acc.data.len(),
                "case {case}: account {idx} length"
            );
            assert_eq!(
                &actual, acc,
                "case {case}: account {idx} output or metadata mismatch"
            );
        }
    }

    fn bad_layout(&self, label: &str, ix: Instruction, before: &[Account]) {
        let mut trial = self.seeded(before);
        let failure = trial
            .send_transaction(self.signed(ix))
            .expect_err("malformed envelope accepted");
        assert_eq!(
            failure.err,
            rejected(1),
            "{label}: wrong envelope rejection"
        );
        self.verify(&trial, before, label);
    }

    fn test_row(&self, case: &str, args: &[u64], prior: &[u64], expected: &[u64]) -> Option<u64> {
        let ix = self.instruction(bytes(args));
        let width = expected.len() / self.results.len();
        let success = expected.chunks_exact(width).all(|part| part[0] != 0);
        assert!(
            success || expected.iter().all(|&x| x == 0),
            "case {case}: require a status on each output or an all-zero rejection"
        );
        let mut before = vec![self.original.clone(); self.results.len()];
        if !prior.is_empty() {
            for (acc, words) in before.iter_mut().zip(prior.chunks_exact(width)) {
                acc.data = bytes(words);
            }
            // Try this exact state and operation once without each signer.
            for idx in 0..self.results.len() {
                let mut unsigned = ix.clone();
                unsigned.accounts[idx].is_signer = false;
                self.bad_layout(&format!("{case}: missing signer {idx}"), unsigned, &before);
            }
        }
        let mut after = before.clone();
        if success {
            for (acc, words) in after.iter_mut().zip(expected.chunks_exact(width)) {
                acc.data = bytes(words);
            }
        }
        let tx = self.signed(ix);
        let mut units = None;
        for _ in 0..3 {
            let mut trial = self.seeded(&before);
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
            self.verify(&trial, &after, case);
        }
        if success {
            units
        } else {
            None
        }
    }

    fn malformed(&self, inputs: usize) {
        let accounts = vec![self.original.clone(); self.results.len()];
        let valid = self.instruction(vec![0; 8 * inputs]);
        let mut no_accounts = valid.clone();
        no_accounts.accounts.clear();
        self.bad_layout("empty accounts", no_accounts, &accounts);
        let mut extra = valid.clone();
        extra.accounts.push(valid.accounts[0].clone());
        self.bad_layout("extra account", extra, &accounts);
        let mut short = valid.clone();
        short.data.pop();
        self.bad_layout("short input", short, &accounts);
        let mut long = valid.clone();
        long.data.push(0);
        self.bad_layout("long input", long, &accounts);
        if accounts.len() == 2 {
            let mut missing = valid.clone();
            missing.accounts.pop();
            self.bad_layout("missing account", missing, &accounts);
            let mut duplicate = valid.clone();
            duplicate.accounts[1] = valid.accounts[0].clone();
            self.bad_layout("duplicate result", duplicate, &accounts);
        }
        for idx in 0..accounts.len() {
            let mut read_only = valid.clone();
            read_only.accounts[idx].is_writable = false;
            self.bad_layout(&format!("read-only account {idx}"), read_only, &accounts);
            let mut short = accounts.clone();
            short[idx].data.pop();
            self.bad_layout(&format!("short account {idx}"), valid.clone(), &short);
            let mut foreign = accounts.clone();
            foreign[idx].owner = Address::new_unique();
            self.bad_layout(&format!("wrong owner {idx}"), valid.clone(), &foreign);
            if self.signer {
                let mut unsigned = valid.clone();
                unsigned.accounts[idx].is_signer = false;
                self.bad_layout(&format!("missing signer {idx}"), unsigned, &accounts);
            }
        }
    }
}

fn main() {
    let argv: Vec<_> = std::env::args().skip(1).collect();
    let (signer, stateful, accounts) = match argv.as_slice() {
        [_, _, _] => (false, false, 1),
        [_, _, _, flag] if flag == "--signer" => (true, false, 1),
        [_, _, _, flag, state] if flag == "--signer" && state == "--stateful" => (true, true, 1),
        [_, _, _, flag, state, option, n]
            if flag == "--signer"
                && state == "--stateful"
                && option == "--accounts"
                && n == "2" =>
        {
            (true, true, 2)
        }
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
    assert_eq!(
        outputs % accounts,
        0,
        "output count must split equally between accounts"
    );
    let prior_words = if stateful { outputs } else { 0 };
    let h = Harness::new(&argv[0], outputs, signer, accounts);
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
