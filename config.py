"""
EduVerify 2.0 - Configuration Module
===================================
Loads environment variables and defaults for database, mailing, and blockchain.
"""

import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Flask settings
    SECRET_KEY = os.getenv("SECRET_KEY", "eduverify-secret-key-2026-secure-session")
    DEBUG = os.getenv("DEBUG", "False").lower() in ("true", "1", "t")

    # Application URLs
    PORT = int(os.getenv("PORT", "5000"))
    APP_URL = os.getenv("APP_URL", f"http://localhost:{PORT}")
    VERIFY_URL = os.getenv("VERIFY_URL", f"{APP_URL}/?page=verify&cert_id=")

    # MySQL Database (Compatible with MySQL Workbench)
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASS = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "eduverify_v2")

    # Mail Configuration (Gmail SMTP or Custom SMTP)
    MAIL_HOST = os.getenv("MAIL_HOST", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "paraspdalvi07@gmail.com")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "hifnauebnclbkhih")
    MAIL_FROM_EMAIL = os.getenv("MAIL_FROM_EMAIL", "paraspdalvi07@gmail.com")
    MAIL_FROM_NAME = os.getenv("MAIL_FROM_NAME", "EduVerify 2.0")
    MAIL_ENCRYPTION = os.getenv("MAIL_ENCRYPTION", "tls")

    # Ethereum Blockchain Configuration
    ETHEREUM_RPC_URL = os.getenv("ETHEREUM_RPC_URL", "").strip()
    ETHEREUM_PRIVATE_KEY = os.getenv("ETHEREUM_PRIVATE_KEY", "").strip()
    ETHEREUM_CONTRACT_ADDRESS = os.getenv("ETHEREUM_CONTRACT_ADDRESS", "").strip()
