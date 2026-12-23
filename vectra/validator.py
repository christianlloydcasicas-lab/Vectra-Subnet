import os, time, secrets, argparse, httpx
import bittensor as bt
from web3 import Web3
from vectra.core.scoring import (
    ProofSubmission,
    get_chain_provider,
    verify_against_source_chain,
    score_batch_submissions,
)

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
    ).build_transaction({
        "from": acct.address,
        "nonce": evm_w3.eth.get_transaction_count(acct.address),
        "gas": 300000,
        "gasPrice": evm_w3.to_wei("10", "gwei"),
        "chainId": 945,
    })
    signed = evm_w3.eth.account.sign_transaction(tx, private_key=private_key)
    receipt = evm_w3.eth.wait_for_transaction_receipt(evm_w3.eth.send_raw_transaction(signed.raw_transaction))
    return "0x" + receipt["transactionHash"].hex()


def query_and_score_miners(
    wallet: bt.Wallet,
    miner_urls: list[str],
    source_tx_hash: str,
    source_chain_id: int,
) -> tuple[dict[str, float], dict | None]:
    chain_name, source_w3 = get_chain_provider(source_chain_id)
    evaluations: list[tuple[bool, ProofSubmission]] = []
    best_proof: dict | None = None
    best_latency = float("inf")

    for miner_url in miner_urls:
        ts = int(time.time())
        challenge_nonce = "0x" + secrets.token_hex(32)
        raw_sig = wallet.hotkey.sign(f"{source_tx_hash}:{source_chain_id}:{ts}:{challenge_nonce}".encode())
        sig = "0x" + (raw_sig.hex() if isinstance(raw_sig, bytes) else str(raw_sig).removeprefix("0x"))

        start = time.perf_counter()
        resp = httpx.post(
            f"{miner_url.rstrip('/')}/prove",
            json={
                "source_tx_hash": source_tx_hash,
                "source_chain_id": source_chain_id,
                "validator_hotkey": wallet.hotkey.ss58_address,
                "timestamp": ts,
                "challenge_nonce": challenge_nonce,
            },
            headers={"X-Vectra-Signature": sig},
            timeout=12.0,
        )
        resp.raise_for_status()
        body = resp.json()
        data = body["proof"]
        miner_sig = body.get("miner_signature") or data.get("miner_signature", "")
        latency = time.perf_counter() - start

        sub = ProofSubmission(
            miner_hotkey=data["miner_hotkey"],
            source_tx_hash=data["source_tx_hash"],
            source_chain_id=data["source_chain_id"],
            payer=data["payer"],
            recipient=data["recipient"],
            amount=int(data["amount"]),
            source_block_number=int(data["source_block_number"]),
            state_root=data["state_root"],
            commitment_hash=data["commitment_hash"],
            latency_seconds=latency,
            challenge_nonce=data.get("challenge_nonce", ""),
            miner_signature=miner_sig,
        )
        is_valid, reason = verify_against_source_chain(
            source_w3, sub, expected_nonce=challenge_nonce, require_signature=True
        )
        evaluations.append((is_valid, sub))
        print(f"[Vectra Validator] Miner={sub.miner_hotkey[:10]}... | Chain={chain_name} | valid={is_valid} ({reason}) | latency={latency:.3f}s")
        if is_valid and latency < best_latency:
            best_latency = latency
            best_proof = data

    scores = score_batch_submissions(evaluations)
    for hk, sc in scores.items():
        print(f"[Vectra Anti-Sybil Score] hotkey={hk[:10]}... -> final_weight={sc:.6f}")
    return scores, best_proof


def submit_onchain_weights(wallet: bt.Wallet, network: str, netuid: int, scores: dict[str, float]) -> None:
    subtensor = bt.Subtensor(network=network)
    metagraph = subtensor.subnets.metagraph(netuid)
    hotkeys = [n.hotkey for n in metagraph.neurons] if hasattr(metagraph, "neurons") else list(metagraph.hotkeys)
    uids, weights = [], []
    for hk, sc in scores.items():
        if hk in hotkeys:
            uids.append(hotkeys.index(hk))
            weights.append(max(float(sc), 0.0))
    if not uids:
        raise RuntimeError(f"No scored miner hotkeys registered on netuid {netuid}")

    cr_enabled = bool(getattr(metagraph, "commit_reveal_weights_enabled", False))
    if cr_enabled and hasattr(bt, "CommitWeights"):
        salt = list(os.urandom(8))
        intent = bt.CommitWeights(netuid=netuid, uids=uids, weights=weights, salt=salt)
        action = "commit_weights (CR enabled)"
    else:
        intent = bt.SetWeights(netuid=netuid, uids=uids, weights=weights)
        action = "set_weights"

    res = subtensor.execute(intent, wallet)
    print(f"[Bittensor NetUID {netuid}] {action} uids={uids} weights={weights} -> success={getattr(res, 'success', res)} tx={getattr(res, 'extrinsic_id', getattr(res, 'tx_hash', res))}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--wallet", default="vectra")
    p.add_argument("--wallet-hotkey", dest="wallet_hotkey", default="validator")
    p.add_argument("--netuid", type=int, default=759)
    p.add_argument("--network", default="test")
    p.add_argument("--miner-url", dest="miner_url", default="http://127.0.0.1:8091")
    p.add_argument("--chain-id", dest="chain_id", type=int, default=84532)
    p.add_argument("--tx-hash", dest="tx_hash", required=True)
    p.add_argument("--commit-evm", action="store_true")
    p.add_argument("--set-weights", dest="set_weights", action="store_true")
    args = p.parse_args()

    wallet = bt.Wallet(name=args.wallet, hotkey=args.wallet_hotkey)
    miner_urls = [u.strip() for u in args.miner_url.split(",") if u.strip()]
    scores, verified = query_and_score_miners(wallet, miner_urls, args.tx_hash, args.chain_id)
    if verified and args.set_weights:
        submit_onchain_weights(wallet, args.network, args.netuid, scores)
    if verified and args.commit_evm:
        print(f"[Subtensor EVM Settled] tx: {commit_to_subtensor_evm(verified, os.environ['DEPLOYER_PRIVATE_KEY'])}")
