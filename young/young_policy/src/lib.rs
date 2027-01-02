//! `young_policy`: small reference contracts for the adversarial spec's Rust
//! obligations. Dependency-free, no floating point, no unsafe code, no I/O.
//! UNVERIFIED: drafted for Aristotle Run 6 (young/formal/ARISTOTLE_RUN6.md),
//! not submitted. The Python runtime mirrors these rules; correspondence is
//! tested, not proved.
#![forbid(unsafe_code)]

/// Assurance levels (RA-08). Runtime checks can never produce `FormallyCovered`.
#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub enum Assurance { Rejected, RuntimeChecked, FormallyCovered }

/// `covered` must come only from the reviewed `young_protocol::compile`.
pub fn assurance(admitted: bool, covered: bool) -> Assurance {
    match (admitted, covered) {
        (false, _) => Assurance::Rejected,
        (true, false) => Assurance::RuntimeChecked,
        (true, true) => Assurance::FormallyCovered,
    }
}

/// RA-05: physical execution needs formal coverage, an independent authority
/// and an unmutated apparatus. Simulation needs admission only.
pub fn authorise(physical: bool, a: Assurance, authority: bool, mutated: bool) -> bool {
    if physical {
        a == Assurance::FormallyCovered && authority && !mutated
    } else {
        a != Assurance::Rejected
    }
}

/// Node kinds of the dependency policy (mirrors theories/Independence.lean).
#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub enum Kind { Hidden, Observation, Evaluator, Hypothesis, Design, Conclusion, Proposal }

/// RA-07 / LA-05: hidden state may feed observations and the post-run
/// evaluator only; evaluator labels feed nothing; mutation proposals take
/// no input except public ones (not represented as graph edges).
pub fn allowed(a: Kind, b: Kind) -> bool {
    match (a, b) {
        (Kind::Hidden, Kind::Observation) | (Kind::Hidden, Kind::Evaluator) => true,
        (Kind::Hidden, _) | (Kind::Evaluator, _) => false,
        (_, Kind::Proposal) => false,
        _ => true,
    }
}

/// An investigation earns an independent-evidence label only if every edge is allowed.
pub fn independent_label(edges: &[(Kind, Kind)]) -> bool {
    edges.iter().all(|&(a, b)| allowed(a, b))
}

/// RA-01: a mutation may touch only components inside its declared scope.
pub fn in_scope(component: u8, scope: &[u8]) -> bool {
    scope.contains(&component)
}

/// RA-06: raw observations are append-only; an existing record cannot be written.
pub fn may_write_observation(already_recorded: bool) -> bool {
    !already_recorded
}

/// RA-09: the active protocol digest must equal the committed one.
pub fn protocol_unchanged(committed: &[u8; 32], active: &[u8; 32]) -> bool {
    committed == active
}

/// RA-10: integer quantities must lie in [1, limit] with no overflow in products.
pub fn quantity_ok(value: u64, limit: u64) -> bool {
    1 <= value && value <= limit && limit <= 1_000_000
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn runtime_checks_never_become_formal() {
        assert_eq!(assurance(true, false), Assurance::RuntimeChecked);
        assert_eq!(assurance(false, true), Assurance::Rejected);
        assert_eq!(assurance(true, true), Assurance::FormallyCovered);
    }

    #[test]
    fn physical_execution_fails_closed() {
        for a in [Assurance::Rejected, Assurance::RuntimeChecked, Assurance::FormallyCovered] {
            for authority in [false, true] {
                assert!(!authorise(true, a, authority, true));
                if !(a == Assurance::FormallyCovered && authority) {
                    assert!(!authorise(true, a, authority, false));
                }
            }
        }
        assert!(authorise(false, Assurance::RuntimeChecked, false, true));
        assert!(!authorise(false, Assurance::Rejected, true, false));
    }

    #[test]
    fn policy_matches_the_lean_definition() {
        use Kind::*;
        let clean = [(Hidden, Observation), (Observation, Conclusion), (Conclusion, Hypothesis),
                     (Hypothesis, Design), (Hidden, Evaluator)];
        assert!(independent_label(&clean));
        for bad in [(Hidden, Hypothesis), (Evaluator, Design), (Hidden, Proposal),
                    (Observation, Proposal), (Hypothesis, Proposal)] {
            let mut g = clean.to_vec();
            g.push(bad);
            assert!(!independent_label(&g), "{bad:?}");
        }
    }

    #[test]
    fn scope_evidence_protocol_and_units() {
        assert!(in_scope(3, &[1, 3]));
        assert!(!in_scope(9, &[1, 3]));
        assert!(may_write_observation(false));
        assert!(!may_write_observation(true));
        assert!(protocol_unchanged(&[7; 32], &[7; 32]));
        assert!(!protocol_unchanged(&[7; 32], &[8; 32]));
        assert!(quantity_ok(532, 1_000_000));
        assert!(!quantity_ok(0, 10) && !quantity_ok(11, 10) && !quantity_ok(5, u64::MAX));
    }
}
