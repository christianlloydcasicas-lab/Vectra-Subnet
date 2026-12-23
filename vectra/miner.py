import argparse
import bittensor as bt
from bittensor_wallet import Keypair
import uvicorn
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from vectra.core.scoring import CHAIN_RPCS, get_chain_provider, compute_commitment

app = FastAPI(title="Vectra (NU / v) Multi-Chain Oracle Miner")
wallet: bt.Wallet | None = None


class ProofRequest(BaseModel):
    source_tx_hash: str
    source_chain_id: int = 84532
    validator_hotkey: str
    timestamp: int
    challenge_nonce: str = ""


@app.get("/health")
def health():
    return {
        "subnet": "Vectra",
        "token": "NU (v)",
        "miner_hotkey": wallet.hotkey.ss58_address if wallet else "uninitialized",
        "supported_chains": {cid: name for cid, (name, _) in CHAIN_RPCS.items()},
    }


@app.post("/prove")
def prove_transaction(req: ProofRequest, x_vectra_signature: str = Header(default="")):
    if wallet is None:
        raise HTTPException(status_code=500, detail="Miner wallet not loaded")
    try:
        chain_name, w3 = get_chain_provider(req.source_chain_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if x_vectra_signature:
        msg = f"{req.source_tx_hash}:{req.source_chain_id}:{req.timestamp}:{req.challenge_nonce}".encode()
        if not Keypair(ss58_address=req.validator_hotkey).verify(
            msg, bytes.fromhex(x_vectra_signature.removeprefix("0x"))
        ):
            raise HTTPException(status_code=401, detail="Invalid validator signature")
    try:
        tx = w3.eth.get_transaction(req.source_tx_hash)
        receipt = w3.eth.get_transaction_receipt(req.source_tx_hash)
        block = w3.eth.get_block(receipt["blockNumber"])
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Tx not found on {chain_name}: {exc}")
    payer = tx["from"]
    recipient = tx["to"] or "0x0000000000000000000000000000000000000000"
    amount = int(tx["value"])
    state_root = "0x" + block["stateRoot"].hex()
    miner_hotkey = wallet.hotkey.ss58_address
    commitment_hash = compute_commitment(
        miner_hotkey,
        req.source_tx_hash,
        payer,
        recipient,
        amount,
        state_root,
        req.challenge_nonce,
    )
    raw_sig = wallet.hotkey.sign(commitment_hash.encode())
    sig_hex = "0x" + (raw_sig.hex() if isinstance(raw_sig, bytes) else str(raw_sig).removeprefix("0x"))
    payload = {
        "miner_hotkey": miner_hotkey,
        "source_tx_hash": req.source_tx_hash,
        "source_chain_id": req.source_chain_id,
        "source_chain_name": chain_name,
        "payer": payer,
        "recipient": recipient,
        "amount": amount,
        "source_block_number": int(receipt["blockNumber"]),
        "state_root": state_root,
        "challenge_nonce": req.challenge_nonce,
        "commitment_hash": commitment_hash,
        "miner_signature": sig_hex,
    }
    return {"proof": payload, "miner_signature": sig_hex}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--wallet", default="vectra")
    parser.add_argument("--wallet-hotkey", dest="wallet_hotkey", default="miner")
    parser.add_argument("--port", type=int, default=8091)
    args = parser.parse_args()
    wallet = bt.Wallet(name=args.wallet, hotkey=args.wallet_hotkey)
    uvicorn.run(app, host="0.0.0.0", port=args.port)
