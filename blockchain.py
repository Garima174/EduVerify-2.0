"""
EduVerify 2.0 - Blockchain Integration Service
=============================================
Provides Ethereum / Web3 interaction for digital certificate verification,
cryptographic hashing, and smart contract anchoring.
"""

import os
import json
import hashlib
from typing import Optional, Dict, Any
from web3 import Web3
from dotenv import load_dotenv

load_dotenv()

class BlockchainService:
    def __init__(self):
        self.rpc_url = os.getenv("ETHEREUM_RPC_URL", "").strip()
        self.private_key = os.getenv("ETHEREUM_PRIVATE_KEY", "").strip()
        self.contract_address = os.getenv("ETHEREUM_CONTRACT_ADDRESS", "").strip()

        self.w3: Optional[Web3] = None
        self.contract = None
        self.account = None
        self.abi = None
        self.is_ready = False

        self._initialize()

    def _initialize(self):
        """Initializes Web3 connection and smart contract instance."""
        if not self.rpc_url:
            return

        try:
            self.w3 = Web3(Web3.HTTPProvider(self.rpc_url, request_kwargs={"timeout": 10}))
            if not self.w3.is_connected():
                print(f"[Blockchain] Warning: Cannot connect to RPC {self.rpc_url}")
                return

            # Load account if private key provided
            if self.private_key:
                pk = self.private_key if not self.private_key.startswith("0x") else self.private_key[2:]
                self.account = self.w3.eth.account.from_key("0x" + pk)

            # Load contract ABI if contract address provided
            if self.contract_address and Web3.is_address(self.contract_address):
                self.contract_address = Web3.to_checksum_address(self.contract_address)
                artifact_path = os.path.join(os.path.dirname(__file__), "contracts", "EduVerifyCertificates.json")
                if os.path.exists(artifact_path):
                    with open(artifact_path, "r", encoding="utf-8") as f:
                        artifact = json.load(f)
                    self.abi = artifact.get("abi", [])
                    self.contract = self.w3.eth.contract(address=self.contract_address, abi=self.abi)
                    self.is_ready = True
                    print(f"[Blockchain] Connected to smart contract at {self.contract_address}")
        except Exception as e:
            print(f"[Blockchain] Init error: {e}")

    @staticmethod
    def compute_certificate_hash(cert_data: Dict[str, Any]) -> str:
        """
        Computes a deterministic SHA-256 fingerprint for a certificate record.
        Format: 0x + 64 hex characters.
        """
        payload = (
            f"CERT_ID:{cert_data.get('certificate_id', '')}|"
            f"STUDENT_ID:{cert_data.get('student_id', '')}|"
            f"NAME:{cert_data.get('student_name', '')}|"
            f"COLLEGE:{cert_data.get('college_id', '')}|"
            f"DEGREE:{cert_data.get('degree_type', '')}|"
            f"COURSE:{cert_data.get('course', '')}|"
            f"YEAR:{cert_data.get('graduation_year', '')}|"
            f"DATE:{cert_data.get('issue_date', '')}"
        )
        sha = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        return "0x" + sha

    def record_certificate(
        self,
        cert_id: str,
        student_name: str,
        college_name: str,
        degree_type: str,
        course: str,
        graduation_year: int,
        cert_hash: str
    ) -> Dict[str, Any]:
        """
        Records the certificate cryptographic hash on the Ethereum blockchain.
        Falls back to local cryptographic fingerprinting if blockchain credentials are not configured.
        """
        # If Web3 or contract is not ready, return pending/local status
        if not self.is_ready or not self.account or not self.contract:
            return {
                "status": "pending",
                "cert_hash": cert_hash,
                "tx_hash": None,
                "block_number": None,
                "message": "Recorded with cryptographic SHA-256 hash (Blockchain keys not configured in .env)."
            }

        try:
            nonce = self.w3.eth.get_transaction_count(self.account.address)
            gas_price = self.w3.eth.gas_price

            # Call issueCertificate on the smart contract
            tx_func = self.contract.functions.issueCertificate(
                str(cert_id),
                str(student_name),
                str(college_name),
                str(degree_type),
                str(course),
                int(graduation_year),
                str(cert_hash)
            )

            tx_data = tx_func.build_transaction({
                "chainId": self.w3.eth.chain_id,
                "from": self.account.address,
                "nonce": nonce,
                "gasPrice": gas_price
            })

            # Gas estimation with safety margin
            try:
                estimate = self.w3.eth.estimate_gas(tx_data)
                tx_data["gas"] = int(estimate * 1.25)
            except Exception:
                tx_data["gas"] = 350000

            # Sign and send transaction
            signed_tx = self.w3.eth.account.sign_transaction(tx_data, private_key=self.account.key)
            tx_hash_bytes = self.w3.eth.send_raw_transaction(signed_tx.raw_transaction)
            tx_hash = tx_hash_bytes.hex()

            # Wait for receipt
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash_bytes, timeout=60)
            if receipt.status == 1:
                return {
                    "status": "confirmed",
                    "cert_hash": cert_hash,
                    "tx_hash": tx_hash,
                    "block_number": receipt.blockNumber,
                    "gas_used": receipt.gasUsed,
                    "message": f"Successfully confirmed on blockchain block #{receipt.blockNumber}"
                }
            else:
                return {
                    "status": "failed",
                    "cert_hash": cert_hash,
                    "tx_hash": tx_hash,
                    "block_number": None,
                    "message": "Blockchain transaction reverted."
                }
        except Exception as e:
            err_msg = str(e)
            # If already registered on-chain
            if "already registered" in err_msg.lower():
                return {
                    "status": "confirmed",
                    "cert_hash": cert_hash,
                    "tx_hash": None,
                    "block_number": None,
                    "message": "Certificate hash is already recorded on-chain."
                }
            print(f"[Blockchain] Transaction error: {e}")
            return {
                "status": "pending",
                "cert_hash": cert_hash,
                "tx_hash": None,
                "block_number": None,
                "message": f"Cryptographic hash saved; on-chain sync pending: {err_msg[:80]}"
            }

    def verify_on_chain(self, cert_id: str, expected_hash: Optional[str] = None) -> Dict[str, Any]:
        """
        Verifies a certificate directly against the Ethereum blockchain registry.
        """
        if not self.is_ready or not self.contract:
            return {
                "on_chain": False,
                "verified": False,
                "reason": "Blockchain network or contract not connected in .env"
            }

        try:
            res = self.contract.functions.verifyCertificate(cert_id).call()
            # Returns: (exists, isValid, certId, studentName, collegeName, degreeType, course, graduationYear, certHash, timestamp, registeredBy)
            exists = res[0]
            is_valid = res[1]
            stored_hash = res[8]
            timestamp = res[9]
            issuer = res[10]

            if not exists:
                return {
                    "on_chain": True,
                    "verified": False,
                    "reason": "Certificate not found on blockchain registry"
                }

            hash_matches = True
            if expected_hash and stored_hash:
                hash_matches = (expected_hash.lower() == stored_hash.lower())

            return {
                "on_chain": True,
                "verified": is_valid and hash_matches,
                "is_valid": is_valid,
                "cert_id": cert_id,
                "stored_hash": stored_hash,
                "hash_matches": hash_matches,
                "registered_at": timestamp,
                "registered_by": issuer,
                "contract_address": self.contract_address
            }
        except Exception as e:
            return {
                "on_chain": False,
                "verified": False,
                "reason": f"Contract query error: {str(e)[:100]}"
            }

    def get_status(self) -> Dict[str, Any]:
        """Returns the current status of the blockchain node and smart contract."""
        connected = bool(self.w3 and self.w3.is_connected())
        chain_id = None
        latest_block = None
        balance_eth = 0.0

        if connected:
            try:
                chain_id = self.w3.eth.chain_id
                latest_block = self.w3.eth.block_number
                if self.account:
                    bal_wei = self.w3.eth.get_balance(self.account.address)
                    balance_eth = float(self.w3.from_wei(bal_wei, "ether"))
            except Exception:
                pass

        return {
            "connected": connected,
            "rpc_url": self.rpc_url if self.rpc_url else "Not configured",
            "chain_id": chain_id,
            "latest_block": latest_block,
            "contract_address": self.contract_address if self.contract_address else "Not deployed",
            "is_contract_ready": self.is_ready,
            "account_address": self.account.address if self.account else None,
            "account_balance_eth": balance_eth
        }

# Global singleton
blockchain_service = BlockchainService()
