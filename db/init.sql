CREATE DATABASE IF NOT EXISTS it_support_db;
USE it_support_db;

CREATE TABLE IF NOT EXISTS users (
    user_id VARCHAR(20) PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL,
    department VARCHAR(60) NOT NULL,
    account_status ENUM('ACTIVE', 'LOCKED', 'SUSPENDED') DEFAULT 'ACTIVE',
    mfa_enrolled BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS assets (
    asset_tag VARCHAR(20) PRIMARY KEY,
    user_id VARCHAR(20),
    device_model VARCHAR(100) NOT NULL,
    os_version VARCHAR(60) NOT NULL,
    warranty_expiry DATE NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id VARCHAR(20) PRIMARY KEY,
    user_id VARCHAR(20),
    category VARCHAR(50) NOT NULL,
    subject VARCHAR(200) NOT NULL,
    status ENUM('OPEN', 'IN_PROGRESS', 'RESOLVED') DEFAULT 'OPEN',
    priority ENUM('LOW', 'MEDIUM', 'HIGH', 'CRITICAL') DEFAULT 'MEDIUM',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

INSERT INTO users VALUES
('USR-1001', 'Alice Tan', 'alice.tan@corp.example.com', 'Finance', 'LOCKED', TRUE),
('USR-1002', 'Marcus Lee', 'marcus.lee@corp.example.com', 'Engineering', 'ACTIVE', TRUE),
('USR-1003', 'Priya Nair', 'priya.nair@corp.example.com', 'HR', 'ACTIVE', FALSE);

INSERT INTO assets VALUES
('AST-501', 'USR-1001', 'ThinkPad X1 Carbon Gen 11', 'Windows 11 Pro 23H2', '2026-11-30'),
('AST-502', 'USR-1002', 'MacBook Pro 14 M3', 'macOS Sonoma 14.5', '2027-03-15'),
('AST-503', 'USR-1003', 'Dell Latitude 7440', 'Windows 11 Pro 23H2', '2025-08-20');

INSERT INTO tickets VALUES
('TKT-9001', 'USR-1001', 'Identity & Access', 'VPN Error 789 & AD Account Locked after password rotation', 'OPEN', 'HIGH'),
('TKT-9002', 'USR-1002', 'Hardware', 'Docker Desktop WSL2 high memory consumption on laptop', 'IN_PROGRESS', 'MEDIUM'),
('TKT-9003', 'USR-1003', 'Security', 'MFA token re-enrollment required on new phone', 'OPEN', 'HIGH');
