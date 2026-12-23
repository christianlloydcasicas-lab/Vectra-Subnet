# Vectra (`NU` / `ν`) — Decentralized Multi-Chain State & Payment-Proof Oracle on Bittensor

[![Vectra Live Portal](https://img.shields.io/badge/Live_Portal-Vectra_Explorer_(NetUID_759)-0a0a0a?style=flat-square)](https://christianlloydcasicas-lab.github.io/Vectra-Web/)

> **Live Web Portal & Proof Explorer:** [https://christianlloydcasicas-lab.github.io/Vectra-Web/](https://christianlloydcasicas-lab.github.io/Vectra-Web/)

> **Bittensor Global Hackathon — Track 1: Subnet Design & Implementation**
> **Token:** `NU` (`ν`) | **Target Execution Layer:** Subtensor EVM (`Chain 945` Testnet / `Chain 964` Mainnet)

---

## 1. Problem & Differentiation
Smart contracts deployed on **Subtensor EVM (`Chain 945` / `Chain 964`)** cannot natively verify external EVM state transitions, stablecoin settlements, or cross-chain intents across Ethereum L1, L2 rollups, and high-throughput EVM chains without relying on centralized multisig relayers.

**Vectra (`NU` / `ν`)** turns cross-chain state verification across **7 EVM networks** into a competitive, economically incentivized Bittensor subnet:
- **Zero-Trust Multi-Chain Verification:** Miners fetch external EVM transaction receipts and block `stateRoot` commitments across **Base, Ethereum, Arbitrum, Optimism, Polygon, Avalanche, and BNB Chain**, binding them with cryptographic hotkey signatures.
- **Deterministic Consensus Scoring:** Validators independently verify transaction inclusion, finality, recipient/amount integrity, and `stateRoot` accuracy against external RPCs (including PoA `extraData` normalization)—assigning `0.0` immediately to any forged or inaccurate proof and ranking honest miners by response latency.
- **On-Chain Subtensor EVM Settlement:** Validated proofs are committed directly to **`VectraOracle.sol`** on Subtensor EVM (`Chain 945`), enabling any downstream dApp on Bittensor to query `isProofVerified(uint256,bytes32)` in a single `STATICCALL`.

---

## 2. Live On-Chain Proof of Execution (Subtensor EVM Testnet — Chain 945)

| Artifact | Live Testnet Value |
| :--- | :--- |
| **`VectraOracle.sol` Contract (Chain 945)** | `0x927059ADb4F644767F3b0e01B0F4f477F15be8fd` |
| **Oracle Deployment Tx (Chain 945)** | `0xe21d98c6bfad18f41e2c57942091421e5ea18ad5510b915f03c38d56bda21c9e` |
| **On-Chain `totalProofsVerified()`** | `7` live cross-chain proofs settled across 7 EVM networks |
| **Bittensor Testnet NetUID** | `759` (`Vectra (NU)` — `started`, `pool emission: on`) |
| **Subnet Registration Tx (Block 8718071)** | `8718071-0006` (Owner: `5Ea3AyP5EcZx2UE1f2wnr6QsyoV96uFA1rp4H3YrXZKfFMw1`) |
| **Live Validator `set_weights` Extrinsic** | `8718177-0006` (`UID 0` -> `UID 1` weight `0.8200` @ `1.800s`) |
| **Latest Validator Weight Extrinsic** | `8722311-0006` (`UID 1` weight `0.898902` @ `1.264s` with challengeNonce) |
| **Commit-Reveal Weights Enabled** | `8722215-0007` (`commit_reveal_weights_enabled = 1` on NetUID 759) |
| **Subtensor EVM RPC** | `https://test.chain.opentensor.ai` |

### Verified Cross-Chain Settlements (`Chain 945`)

| Source Network (`sourceChainId`) | Verified Source Tx (`sourceTxHash`) | Subtensor EVM Settlement / Status |
| :--- | :--- | :--- |
| **Base Sepolia** (`84532`) | `0x486690bb8ea904266e47896032f917bf0a4437e2a4b94eff785c6e6f19628ba0` | `0xec0d048387e6717fa3f5dc2416b8772a908c6b9c34bc4503763ba64c5ed74419` |
| **Ethereum Sepolia** (`11155111`) | `0xf8cbfb7e7844a32af30af041fc13187be9592be38bb7f37c72107f2ed9e04ab8` | `0x414da1ccca9667366e1ec4492b1dba9eba5d1b87eed9222c781932ad2a3ccd39` |
| **Arbitrum Sepolia** (`421614`) | `0x2fca6e896989fa688196d133c6627b706a2e922d4225df57ba2890852d19c538` | `0x0fb7516f3d99aa0167c059a44008e2a2b6a53d1f134c956cfb5ef49b3f9c46ec` |
| **OP Sepolia** (`11155420`) | `0x67e7d3acfcb6ae88e6ded97d48db5d49ee6e8b6798c2ca4e35ea159ef4b21840` | `0xfbfb43bba5d0ec4cdcfd653a677ebce03530b8d15ebb8197ecb8857bda58acda` |
| **Avalanche Fuji** (`43113`) | `0x89e5f3f99b1c773f0247cae77b7692f85b1643ce0543e527a1adc984dfdf2577` | `0xf21201fea12206e9254c44c7484fc650219a76ceb3671eeb80d0095fec2c298d` |
| **Polygon Amoy** (`80002`) | `0x1b6c7a98b28e6d579ad083e11ea24b332a64439f28698b0cae5ddd4bc17817a5` | `0x5e82010ddd0e55b97773dafd48c7f7dfc0029a0c897eb592ae89fdca29cb94ab` |
| **BNB Chain Testnet** (`97`) | `0xd582889a71833858f04c03a6aa133a4cf00715a5c49555a64788207cd2f8a46c` | `0xf8641f0564d9d099a142a97ce19e6eff2f8bd14b7afe540792fd24b4746f15ed` |

---

## 3. Architecture & Incentive Mechanism

```text
[7 External EVM Chains: Base (84532) | Ethereum (11155111) | Arbitrum (421614) | Optimism (11155420) | Polygon (80002) | Avalanche (43113) | BNB Chain (97)]
         │  (1) Confirmed tx  block stateRoot
         ▼
[Vectra Miners (FastAPI / Bittensor Axon)]
         │  (2) Signed cryptographic commitment (keccak256)
         ▼
[Vectra Validators (Deterministic Verifier)]
         │  (3) Independent RPC verification  latency scoring -> Yuma Consensus weights
         ▼
[VectraOracle.sol on Subtensor EVM (Chain 945)]
         │  (4) `commitProof(...)` -> `isProofVerified(chainId, txHash) == true`
```

### Incentive Formula
For every challenge $q$ issued by a Validator:
$$S_i = \mathbb{I}(\text{valid}_i) \cdot \left(0.20  0.80 \cdot \max\left(0, 1 - \frac{L_i}{L_{\max}}\right)\right)$$
- **Correctness Gate ($\mathbb{I}(\text{valid}_i) \in \{0, 1\}$):** Any mismatch in `sourceChainId`, `payer`, `recipient`, `amount`, `sourceBlockNumber`, `stateRoot`, or miner signature results in an immediate score of **`0.0`**.
- **Challenge-Nonce Signature Binding:** Each query embeds a fresh 32-byte `challengeNonce` inside `commitment_hash` signed by the miner's SS58 hotkey to block cached payload replay.
- **Anti-Sybil Rank Decay ($\alpha = 0.5$):** Valid miners responding to the same challenge are ranked by latency ($r_i \in \{0, 1, 2, \dots\}$) and scaled by $\frac{1}{1  \alpha \cdot r_i}$, making node cloning unprofitable.
- **Latency Competition ($L_i$):** Among honest miners, lower proof-generation latency ($L_i < L_{\max} = 10.0\text{s}$) earns up to `5x` higher Yuma Consensus weight.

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

### Run Live Miner & Multi-Chain Validator Settlement
```bash
# Terminal 1: Start Vectra Miner
python3 -m vectra.miner --wallet vectra --wallet-hotkey miner --port 8091

# Terminal 2: Query Miner, Score, & Settle Proof on Subtensor EVM (Chain 945)
python3 -m vectra.validator \
  --wallet vectra \
  --wallet-hotkey validator \
  --miner-url http://127.0.0.1:8091 \
  --chain-id 80002 \
  --tx-hash 0x1b6c7a98b28e6d579ad083e11ea24b332a64439f28698b0cae5ddd4bc17817a5 \
  --commit-evm
```
## 5. Security & Threat Model

Vectra hardens both the off-chain Bittensor consensus loop and the on-chain Subtensor EVM settlement layer against common oracle and subnet exploits:

| Attack Vector | Mitigation in Vectra |
| :--- | :--- |
| **Cached Payload Replay** | Validators inject a fresh 32-byte `challengeNonce` into every `/prove` request. Miners must include this nonce inside the `keccak256` commitment hash signed by their SS58 hotkey, invalidating pre-computed responses. |
| **Sybil Node Cloning** | Valid responses to the same challenge are ranked by latency ($r_i \in \{0, 1, 2, \dots\}$) and multiplied by the decay factor $\frac{1}{1  \alpha \cdot r_i}$ ($\alpha = 0.5$). Spinning up duplicate miner hotkeys behind a single node dilutes rewards rather than multiplying them. |
| **Validator Weight Copying** | `commit_reveal_weights_enabled = 1` is active on NetUID 759 (`extrinsic 8722215-0007`), preventing free-riding validators from copying weight vectors before commit-reveal decryption. |
| **Forged Receipts & RPC Spoofing** | Validators independently query external chain RPCs, verify transaction finality, validate `payer`, `recipient`, `amount`, `sourceBlockNumber`, and block `stateRoot`, and assign `0.0` immediately on any mismatch. |
| **PoA Header Variance** | Block header reconstruction normalizes Proof-of-Authority `extraData` fields so networks like Polygon Amoy and BNB Chain produce deterministic `stateRoot` checks without false rejections. |
| **Unauthorized On-Chain Writes** | `VectraOracle.sol` restricts `commitProof(...)` exclusively to whitelisted validator addresses (`onlyValidator`), while allowing permissionless `STATICCALL` reads for downstream contracts. |

---

## 6. Downstream dApp Integration (`IVectraOracle`)

Any smart contract deployed on **Subtensor EVM (Chain 945 Testnet / Chain 964 Mainnet)** can verify external EVM payment settlements or state transitions in a single `STATICCALL` without external bridge dependencies:

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface IVectraOracle {
    function isProofVerified(uint256 sourceChainId, bytes32 sourceTxHash)
        external
        view
        returns (bool);
}

contract CrossChainIntentEscrow {
    IVectraOracle public immutable vectraOracle;

    constructor(address _oracle) {
        vectraOracle = IVectraOracle(_oracle); // 0x927059ADb4F644767F3b0e01B0F4f477F15be8fd on Chain 945
    }

    function releaseEscrow(uint256 sourceChainId, bytes32 sourceTxHash, address recipient) external {
        require(
            vectraOracle.isProofVerified(sourceChainId, sourceTxHash),
            "VectraOracle: external settlement not verified"
        );
        // Execute downstream settlement logic on Subtensor EVM
    }
}
```

---

## 7. Mainnet Roadmap (`Chain 964` & `NU / ν` Tokenomics)

1. **Phase 1 — Testnet Hardening (Complete on NetUID 759 / Chain 945):**
   * Deployed `VectraOracle.sol`, settled live proofs across 7 EVM networks, enabled on-chain commit-reveal weights (`8722215-0007`), and verified end-to-end validator scoring (`8722311-0006`).
2. **Phase 2 — Multi-Validator & Event-Log Indexing:**
   * Expand validator participation across independent operators and add ERC-20 `Transfer` / custom event log verification alongside native transfers.
3. **Phase 3 — Subtensor EVM Mainnet Launch (`Chain 964`):**
   * Register the production `NU (ν)` subnet on Bittensor Mainnet, deploy `VectraOracle.sol` on Chain 964, and implement quorum-based proof finalization (k-of-n validator threshold).
4. **Phase 4 — Sustainable Fee Loop & Ecosystem SDK:**
   * Route protocol query fees from Subtensor EVM dApps (cross-chain DEXs, AI agent payment rails, and intent routers) back into `NU` alpha staking and validator/miner incentives.
