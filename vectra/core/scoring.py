import os
from dataclasses import dataclass
from bittensor_wallet import Keypair
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

CHAIN_RPCS: dict[int, tuple[str, str]] = {
    84532: ("Base Sepolia", os.getenv("BASE_SEPOLIA_RPC", "https://" + "sepolia.base.org")),
    11155111: ("Ethereum Sepolia", os.getenv("ETH_SEPOLIA_RPC", "https://" + "sepolia.drpc.org")),
    421614: ("Arbitrum Sepolia", os.getenv("ARB_SEPOLIA_RPC", "https://" + "sepolia-rollup.arbitrum.io/rpc")),
    11155420: ("Optimism Sepolia", os.getenv("OP_SEPOLIA_RPC", "https://" + "sepolia.optimism.io")),
    80002: ("Polygon Amoy", os.getenv("POLYGON_AMOY_RPC", "https://" + "polygon-amoy.drpc.org")),
    43113: ("Avalanche Fuji", os.getenv("AVAX_FUJI_RPC", "https://" + "api.avax-test.network/ext/bc/C/rpc")),
    97: ("BNB Chain Testnet", os.getenv("BSC_TESTNET_RPC", "https://" + "data-seed-prebsc-1-s1.bnbchain.org:8545")),
}


def get_chain_provider(chain_id: int) -> tuple[str, Web3]:
    if chain_id not in CHAIN_RPCS:
        raise ValueError(f"Unsupported source_chain_id: {chain_id}")
    name, rpc_url = CHAIN_RPCS[chain_id]
    w3 = Web3(Web3.HTTPProvider(rpc_url))
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    return name, w3


@dataclass
class ProofSubmission:
    miner_hotkey: str
    source_tx_hash: str
    source_chain_id: int
    payer: str
    recipient: str
    amount: int
    source_block_number: int
    state_root: str
    commitment_hash: str
    latency_seconds: float
    challenge_nonce: str = ""
    miner_signature: str = ""


def compute_commitment(
    miner_hotkey: str,
    source_tx_hash: str,
    payer: str,
    recipient: str,
    amount: int,
    state_root: str,
    challenge_nonce: str = "",
) -> str:
    raw = (
        f"{miner_hotkey.lower()}:{source_tx_hash.lower()}:{payer.lower()}:"
        f"{recipient.lower()}:{amount}:{state_root.lower()}:{challenge_nonce.lower()}"
    ).encode()
    return "0x" + Web3.keccak(raw).hex()


def verify_miner_signature(miner_hotkey: str, commitment_hash: str, miner_signature: str) -> bool:
    if not miner_signature:
        return False
    try:
        sig_bytes = bytes.fromhex(miner_signature.removeprefix("0x"))
        return Keypair(ss58_address=miner_hotkey).verify(commitment_hash.encode(), sig_bytes)
    except Exception:
        return False


def verify_against_source_chain(
    w3: Web3,
    sub: ProofSubmission,
    expected_nonce: str = "",
    require_signature: bool = True,
) -> tuple[bool, str]:
    if expected_nonce and sub.challenge_nonce.lower() != expected_nonce.lower():
        return False, "Challenge nonce mismatch (stale or replayed proof)"
    if require_signature and not verify_miner_signature(sub.miner_hotkey, sub.commitment_hash, sub.miner_signature):
        return False, "Invalid miner hotkey signature"
    try:
        tx = w3.eth.get_transaction(sub.source_tx_hash)
        receipt = w3.eth.get_transaction_receipt(sub.source_tx_hash)
        block = w3.eth.get_block(receipt["blockNumber"])
    except Exception as exc:
        return False, f"RPC lookup failed: {exc}"
    if receipt.get("status", 0) != 1:
        return False, "Source transaction reverted"
    expected_commitment = compute_commitment(
        sub.miner_hotkey,
        sub.source_tx_hash,
        sub.payer,
        sub.recipient,
        sub.amount,
        sub.state_root,
        sub.challenge_nonce,
    )
    checks = [
        (sub.payer.lower() == tx["from"].lower(), "Payer mismatch"),
        (sub.recipient.lower() == (tx["to"] or "0x0000000000000000000000000000000000000000").lower(), "Recipient mismatch"),
        (int(sub.amount) == int(tx["value"]), "Amount mismatch"),
        (int(sub.source_block_number) == int(receipt["blockNumber"]), "Block number mismatch"),
        (sub.state_root.lower() == ("0x" + block["stateRoot"].hex()).lower(), "State root mismatch"),
        (sub.commitment_hash.lower() == expected_commitment.lower(), "Commitment mismatch"),
    ]
    for ok, err in checks:
        if not ok:
            return False, err
    return True, "Verified"


verify_against_base_sepolia = verify_against_source_chain


def score_submission(
    is_valid: bool,
    latency_seconds: float,
    max_latency: float = 10.0,
    sybil_rank: int = 0,
    sybil_decay_alpha: float = 0.5,
) -> float:
    if not is_valid or latency_seconds > max_latency:
        return 0.0
    speed_factor = 1.0 - (max(0.0, min(latency_seconds, max_latency)) / max_latency)
    base_score = 0.20 + 0.80 * speed_factor
    rank_decay = 1.0 / (1.0 + sybil_decay_alpha * max(0, sybil_rank))
    return round(base_score * rank_decay, 6)


def score_batch_submissions(
    evaluations: list[tuple[bool, ProofSubmission]],
    max_latency: float = 10.0,
    sybil_decay_alpha: float = 0.5,
) -> dict[str, float]:
    """Ranks valid submissions by latency and applies anti-Sybil diminishing returns."""
    scores: dict[str, float] = {sub.miner_hotkey: 0.0 for _, sub in evaluations}
    valid = [sub for is_valid, sub in evaluations if is_valid and sub.latency_seconds <= max_latency]
    valid.sort(key=lambda s: s.latency_seconds)
    for rank, sub in enumerate(valid):
        scores[sub.miner_hotkey] = score_submission(
            True,
            sub.latency_seconds,
            max_latency=max_latency,
            sybil_rank=rank,
            sybil_decay_alpha=sybil_decay_alpha,
        )
    return scores
