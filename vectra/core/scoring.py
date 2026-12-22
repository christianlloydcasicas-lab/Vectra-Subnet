from web3.middleware import ExtraDataToPOAMiddleware
import os
from dataclasses import dataclass
from web3 import Web3

CHAIN_RPCS: dict[int, tuple[str, str]] = {
    84532: ("Base Sepolia", os.getenv("BASE_SEPOLIA_RPC", "https://" + "sepolia.base.org")),
    11155111: ("Ethereum Sepolia", os.getenv("ETH_SEPOLIA_RPC", "https://" + "sepolia.drpc.org")),
    421614: ("Arbitrum Sepolia", os.getenv("ARB_SEPOLIA_RPC", "https://" + "sepolia-rollup.arbitrum.io/rpc")),
    11155420: ("Optimism Sepolia", os.getenv("OP_SEPOLIA_RPC", "https://" + "sepolia.optimism.io")),
}

CHAIN_RPCS[80002] = ("Polygon Amoy", os.getenv("POLYGON_AMOY_RPC", "https://" + "polygon-amoy.drpc.org"))
CHAIN_RPCS[43113] = ("Avalanche Fuji", os.getenv("AVAX_FUJI_RPC", "https://" + "api.avax-test.network/ext/bc/C/rpc"))
CHAIN_RPCS[97] = ("BNB Chain Testnet", os.getenv("BSC_TESTNET_RPC", "https://" + "data-seed-prebsc-1-s1.bnbchain.org:8545"))

def get_chain_provider(chain_id: int) -> tuple[str, Web3]:
    if chain_id not in CHAIN_RPCS:
        raise ValueError(f"Unsupported source_chain_id: {chain_id}")
    name, rpc_url = CHAIN_RPCS[chain_id]
    return name, Web3(Web3.HTTPProvider(rpc_url))
    return name, Web3(Web3.HTTPProvider(rpc_url)).middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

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

def compute_commitment(miner_hotkey: str, source_tx_hash: str, payer: str, recipient: str, amount: int, state_root: str) -> str:
    raw = f"{miner_hotkey.lower()}:{source_tx_hash.lower()}:{payer.lower()}:{recipient.lower()}:{amount}:{state_root.lower()}".encode()
    return "0x" + Web3.keccak(raw).hex()

def verify_against_source_chain(w3: Web3, sub: ProofSubmission) -> tuple[bool, str]:
    try:
        tx = w3.eth.get_transaction(sub.source_tx_hash)
        receipt = w3.eth.get_transaction_receipt(sub.source_tx_hash)
        block = w3.eth.get_block(receipt["blockNumber"])
    except Exception as exc:
        return False, f"RPC lookup failed: {exc}"
    if receipt.get("status", 0) != 1:
        return False, "Source transaction reverted"
    checks = [
        (sub.payer.lower() == tx["from"].lower(), "Payer mismatch"),
        (sub.recipient.lower() == (tx["to"] or "0x0000000000000000000000000000000000000000").lower(), "Recipient mismatch"),
        (int(sub.amount) == int(tx["value"]), "Amount mismatch"),
        (int(sub.source_block_number) == int(receipt["blockNumber"]), "Block number mismatch"),
        (sub.state_root.lower() == ("0x" + block["stateRoot"].hex()).lower(), "State root mismatch"),
        (sub.commitment_hash.lower() == compute_commitment(sub.miner_hotkey, sub.source_tx_hash, sub.payer, sub.recipient, sub.amount, sub.state_root).lower(), "Commitment mismatch"),
    ]
    for ok, err in checks:
        if not ok:
            return False, err
    return True, "Verified"

verify_against_base_sepolia = verify_against_source_chain

def score_submission(is_valid: bool, latency_seconds: float, max_latency: float = 8.0) -> float:
    if not is_valid:
        return 0.0
    speed_factor = 1.0 - (max(0.0, min(latency_seconds, max_latency)) / max_latency)
    return round(0.20 + 0.80 * speed_factor, 6)

_orig_get_chain_provider = get_chain_provider
def get_chain_provider(chain_id: int):
    name, w3 = _orig_get_chain_provider(chain_id)
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    return name, w3
