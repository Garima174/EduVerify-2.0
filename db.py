"""
EduVerify 2.0 - Database Management Layer
========================================
MySQL database connections, auto-initialization, schema migrations, and query helpers.
"""

import secrets
from datetime import datetime
from typing import Optional, Dict, Any, List
import pymysql
import pymysql.cursors
import bcrypt
from config import Config

def get_connection(database: Optional[str] = None):
    """Returns a PyMySQL connection with dictionary cursors."""
    db_name = database if database is not None else Config.DB_NAME
    return pymysql.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASS,
        database=db_name,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True
    )

def hash_password(password: str) -> str:
    """Generates a secure bcrypt password hash."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

def verify_password(password: str, hashed: str) -> bool:
    """
    Verifies a plain-text password against a stored bcrypt hash.
    Supports both PHP $2y$ and Python $2b$ prefixes.
    """
    if not hashed:
        return False
    try:
        # Convert PHP $2y$ to $2b$ for python-bcrypt compatibility
        compat_hash = hashed
        if compat_hash.startswith("$2y$"):
            compat_hash = "$2b$" + compat_hash[4:]
        
        return bcrypt.checkpw(password.encode("utf-8"), compat_hash.encode("utf-8"))
    except Exception as e:
        print(f"[Auth] Password verify exception: {e}")
        return False

def generate_student_id() -> str:
    year = datetime.now().year
    rand = secrets.token_hex(3).upper()[:6]
    return f"STU-{year}-{rand}"

def generate_certificate_id() -> str:
    year = datetime.now().year
    rand = secrets.token_hex(3).upper()[:6]
    return f"CERT-{year}-{rand}"

def unique_student_id(conn) -> str:
    while True:
        sid = generate_student_id()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM certificates WHERE student_id = %s LIMIT 1", (sid,))
            if not cur.fetchone():
                return sid

def unique_certificate_id(conn) -> str:
    while True:
        cid = generate_certificate_id()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM certificates WHERE certificate_id = %s LIMIT 1", (cid,))
            if not cur.fetchone():
                return cid

def init_db():
    """
    Ensures the MySQL database and all tables exist.
    Performs automatic non-destructive column migrations (e.g. for blockchain fields).
    """
    try:
        # Step 1: Connect to MySQL server without selecting database to ensure database exists
        server_conn = pymysql.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASS,
            charset="utf8mb4",
            autocommit=True
        )
        with server_conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
        server_conn.close()

        # Step 2: Connect to the database and create tables if not existing
        conn = get_connection()
        with conn.cursor() as cur:
            # super_admin table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS `super_admin` (
                `id` INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                `username` VARCHAR(100) NOT NULL UNIQUE,
                `password` VARCHAR(255) NOT NULL,
                `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)

            # colleges table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS `colleges` (
                `id` INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                `college_name` VARCHAR(255) NOT NULL,
                `official_email` VARCHAR(255) NOT NULL UNIQUE,
                `username` VARCHAR(100) NOT NULL UNIQUE,
                `password` VARCHAR(255) NOT NULL,
                `status` ENUM('active','inactive') NOT NULL DEFAULT 'active',
                `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)

            # certificates table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS `certificates` (
                `id` INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                `college_id` INT UNSIGNED NOT NULL,
                `student_id` VARCHAR(30) NOT NULL UNIQUE,
                `certificate_id` VARCHAR(30) NOT NULL UNIQUE,
                `student_name` VARCHAR(255) NOT NULL,
                `student_email` VARCHAR(255) NOT NULL,
                `student_phone` VARCHAR(20) DEFAULT NULL,
                `degree_type` VARCHAR(100) NOT NULL,
                `course` VARCHAR(255) NOT NULL,
                `graduation_year` YEAR NOT NULL,
                `issue_date` DATE NOT NULL,
                `template` ENUM('classic','modern','royal','minimal') NOT NULL DEFAULT 'classic',
                `pdf_path` VARCHAR(500) DEFAULT NULL,
                `blockchain_hash` VARCHAR(66) DEFAULT NULL,
                `blockchain_tx` VARCHAR(66) DEFAULT NULL,
                `blockchain_block` INT UNSIGNED DEFAULT NULL,
                `blockchain_status` ENUM('not_recorded','pending','confirmed','failed') DEFAULT 'not_recorded',
                `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT `fk_college` FOREIGN KEY (`college_id`) REFERENCES `colleges`(`id`) ON DELETE CASCADE ON UPDATE CASCADE,
                INDEX `idx_college_id` (`college_id`),
                INDEX `idx_student_id` (`student_id`),
                INDEX `idx_certificate_id` (`certificate_id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)

            # Check and add blockchain columns if migrating an existing database
            cur.execute("SHOW COLUMNS FROM `certificates` LIKE 'blockchain_hash'")
            if not cur.fetchone():
                print("[DB Migration] Adding blockchain columns to existing certificates table...")
                cur.execute("""
                ALTER TABLE `certificates`
                    ADD COLUMN `blockchain_hash` VARCHAR(66) DEFAULT NULL AFTER `pdf_path`,
                    ADD COLUMN `blockchain_tx` VARCHAR(66) DEFAULT NULL AFTER `blockchain_hash`,
                    ADD COLUMN `blockchain_block` INT UNSIGNED DEFAULT NULL AFTER `blockchain_tx`,
                    ADD COLUMN `blockchain_status` ENUM('not_recorded','pending','confirmed','failed') DEFAULT 'not_recorded' AFTER `blockchain_block`;
                """)

            # Seed super admin if not present
            cur.execute("SELECT id, password FROM `super_admin` WHERE `username` = 'superadmin' LIMIT 1")
            admin_row = cur.fetchone()
            if not admin_row:
                admin_pw_hash = hash_password("Admin@1234")
                cur.execute("INSERT INTO `super_admin` (`username`, `password`) VALUES (%s, %s)", ('superadmin', admin_pw_hash))
                print("[DB] Default Super Admin created: superadmin | Admin@1234")
            elif not verify_password("Admin@1234", admin_row["password"]):
                # If old dummy hash exists, update it so Admin@1234 works directly
                new_hash = hash_password("Admin@1234")
                cur.execute("UPDATE `super_admin` SET `password` = %s WHERE `id` = %s", (new_hash, admin_row["id"]))

            # Seed sample college if empty
            cur.execute("SELECT id, password FROM `colleges` WHERE `username` = 'greenfield' LIMIT 1")
            college_row = cur.fetchone()
            if not college_row:
                college_pw_hash = hash_password("College@1234")
                cur.execute("""
                INSERT INTO `colleges` (`college_name`, `official_email`, `username`, `password`, `status`)
                VALUES (%s, %s, %s, %s, 'active')
                """, ('Greenfield Institute of Technology', 'admin@greenfield.edu', 'greenfield', college_pw_hash))
                print("[DB] Sample College created: greenfield | College@1234")
            elif not verify_password("College@1234", college_row["password"]):
                new_hash = hash_password("College@1234")
                cur.execute("UPDATE `colleges` SET `password` = %s WHERE `id` = %s", (new_hash, college_row["id"]))

        conn.close()
        print("[SUCCESS] MySQL Database initialized successfully.")
    except Exception as e:
        print(f"[NOTE] Database Connection: {e}")
        print("Ensure MySQL is running in MySQL Workbench and DB_PASSWORD in .env is set.")
