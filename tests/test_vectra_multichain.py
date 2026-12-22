from vectra.core.scoring import CHAIN_RPCS, compute_commitment, score_submission

def test_supported_chains_registered():
    assert 84532 in CHAIN_RPCS
    assert 11155111 in CHAIN_RPCS
    assert 421614 in CHAIN_RPCS
    assert 11155420 in CHAIN_RPCS

def test_deterministic_commitment_hash():
    c1 = compute_commitment("5CkBhkwjMU", "0xabc", "0x111", "0x222", 500, "0x999")
    c2 = compute_commitment("5ckbhkwjmu", "0xABC", "0x111", "0x222", 500, "0x999")
    assert c1 == c2 and c1.startswith("0x") and len(c1) == 66

def test_scoring_rewards_fast_valid_and_zeros_invalid():
    assert score_submission(False, 0.1) == 0.0
    fast = score_submission(True, 0.5)
    slow = score_submission(True, 5.0)
    assert 0.20 <= slow < fast <= 1.0
