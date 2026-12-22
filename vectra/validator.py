import os, time, argparse, httpx
import bittensor as bt
from web3 import Web3
from vectra.core.scoring import ProofSubmission, get_chain_provider, verify_against_source_chain, score_submission

SUBTENSOR_EVM_RPC = os.getenv("SUBTENSOR_EVM_RPC", "https://" + "test.chain.opentensor.ai")
ORACLE_ADDRESS = os.getenv("VECTRA_ORACLE_ADDRESS", "0x927059ADb4F644767F3b0e01B0F4f477F15be8fd")
ORACLE_ABI = [{"inputs": [{"name": "sourceTxHash", "type": "bytes32"}, {"name": "sourceChainId", "type": "uint256"}, {"name": "payer", "type": "address"}, {"name": "recipient", "type": "address"}, {"name": "amount", "type": "uint256"}, {"name": "sourceBlockNumber", "type": "uint64"}, {"name": "stateRoot", "type": "bytes32"}], "name": "commitProof", "outputs": [], "stateMutability": "nonpayable", "type": "function"}]

def commit_to_subtensor_evm(proof: dict, private_key: str) -> str:
    evm_w3 = Web3(Web3.HTTPProvider(SUBTENSOR_EVM_RPC))
    acct = evm_w3.eth.account.from_key(private_key)
    oracle = evm_w3.eth.contract(address=Web3.to_checksum_address(ORACLE_ADDRESS), abi=ORACLE_ABI)
    tx = oracle.functions.commitProof(
        bytes.fromhex(proof["source_tx_hash"].removeprefix("0x")),
        int(proof["source_chain_id"]),
        Web3.to_checksum_address(proof["payer"]),
        Web3.to_checksum_address(proof["recipient"]),
        int(proof["amount"]),
        int(proof["source_block_number"]),
        bytes.fromhex(proof["state_root"].removeprefix("0x")),
    ).build_transaction({"from": acct.address, "nonce": evm_w3.eth.get_transaction_count(acct.address), "gas": 300000, "gasPrice": evm_w3.to_wei("10", "gwei"), "chainId": 945})
    signed = evm_w3.eth.account.sign_transaction(tx, private_key=private_key)
    receipt = evm_w3.eth.wait_for_transaction_receipt(evm_w3.eth.send_raw_transaction(signed.raw_transaction))
    return "0x" + receipt["transactionHash"].hex()

def query_and_score_miner(wallet: bt.Wallet, miner_url: str, source_tx_hash: str, source_chain_id: int) -> tuple[float, dict | None]:
    chain_name, source_w3 = get_chain_provider(source_chain_id)
    ts = int(time.time())
    raw_sig = wallet.hotkey.sign(f"{source_tx_hash}:{source_chain_id}:{ts}".encode())
    sig = "0x" + (raw_sig.hex() if isinstance(raw_sig, bytes) else str(raw_sig).removeprefix("0x"))
    start = time.perf_counter()
    resp = httpx.post(f"{miner_url.rstrip('/')}/prove", json={"source_tx_hash": source_tx_hash, "source_chain_id": source_chain_id, "validator_hotkey": wallet.hotkey.ss58_address, "timestamp": ts}, headers={"X-Vectra-Signature": sig}, timeout=12.0)
    resp.raise_for_status()
    data = resp.json()["proof"]
    latency = time.perf_counter() - start
    sub = ProofSubmission(data["miner_hotkey"], data["source_tx_hash"], data["source_chain_id"], data["payer"], data["recipient"], int(data["amount"]), int(data["source_block_number"]), data["state_root"], data["commitment_hash"], latency)
    is_valid, reason = verify_against_source_chain(source_w3, sub)
    score = score_submission(is_valid, latency)
    print(f"[Vectra Validator] Chain={chain_name} ({source_chain_id}) | valid={is_valid} ({reason}) | latency={latency:.3f}s | score={score}")
    return score, data if is_valid else None

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--wallet", default="vectra")
    p.add_argument("--wallet-hotkey", dest="wallet_hotkey", default="validator")
    p.add_argument("--miner-url", dest="miner_url", default="http://127.0.0.1:8091")
    p.add_argument("--chain-id", dest="chain_id", type=int, default=84532)
    p.add_argument("--tx-hash", dest="tx_hash", required=True)
    p.add_argument("--commit-evm", action="store_true")
    args = p.parse_args()
    wallet = bt.Wallet(name=args.wallet, hotkey=args.wallet_hotkey)
    _, verified = query_and_score_miner(wallet, args.miner_url, args.tx_hash, args.chain_id)
    if verified and args.commit_evm:
        print(f"[Subtensor EVM Settled] tx: {commit_to_subtensor_evm(verified, os.environ['DEPLOYER_PRIVATE_KEY'])}")
