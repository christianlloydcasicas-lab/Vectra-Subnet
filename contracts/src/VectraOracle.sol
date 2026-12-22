// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title VectraOracle (Alpha Token: NU / ν)
/// @notice Decentralized Cross-Chain State & Intent Oracle on Subtensor EVM (Chain 945)
contract VectraOracle {
    struct CrossChainProof {
        uint256 sourceChainId;
        address payer;
        address recipient;
        uint256 amount;
        uint64 sourceBlockNumber;
        uint64 verifiedAt;
        bytes32 stateRoot;
        bool verified;
    }

    address public owner;
    uint256 public queryFee;
    uint256 public totalProofsVerified;
    uint256 public totalFeesCollected;

    mapping(address => bool) public authorizedValidators;
    mapping(bytes32 => CrossChainProof) private proofs;

    event ValidatorUpdated(address indexed validator, bool authorized);
    event ProofCommitted(
        bytes32 indexed sourceTxHash,
        uint256 indexed sourceChainId,
        address indexed payer,
        uint256 amount,
        bytes32 stateRoot
    );
    event ProofQueried(bytes32 indexed sourceTxHash, address indexed consumer, uint256 feePaid);
    event FeesWithdrawn(address indexed to, uint256 amount);

    error NotOwner();
    error NotAuthorizedValidator();
    error ProofAlreadyCommitted();
    error ProofNotFound();
    error InsufficientQueryFee();

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    modifier onlyValidator() {
        if (!authorizedValidators[msg.sender]) revert NotAuthorizedValidator();
        _;
    }

    constructor(uint256 _initialQueryFee) {
        owner = msg.sender;
        queryFee = _initialQueryFee;
        authorizedValidators[msg.sender] = true;
        emit ValidatorUpdated(msg.sender, true);
    }

    function setValidator(address validator, bool status) external onlyOwner {
        authorizedValidators[validator] = status;
        emit ValidatorUpdated(validator, status);
    }

    function setQueryFee(uint256 newFee) external onlyOwner {
        queryFee = newFee;
    }

    /// @notice Called by Vectra Bittensor Validators after Yuma-scored miner consensus
    function commitProof(
        bytes32 sourceTxHash,
        uint256 sourceChainId,
        address payer,
        address recipient,
        uint256 amount,
        uint64 sourceBlockNumber,
        bytes32 stateRoot
    ) external onlyValidator {
        if (proofs[sourceTxHash].verified) revert ProofAlreadyCommitted();

        proofs[sourceTxHash] = CrossChainProof({
            sourceChainId: sourceChainId,
            payer: payer,
            recipient: recipient,
            amount: amount,
            sourceBlockNumber: sourceBlockNumber,
            verifiedAt: uint64(block.timestamp),
            stateRoot: stateRoot,
            verified: true
        });

        totalProofsVerified += 1;
        emit ProofCommitted(sourceTxHash, sourceChainId, payer, amount, stateRoot);
    }

    /// @notice Paid dApp/Agent query that collects protocol revenue for NU (ν) buybacks
    function consumeProof(bytes32 sourceTxHash) external payable returns (CrossChainProof memory) {
        if (msg.value < queryFee) revert InsufficientQueryFee();
        CrossChainProof memory proof = proofs[sourceTxHash];
        if (!proof.verified) revert ProofNotFound();

        totalFeesCollected += msg.value;
        emit ProofQueried(sourceTxHash, msg.sender, msg.value);
        return proof;
    }

    /// @notice Free view helper for explorers and frontend dashboards
    function getProof(bytes32 sourceTxHash) external view returns (CrossChainProof memory) {
        return proofs[sourceTxHash];
    }

    function withdrawFees(address payable to) external onlyOwner {
        uint256 balance = address(this).balance;
        (bool ok, ) = to.call{value: balance}("");
        require(ok, "Transfer failed");
        emit FeesWithdrawn(to, balance);
    }
}
