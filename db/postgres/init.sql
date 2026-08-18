-- ============================================================
-- TechGeo Database Initialization Blueprint
-- Phase 1: Identity, Device Binding, Ledger, Organizations, Attendance
-- ============================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ------------------------------------------------------------
-- 1. Global Currency Exchange Oracle
-- ------------------------------------------------------------
CREATE TABLE currency_rates (
    rate_id SERIAL PRIMARY KEY,
    fiat_currency_code VARCHAR(3) UNIQUE NOT NULL,          -- e.g. 'KES', 'USD', 'EUR'
    fiat_per_one_tgd DECIMAL(18, 4) NOT NULL,                -- Conversion rate (e.g. 100.0000)
    last_updated TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Base rate: 100 KES = 1.00 TGD
INSERT INTO currency_rates (fiat_currency_code, fiat_per_one_tgd)
VALUES ('KES', 100.0000),
       ('USD', 0.7800);   -- illustrative

-- ------------------------------------------------------------
-- 2. Identity & Traceback Model (1 Phone : 1 Account)
-- ------------------------------------------------------------
CREATE TABLE users (
    user_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    national_id VARCHAR(50) UNIQUE NOT NULL,                -- Encrypted national identity
    full_name VARCHAR(100) NOT NULL,
    nationality VARCHAR(50) NOT NULL DEFAULT 'Kenyan',
    device_uuid VARCHAR(255) UNIQUE NOT NULL,               -- Hardened hardware ID binding
    phone_number VARCHAR(20),
    tgd_balance DECIMAL(18, 4) NOT NULL DEFAULT 0.0000,
    ai_status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',        -- ACTIVE | RESTRICTED_2DAYS | SUSPENDED
    restriction_expires_at TIMESTAMP WITH TIME ZONE NULL,
    voice_model_id VARCHAR(100),                            -- Unique account-bound voice clone ID
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_users_device_uuid ON users(device_uuid);
CREATE INDEX idx_users_national_id ON users(national_id);

-- ------------------------------------------------------------
-- 3. Corporate Organizational Hierarchies (RBAC)
-- ------------------------------------------------------------
CREATE TABLE organizations (
    org_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    business_name VARCHAR(100) UNIQUE NOT NULL,
    manager_name VARCHAR(100) NOT NULL,
    office_latitude DECIMAL(10, 8) NOT NULL,
    office_longitude DECIMAL(11, 8) NOT NULL,
    office_static_ip VARCHAR(45) NOT NULL,                   -- Corporate IPv4/IPv6
    geofence_radius_m INTEGER NOT NULL DEFAULT 50,           -- 50 m default fence
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE employees (
    employee_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID REFERENCES organizations(org_id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(user_id) ON DELETE SET NULL,
    full_name VARCHAR(100) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'WORKER',             -- CEO | ADMIN | SUPERVISOR | WORKER
    device_uuid VARCHAR(255) UNIQUE NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_employees_org ON employees(org_id);
CREATE INDEX idx_employees_role ON employees(role);

-- ------------------------------------------------------------
-- 4. Double-Entry Atomic Ledger Engine
-- ------------------------------------------------------------
CREATE TABLE ledger_transactions (
    transaction_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sender_user_id UUID REFERENCES users(user_id),
    receiver_user_id UUID REFERENCES users(user_id),
    amount_tgd DECIMAL(18, 4) NOT NULL CHECK (amount_tgd > 0),
    transaction_type VARCHAR(30) NOT NULL,                  -- INTERNAL_TRANSFER | ESCROW_LOCK | MINT | MOVE_TO_EARN
    status VARCHAR(20) NOT NULL DEFAULT 'COMPLETED',        -- PENDING | COMPLETED | FAILED | ESCROW
    reference VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_ledger_sender ON ledger_transactions(sender_user_id);
CREATE INDEX idx_ledger_receiver ON ledger_transactions(receiver_user_id);

-- Atomic Instant Balance Transfer Stored Procedure
CREATE OR REPLACE FUNCTION transfer_tgd(
    p_sender_id UUID,
    p_receiver_id UUID,
    p_amount DECIMAL(18, 4),
    p_type VARCHAR(30) DEFAULT 'INTERNAL_TRANSFER'
) RETURNS BOOLEAN AS $$
DECLARE
    v_sender_balance DECIMAL(18, 4);
BEGIN
    -- Lock sender row
    SELECT tgd_balance INTO v_sender_balance
    FROM users WHERE user_id = p_sender_id FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Sender user not found';
    END IF;

    IF v_sender_balance < p_amount THEN
        RAISE EXCEPTION 'Insufficient TGD funds for transfer.';
    END IF;

    -- Debit sender
    UPDATE users
    SET tgd_balance = tgd_balance - p_amount,
        updated_at = CURRENT_TIMESTAMP
    WHERE user_id = p_sender_id;

    -- Credit receiver
    UPDATE users
    SET tgd_balance = tgd_balance + p_amount,
        updated_at = CURRENT_TIMESTAMP
    WHERE user_id = p_receiver_id;

    -- Ledger record
    INSERT INTO ledger_transactions (sender_user_id, receiver_user_id, amount_tgd, transaction_type)
    VALUES (p_sender_id, p_receiver_id, p_amount, p_type);

    RETURN TRUE;
END;
$$ LANGUAGE plpgsql;

-- ------------------------------------------------------------
-- 5. Fiat Deposit & Mint Records
-- ------------------------------------------------------------
CREATE TABLE fiat_deposits (
    deposit_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(user_id),
    fiat_amount DECIMAL(18, 2) NOT NULL,
    fiat_currency VARCHAR(3) NOT NULL DEFAULT 'KES',
    applied_rate DECIMAL(18, 4) NOT NULL,                   -- Snapshot of oracle rate
    tgd_credited DECIMAL(18, 4) NOT NULL,
    gateway_reference VARCHAR(100) UNIQUE NOT NULL,         -- M-Pesa / Bank reference
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ------------------------------------------------------------
-- 6. Escrow Contracts (Conditional Settlement)
-- ------------------------------------------------------------
CREATE TABLE escrow_contracts (
    escrow_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    payer_user_id UUID REFERENCES users(user_id),
    payee_user_id UUID REFERENCES users(user_id),
    amount_tgd DECIMAL(18, 4) NOT NULL,
    point_a_lat DECIMAL(10, 8),
    point_a_lng DECIMAL(11, 8),
    point_b_lat DECIMAL(10, 8) NOT NULL,
    point_b_lng DECIMAL(11, 8) NOT NULL,
    geofence_radius_m INTEGER DEFAULT 50,
    status VARCHAR(20) NOT NULL DEFAULT 'LOCKED',           -- LOCKED | RELEASED | CANCELLED | EXPIRED
    biometric_required BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    released_at TIMESTAMP WITH TIME ZONE
);

-- ------------------------------------------------------------
-- 7. Attendance & Presence Logs (Dual-Layer: IP + GPS)
-- ------------------------------------------------------------
CREATE TABLE attendance_logs (
    log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    employee_id UUID REFERENCES employees(employee_id) ON DELETE CASCADE,
    clock_in_time TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    verified_ip VARCHAR(45) NOT NULL,
    latitude DECIMAL(10, 8),
    longitude DECIMAL(11, 8),
    verification_status VARCHAR(40) NOT NULL,               -- AUTOMATIC_GEO_MATCH | FAILED_IP | FAILED_GPS
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_attendance_employee ON attendance_logs(employee_id);
CREATE INDEX idx_attendance_time ON attendance_logs(clock_in_time);

-- ------------------------------------------------------------
-- 8. Rule Enforcement / Suspension Log
-- ------------------------------------------------------------
CREATE TABLE ai_suspensions (
    suspension_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(user_id),
    reason VARCHAR(100) NOT NULL,                           -- MOCK_GPS | TELEPORTATION | RULE_BREAK
    suspended_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    lifted BOOLEAN DEFAULT FALSE
);

-- ------------------------------------------------------------
-- Helper: Auto-update updated_at
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION trigger_set_timestamp()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = CURRENT_TIMESTAMP;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER set_timestamp
BEFORE UPDATE ON users
FOR EACH ROW
EXECUTE PROCEDURE trigger_set_timestamp();

-- End of Phase 1 schema
SELECT 'TechGeo Phase 1 PostgreSQL schema initialized successfully.' AS status;
