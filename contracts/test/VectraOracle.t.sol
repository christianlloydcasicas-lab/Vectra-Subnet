// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "forge-std/Test.sol";
import "../src/VectraOracle.sol";

contract VectraOracleTest is Test {
    VectraOracle public oracle;
    address public validator = address(0x1111);
    address public consumer = address(0x2222);
    address public payer = address(0x3333);
    address public recipient = address(0x4444);

    function setUp() public {
        oracle = new VectraOracle(0.001 ether);
        oracle.setValidator(validator, true);
    }

    function testCommitAndConsumeProof() public {
        bytes32 txHash = keccak256("base_sepolia_usdc_payment_1");
        bytes32 stateRoot = keccak256("block_state_root_123");

        vm.prank(validator);
        oracle.commitProof(txHash, 84532, payer, recipient, 100e6, 19500123, stateRoot);

        assertEq(oracle.totalProofsVerified(), 1);

        vm.deal(consumer, 1 ether);
        vm.prank(consumer);
        VectraOracle.CrossChainProof memory proof = oracle.consumeProof{value: 0.001 ether}(txHash);

        assertTrue(proof.verified);
        assertEq(proof.sourceChainId, 84532);
        assertEq(proof.amount, 100e6);
        assertEq(oracle.totalFeesCollected(), 0.001 ether);
    }

    function testRevertUnauthorizedValidator() public {
        bytes32 txHash = keccak256("unauthorized_tx");
        vm.prank(consumer);
        vm.expectRevert(VectraOracle.NotAuthorizedValidator.selector);
        oracle.commitProof(txHash, 84532, payer, recipient, 50e6, 19500124, bytes32(0));
    }
}
