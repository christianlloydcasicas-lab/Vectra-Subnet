# Vectra (`NU` / `ν`) — Decentralized Cross-Chain State & Payment-Proof Oracle on Bittensor

> **Bittensor Global Hackathon — Track 1: Subnet Design & Implementation**  
> **Token:** `NU` (`ν`) | **Target Execution Layer:** Subtensor EVM (`Chain 945` Testnet / `Chain 964` Mainnet)

---

## 1. Problem & Differentiation
Smart contracts deployed on **Subtensor EVM (`Chain 945` / `Chain 964`)** cannot natively verify external EVM state transitions, stablecoin settlements, or cross-chain intents on chains like **Base** without relying on centralized multisig relayers.

**Vectra (`NU` / `ν`)** turns cross-chain state verification into a competitive, economically incentivized Bittensor subnet:
- **Zero-Trust State Verification:** Miners fetch external EVM transaction receipts and block `stateRoot` commitments, binding them with cryptographic hotkey signatures.
- **Deterministic Consensus Scoring:** Validators independently verify transaction inclusion, finality, recipient/amount integrity, and `stateRoot` accuracy against external RPCs—assigning `0.0` immediately to any forged or inaccurate proof and ranking honest miners by response latency.
- **On-Chain Subtensor EVM Settlement:** Validated proofs are committed directly to **`VectraOracle.sol`** on Subtensor EVM (`Chain 945`), enabling any downstream dApp on Bittensor to query `isProofVerified(bytes32)` in a single `STATICCALL`.

---

## 2. Live On-Chain Proof of Execution (Subtensor EVM Testnet — Chain 945)

| Artifact | Live Testnet Value |
| :--- | :--- |
| **`VectraOracle.sol` Contract (Chain 945)** | `0x927059ADb4F644767F3b0e01B0F4f477F15be8fd` |
| **Oracle Deployment Tx (Chain 945)** | `0xe21d98c6bfad18f41e2c57942091421e5ea18ad5510b915f03c38d56bda21c9e` |
| **Verified Source Tx (Base Sepolia `84532`)** | `0x486690bb8ea904266e47896032f917bf0a4437e2a4b94eff785c6e6f19628ba0` |
| **Live Subtensor EVM Settlement Tx** | `0xec0d048387e6717fa3f5dc2416b8772a908c6b9c34bc4503763ba64c5ed74419` |
| **On-Chain `totalProofsVerified()`** | `1` (Verified via RPC `https://` + `test.chain.opentensor.ai`) |

---

## 3. Architecture & Incentive Mechanism

```text
[External Chain: Base Sepolia (84532)]
         │  (1) Confirmed tx + block stateRoot
         ▼
[Vectra Miners (FastAPI / Bittensor Axon)]
         │  (2) Signed cryptographic commitment (keccak256)
         ▼
[Vectra Validators (Deterministic Verifier)]
         │  (3) Independent RPC verification + latency scoring -> Yuma Consensus weights
         ▼
[VectraOracle.sol on Subtensor EVM (Chain 945)]
         │  (4) `commitProof(...)` -> `isProofVerified(txHash) == true`
```

### Incentive Formula
For every challenge $q$ issued by a Validator:
$$S_i = \mathbb{I}(\text{valid}_i) \cdot \left(0.20 + 0.80 \cdot \max\left(0, 1 - \frac{L_i}{L_{\max}}\right)\right)$$
- **Correctness Gate ($\mathbb{I}(\text{valid}_i) \in \{0, 1\}$):** Any mismatch in `payer`, `recipient`, `amount`, `sourceBlockNumber`, `stateRoot`, or miner signature results in an immediate score of **`0.0`**.
- **Latency Competition ($L_i$):** Among honest miners, lower proof-generation latency ($L_i < L_{\max} = 8.0\text{s}$) earns up to `5x` higher Yuma Consensus weight.

---

## 4. Quickstart & Verification

### Run Foundry Smart Contract Tests
```bash
cd contracts
forge test -vv
```

### Run Python Unit & Incentive Tests
```bash
pytest -v
```

### Run Live Miner & Validator Settlement
```bash
# Terminal 1: Start Vectra Miner
python3 -m vectra.miner --wallet vectra --wallet-hotkey miner --port 8091

# Terminal 2: Query Miner, Score, & Settle Proof on Subtensor EVM (Chain 945)
python3 -m vectra.validator \
  --wallet vectra \
  --wallet-hotkey validator \
  --miner-url http://127.0.0.1:8091 \
  --tx-hash 0x486690bb8ea904266e47896032f917bf0a4437e2a4b94eff785c6e6f19628ba0 \
  --commit-evm
```
