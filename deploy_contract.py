"""
EduVerify 2.0 - Smart Contract Deployment Tool
==============================================
Deploys the EduVerifyCertificates contract to your configured Ethereum RPC network
(Sepolia, Mainnet, Polygon, Local Ganache/Anvil, etc.) and automatically updates .env.
"""

import os
import sys
import json
import re
from web3 import Web3
from dotenv import load_dotenv

# Load environment
load_dotenv()

RPC_URL = os.getenv("ETHEREUM_RPC_URL", "").strip()
PRIVATE_KEY = os.getenv("ETHEREUM_PRIVATE_KEY", "").strip()

def update_env_file(key: str, value: str):
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.exists(env_path):
        with open(env_path, "w", encoding="utf-8") as f:
            f.write(f"{key}={value}\n")
        return

    with open(env_path, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = rf"^{key}=.*$"
    if re.search(pattern, content, flags=re.MULTILINE):
        new_content = re.sub(pattern, f"{key}={value}", content, flags=re.MULTILINE)
    else:
        new_content = content.rstrip() + f"\n{key}={value}\n"

    with open(env_path, "w", encoding="utf-8") as f:
        f.write(new_content)

def main():
    print("=" * 60)
    print("🎓 EduVerify 2.0 - Blockchain Smart Contract Deployment")
    print("=" * 60)

    if not RPC_URL:
        print("\n❌ Error: ETHEREUM_RPC_URL is missing in your .env file.")
        print("Please set your RPC URL (e.g. Infura/Alchemy/Sepolia/Localhost) in .env first.")
        sys.exit(1)

    if not PRIVATE_KEY:
        print("\n❌ Error: ETHEREUM_PRIVATE_KEY is missing in your .env file.")
        print("Please set your wallet private key in .env first.")
        sys.exit(1)

    # Clean private key prefix if user included 0x
    pk = PRIVATE_KEY if not PRIVATE_KEY.startswith("0x") else PRIVATE_KEY[2:]

    print(f"\n[*] Connecting to Ethereum RPC: {RPC_URL}...")
    w3 = Web3(Web3.HTTPProvider(RPC_URL))

    if not w3.is_connected():
        print("❌ Failed to connect to Ethereum RPC endpoint. Please verify the URL and network connection.")
        sys.exit(1)

    chain_id = w3.eth.chain_id
    print(f"✅ Connected! Chain ID: {chain_id}")

    try:
        account = w3.eth.account.from_key("0x" + pk)
    except Exception as e:
        print(f"❌ Invalid private key: {e}")
        sys.exit(1)

    balance_wei = w3.eth.get_balance(account.address)
    balance_eth = w3.from_wei(balance_wei, "ether")
    print(f"[*] Deployer Account: {account.address}")
    print(f"[*] Account Balance:  {balance_eth:.6f} ETH")

    if balance_wei == 0:
        print("\n⚠️ WARNING: Your account balance is 0 ETH. You need testnet ETH for gas to deploy.")
        print("For Sepolia, you can get free test ETH at https://sepoliafaucet.com or https://faucets.chain.link")

    # Load compiled contract
    artifact_path = os.path.join(os.path.dirname(__file__), "contracts", "EduVerifyCertificates.json")
    if not os.path.exists(artifact_path):
        print(f"❌ Contract artifact not found at {artifact_path}. Run python compile_contract.py first.")
        sys.exit(1)

    with open(artifact_path, "r", encoding="utf-8") as f:
        artifact = json.load(f)

    abi = artifact["abi"]
    bytecode = artifact["bytecode"]

    print("\n[*] Preparing contract deployment transaction...")
    Contract = w3.eth.contract(abi=abi, bytecode=bytecode)

    nonce = w3.eth.get_transaction_count(account.address)
    gas_price = w3.eth.gas_price

    tx_data = Contract.constructor().build_transaction({
        "chainId": chain_id,
        "from": account.address,
        "nonce": nonce,
        "gasPrice": gas_price,
    })

    # Estimate gas
    try:
        gas_estimate = w3.eth.estimate_gas(tx_data)
        tx_data["gas"] = int(gas_estimate * 1.2)
    except Exception:
        tx_data["gas"] = 3000000

    print(f"[*] Signing transaction with account {account.address}...")
    signed_tx = w3.eth.account.sign_transaction(tx_data, private_key="0x" + pk)

    print("[*] Broadcasting deployment transaction to blockchain...")
    tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
    print(f"[*] Transaction Hash: {tx_hash.hex()}")
    print("[*] Waiting for transaction confirmation on blockchain...")

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)

    if receipt.status == 1:
        contract_address = receipt.contractAddress
        print("\n" + "=" * 60)
        print("🎉 CONTRACT DEPLOYED SUCCESSFULLY!")
        print("=" * 60)
        print(f"📍 Contract Address: {contract_address}")
        print(f"📦 Block Number:     {receipt.blockNumber}")
        print(f"⛽ Gas Used:         {receipt.gasUsed}")
        print(f"🔗 Tx Hash:          {tx_hash.hex()}")

        # Update .env
        update_env_file("ETHEREUM_CONTRACT_ADDRESS", contract_address)
        print(f"\n✅ Automatically updated ETHEREUM_CONTRACT_ADDRESS in .env!")
        print("=" * 60)
    else:
        print("\n❌ Deployment transaction failed or reverted.")
        sys.exit(1)

if __name__ == "__main__":
    main()
