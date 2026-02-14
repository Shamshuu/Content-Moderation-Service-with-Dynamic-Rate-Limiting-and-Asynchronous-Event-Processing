-- Database Initialization Script
-- Creates tables for content moderation system

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Content table: stores submitted content
CREATE TABLE IF NOT EXISTS content (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id VARCHAR(255) NOT NULL,
    text TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create index on user_id for efficient queries
CREATE INDEX IF NOT EXISTS idx_content_user_id ON content(user_id);
CREATE INDEX IF NOT EXISTS idx_content_created_at ON content(created_at);

-- Moderation results table: stores moderation status for each content
CREATE TABLE IF NOT EXISTS moderation_results (
    content_id UUID PRIMARY KEY REFERENCES content(id) ON DELETE CASCADE,
    status VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    moderated_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT chk_status CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED'))
);

-- Create index on status for efficient status queries
CREATE INDEX IF NOT EXISTS idx_moderation_status ON moderation_results(status);

-- Log initialization
DO $$
BEGIN
    RAISE NOTICE 'Database schema initialized successfully';
END $$;
