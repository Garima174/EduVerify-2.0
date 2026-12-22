import json
from solcx import compile_standard, install_solc

print("Installing solc 0.8.20 if not present...")
install_solc('0.8.20')

print("Reading Solidity file...")
with open("contracts/EduVerifyCertificates.sol", "r", encoding="utf-8") as f:
    source = f.read()

print("Compiling contract...")
compiled_sol = compile_standard(
    {
        "language": "Solidity",
        "sources": {"EduVerifyCertificates.sol": {"content": source}},
        "settings": {
            "outputSelection": {
                "*": {
                    "*": ["abi", "metadata", "evm.bytecode", "evm.sourceMap"]
                }
            }
        },
    },
    solc_version="0.8.20",
)

contract_data = compiled_sol["contracts"]["EduVerifyCertificates.sol"]["EduVerifyCertificates"]
abi = contract_data["abi"]
bytecode = contract_data["evm"]["bytecode"]["object"]

output = {
    "contractName": "EduVerifyCertificates",
    "abi": abi,
    "bytecode": bytecode
}

with open("contracts/EduVerifyCertificates.json", "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2)

print("Compiled successfully! Saved to contracts/EduVerifyCertificates.json")
print("Bytecode length:", len(bytecode))
print("ABI functions:", [item.get("name") for item in abi if item.get("type") == "function"])
