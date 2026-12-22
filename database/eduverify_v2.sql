-- ============================================================
-- EduVerify 2.0 - Database Schema with Blockchain Support
-- Database: eduverify_v2 (Compatible with MySQL Workbench)
-- ============================================================

CREATE DATABASE IF NOT EXISTS eduverify_v2 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE eduverify_v2;

-- ============================================================
-- Table: super_admin
-- ============================================================
CREATE TABLE IF NOT EXISTS `super_admin` (
  `id` INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  `username` VARCHAR(100) NOT NULL UNIQUE,
  `password` VARCHAR(255) NOT NULL,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Default Super Admin: username=superadmin | password=Admin@1234
INSERT INTO `super_admin` (`username`, `password`) VALUES
('superadmin', '$2b$12$zC8ecCF6q4f/VwEhvydk8ONRYBs70kJJhK/5OGKADnVTDtdRjoDwq')
ON DUPLICATE KEY UPDATE `password` = '$2b$12$zC8ecCF6q4f/VwEhvydk8ONRYBs70kJJhK/5OGKADnVTDtdRjoDwq';

-- ============================================================
-- Table: colleges
-- ============================================================
CREATE TABLE IF NOT EXISTS `colleges` (
  `id` INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  `college_name` VARCHAR(255) NOT NULL,
  `official_email` VARCHAR(255) NOT NULL UNIQUE,
  `username` VARCHAR(100) NOT NULL UNIQUE,
  `password` VARCHAR(255) NOT NULL,
  `status` ENUM('active','inactive') NOT NULL DEFAULT 'active',
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Sample College (username=greenfield | password=College@1234)
INSERT INTO `colleges` (`college_name`, `official_email`, `username`, `password`, `status`) VALUES
('Greenfield Institute of Technology', 'admin@greenfield.edu', 'greenfield', '$2b$12$3c9E9ULb2EWevs/E.CrgDuAMIyihWKjYgjucaVM7bKO9DSU.5A9jG', 'active')
ON DUPLICATE KEY UPDATE `password` = '$2b$12$3c9E9ULb2EWevs/E.CrgDuAMIyihWKjYgjucaVM7bKO9DSU.5A9jG';

-- ============================================================
-- Table: certificates
-- ============================================================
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
  INDEX `idx_certificate_id` (`certificate_id`),
  INDEX `idx_blockchain_hash` (`blockchain_hash`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Sample Certificates for Greenfield (college_id = 1)
INSERT INTO `certificates`
  (`college_id`, `student_id`, `certificate_id`, `student_name`, `student_email`, `student_phone`, `degree_type`, `course`, `graduation_year`, `issue_date`, `template`, `blockchain_hash`, `blockchain_status`)
VALUES
(1, 'STU-2026-A1B2C3', 'CERT-2026-X9Y8Z7', 'Rahul Sharma',      'rahul.sharma@example.com',   '9876543210', 'B.Tech', 'Computer Science Engineering', 2026, '2026-06-01', 'modern',  '0x4f8a8b1a3c7e9d2f0b5a6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f', 'confirmed'),
(1, 'STU-2026-D4E5F6', 'CERT-2026-P3Q2R1', 'Priya Patel',       'priya.patel@example.com',    '9812345678', 'MBA',    'Business Administration',     2026, '2026-06-01', 'royal',   '0x1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b', 'confirmed'),
(1, 'STU-2026-G7H8I9', 'CERT-2026-M6N5O4', 'Ankit Verma',       'ankit.verma@example.com',    '9800011122', 'M.Tech', 'Artificial Intelligence',     2026, '2026-06-01', 'classic', '0x8f7e6d5c4b3a2f1e0d9c8b7a6f5e4d3c2b1a0f9e8d7c6b5a4f3e2d1c0b9a8f7e', 'confirmed'),
(1, 'STU-2026-J1K2L3', 'CERT-2026-T3U2V1', 'Sneha Gupta',       'sneha.gupta@example.com',    '9833344455', 'B.Sc',   'Physics',                     2026, '2026-06-01', 'minimal', '0x3c2b1a0f9e8d7c6b5a4f3e2d1c0b9a8f7e6d5c4b3a2f1e0d9c8b7a6f5e4d3c2b', 'confirmed'),
(1, 'STU-2026-M4N5O6', 'CERT-2026-W9X8Y7', 'Mohammed Rizwan',   'rizwan.m@example.com',       '9855566677', 'MCA',    'Computer Applications',       2026, '2026-06-01', 'modern',  '0x7e6d5c4b3a2f1e0d9c8b7a6f5e4d3c2b1a0f9e8d7c6b5a4f3e2d1c0b9a8f7e6d', 'confirmed')
ON DUPLICATE KEY UPDATE `student_name` = VALUES(`student_name`);
