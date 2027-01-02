# Aristotle Run 6: independence and mutation contracts (draft, NOT submitted)

**Hold point.** This needs the maintainer's explicit approval before any
submission. Check the balance, expiry and organisation first, and spend nothing
paid. Until then, every row in `LEDGER.md` marked "pending Aristotle" stays
unverified. The reviewed crates (`young_protocol`, `young_execution`,
`young_dispatch`) are unchanged.

| File | SHA-256 |
|---|---|
| `young_policy/src/lib.rs` | `2980c10156b1ea1d6e55b5697fde13a52f7f78f2c0fd78aa21239b66851c494e` |
| `young_policy/Cargo.toml` | `669445c3d52b3a087be596c3777b037743d7b1a3c80ed56fd43d7fbb8d6f104f` |
| `young_policy/Cargo.lock` | `ef406d5c938dd7269ede032ed5d4aa11a956b70807eb87facd9e29d4c54946bd` |

Request: formally verify every public function of `young_policy`.

1. **RA-08, `assurance`:** the result is `FormallyCovered` if and only if both `admitted` and `covered` are true, and `Rejected` if and only if `admitted` is false.
2. **RA-05, `authorise`:** with `physical` true, the result is true only if the assurance is `FormallyCovered`, `authority` is true and `mutated` is false. With `physical` false, the result is true if and only if the assurance is not `Rejected`.
3. **RA-07, `independent_label`:** true if and only if every edge satisfies `allowed`. `allowed` refuses Hidden→{anything except Observation and Evaluator}, Evaluator→anything, and anything→Proposal. State the correspondence with `Young.Independence.allowed` in `theories/Independence.lean`, which models the first two rules.
4. **RA-01, RA-06, RA-09, RA-10:** the obvious functional specifications of `in_scope`, `may_write_observation`, `protocol_unchanged` and `quantity_ok`.
5. **All of the above:** absence of panics and overflow, and termination.

**Outside the request:**

- that Python calls these contracts (it mirrors them; correspondence is tested);
- that the runtime dependency graph is complete;
- OS-level isolation of the probe or the instrument.
