from bittensor_wallet import Keypair
from vectra.core.scoring import (
    CHAIN_RPCS,
    ProofSubmission,
    compute_commitment,
    verify_miner_signature,
    score_submission,
    score_batch_submissions,
)


def test_supported_chains_registered():
    for cid in (84532, 11155111, 421614, 11155420, 80002, 43113, 97):
        assert cid in CHAIN_RPCS


def test_deterministic_commitment_hash_with_nonce():
    c1 = compute_commitment("5CkBhkwjMU", "0xabc", "0x111", "0x222", 500, "0x999", "0xnonce1")
    c2 = compute_commitment("5ckbhkwjmu", "0xABC", "0x111", "0x222", 500, "0x999", "0xNONCE1")
    c3 = compute_commitment("5CkBhkwjMU", "0xabc", "0x111", "0x222", 500, "0x999", "0xnonce2")
    assert c1 == c2 and c1 != c3 and len(c1) == 66


def test_cryptographic_miner_signature_verification():
    kp = Keypair.create_from_mnemonic(Keypair.generate_mnemonic())
    commitment = compute_commitment(kp.ss58_address, "0xabc", "0x111", "0x222", 500, "0x999", "0xnonce1")
    sig = "0x" + kp.sign(commitment.encode()).hex()
    assert verify_miner_signature(kp.ss58_address, commitment, sig) is True
    assert verify_miner_signature(kp.ss58_address, commitment + "00", sig) is False


def test_scoring_rewards_fast_valid_and_zeros_invalid():
    assert score_submission(False, 0.1) == 0.0
    fast = score_submission(True, 0.5)
    slow = score_submission(True, 5.0)
    assert 0.20 <= slow < fast <= 1.0


def test_anti_sybil_rank_decay_penalizes_clones():
    s1 = ProofSubmission("hk_fast", "0x1", 84532, "0x1", "0x2", 10, 1, "0x9", "0xc", 1.0)
    s2 = ProofSubmission("hk_clone_1", "0x1", 84532, "0x1", "0x2", 10, 1, "0x9", "0xc", 1.0)
    s3 = ProofSubmission("hk_clone_2", "0x1", 84532, "0x1", "0x2", 10, 1, "0x9", "0xc", 1.0)
    s_bad = ProofSubmission("hk_forger", "0x1", 84532, "0x1", "0x2", 10, 1, "0xbad", "0xc", 0.2)

    scores = score_batch_submissions([(True, s1), (True, s2), (True, s3), (False, s_bad)])
    assert scores["hk_forger"] == 0.0
    assert scores["hk_fast"] > scores["hk_clone_1"] > scores["hk_clone_2"] > 0.0
    assert round(scores["hk_clone_1"] / scores["hk_fast"], 4) == round(1.0 / 1.5, 4)
    assert round(scores["hk_clone_2"] / scores["hk_fast"], 4) == round(1.0 / 2.0, 4)
