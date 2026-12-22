// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title EduVerifyCertificates
 * @dev Immutable Certificate Registry on Ethereum Blockchain for EduVerify 2.0
 */
contract EduVerifyCertificates {
    address public owner;

    struct CertificateRecord {
        string certId;
        string studentName;
        string collegeName;
        string degreeType;
        string course;
        uint256 graduationYear;
        string certHash;         // SHA-256 fingerprint of the certificate data
        uint256 timestamp;        // Block timestamp when registered
        address registeredBy;     // Wallet address that issued/recorded
        bool isValid;             // Revocation/validity status
    }

    // Mapping from Certificate ID to CertificateRecord
    mapping(string => CertificateRecord) private certificates;
    
    // Mapping from SHA-256 hash to certId
    mapping(string => string) private hashToCertId;

    // Events
    event CertificateIssued(
        string indexed certId,
        string indexed certHash,
        string studentName,
        string collegeName,
        uint256 timestamp
    );
    event CertificateRevoked(string indexed certId, uint256 timestamp);

    modifier onlyOwner() {
        require(msg.sender == owner, "Only contract owner can perform this action");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    /**
     * @dev Issue and register a certificate on the blockchain
     */
    function issueCertificate(
        string memory _certId,
        string memory _studentName,
        string memory _collegeName,
        string memory _degreeType,
        string memory _course,
        uint256 _graduationYear,
        string memory _certHash
    ) public {
        require(bytes(_certId).length > 0, "Certificate ID cannot be empty");
        require(bytes(_certHash).length > 0, "Certificate hash cannot be empty");
        require(certificates[_certId].timestamp == 0, "Certificate already registered");

        certificates[_certId] = CertificateRecord({
            certId: _certId,
            studentName: _studentName,
            collegeName: _collegeName,
            degreeType: _degreeType,
            course: _course,
            graduationYear: _graduationYear,
            certHash: _certHash,
            timestamp: block.timestamp,
            registeredBy: msg.sender,
            isValid: true
        });

        hashToCertId[_certHash] = _certId;

        emit CertificateIssued(_certId, _certHash, _studentName, _collegeName, block.timestamp);
    }

    /**
     * @dev Verify a certificate by Certificate ID
     */
    function verifyCertificate(string memory _certId) public view returns (
        bool exists,
        bool isValid,
        string memory certId,
        string memory studentName,
        string memory collegeName,
        string memory degreeType,
        string memory course,
        uint256 graduationYear,
        string memory certHash,
        uint256 timestamp,
        address registeredBy
    ) {
        CertificateRecord memory cert = certificates[_certId];
        if (cert.timestamp == 0) {
            return (false, false, "", "", "", "", "", 0, "", 0, address(0));
        }
        return (
            true,
            cert.isValid,
            cert.certId,
            cert.studentName,
            cert.collegeName,
            cert.degreeType,
            cert.course,
            cert.graduationYear,
            cert.certHash,
            cert.timestamp,
            cert.registeredBy
        );
    }

    /**
     * @dev Check if a given hash exists and matches a certificate
     */
    function verifyHash(string memory _certHash) public view returns (bool exists, string memory certId) {
        string memory id = hashToCertId[_certHash];
        if (bytes(id).length > 0) {
            return (true, id);
        }
        return (false, "");
    }
}
