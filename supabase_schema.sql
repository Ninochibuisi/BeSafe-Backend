-- BeSafe AI Database Schema for Supabase
-- Run this in Supabase SQL Editor

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Users table
CREATE TABLE users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email text UNIQUE NOT NULL,
  password_hash text,
  display_name text,
  country text,
  is_verified boolean DEFAULT false,
  created_at timestamptz DEFAULT now()
);

-- Create index on email for faster lookups
CREATE INDEX idx_users_email ON users(email);

-- Plans table
CREATE TABLE plans (
  id serial PRIMARY KEY,
  slug text UNIQUE NOT NULL,
  name text NOT NULL,
  currency text NOT NULL,
  amount integer NOT NULL, -- cents or kobo
  features jsonb DEFAULT '[]'::jsonb,
  popular boolean DEFAULT false,
  created_at timestamptz DEFAULT now()
);

-- Insert default plans
INSERT INTO plans (slug, name, currency, amount, features, popular) VALUES
-- Nigerian plans (amounts in kobo)
('ng-basic', 'Basic', 'NGN', 500000, '["1 live session / month", "Chat with BeSafe", "Mood tracking", "Journal"]', false),
('ng-pro', 'Pro', 'NGN', 1000000, '["3 live sessions / month", "Chat with BeSafe", "Mood tracking", "Journal", "Priority support"]', true),
('ng-premium', 'Premium', 'NGN', 1500000, '["Unlimited sessions", "Chat with BeSafe", "Mood tracking", "Journal", "Priority support", "Personal therapist"]', false),

-- USD plans (amounts in cents)
('usd-basic', 'Basic', 'USD', 500, '["1 live session / month", "Chat with BeSafe", "Mood tracking", "Journal"]', false),
('usd-pro', 'Pro', 'USD', 1500, '["3 live sessions / month", "Chat with BeSafe", "Mood tracking", "Journal", "Priority support"]', true),
('usd-premium', 'Premium', 'USD', 2500, '["Unlimited sessions", "Chat with BeSafe", "Mood tracking", "Journal", "Priority support", "Personal therapist"]', false);

-- Subscriptions table
CREATE TABLE subscriptions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid REFERENCES users(id) ON DELETE CASCADE,
  plan_id int REFERENCES plans(id),
  provider text NOT NULL, -- stripe, paystack
  provider_subscription_id text,
  status text NOT NULL, -- active, cancelled, pending
  started_at timestamptz,
  expires_at timestamptz,
  created_at timestamptz DEFAULT now()
);

-- Create indexes for subscriptions
CREATE INDEX idx_subscriptions_user_id ON subscriptions(user_id);
CREATE INDEX idx_subscriptions_status ON subscriptions(status);

-- Journals table
CREATE TABLE journals (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid REFERENCES users(id) ON DELETE CASCADE,
  title text,
  content text NOT NULL,
  mood smallint CHECK (mood >= 1 AND mood <= 10),
  created_at timestamptz DEFAULT now()
);

-- Create index for journals
CREATE INDEX idx_journals_user_id ON journals(user_id);
CREATE INDEX idx_journals_created_at ON journals(created_at DESC);

-- Conversations table
CREATE TABLE conversations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid REFERENCES users(id) ON DELETE CASCADE,
  title text,
  created_at timestamptz DEFAULT now()
);

-- Create index for conversations
CREATE INDEX idx_conversations_user_id ON conversations(user_id);

-- Messages table
CREATE TABLE messages (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id uuid REFERENCES conversations(id) ON DELETE CASCADE,
  role text CHECK (role IN ('system','user','assistant')) NOT NULL,
  content text NOT NULL,
  tokens_used integer DEFAULT 0,
  metadata jsonb DEFAULT '{}'::jsonb,
  created_at timestamptz DEFAULT now()
);

-- Create indexes for messages
CREATE INDEX idx_messages_conversation_id ON messages(conversation_id);
CREATE INDEX idx_messages_created_at ON messages(created_at DESC);

-- Moderation incidents table (for safety tracking)
CREATE TABLE moderation_incidents (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid REFERENCES users(id) ON DELETE CASCADE,
  message_content text NOT NULL,
  flagged_categories jsonb DEFAULT '{}'::jsonb,
  severity text DEFAULT 'medium',
  reviewed boolean DEFAULT false,
  created_at timestamptz DEFAULT now()
);

-- Create index for moderation incidents
CREATE INDEX idx_moderation_incidents_reviewed ON moderation_incidents(reviewed);
CREATE INDEX idx_moderation_incidents_user_id ON moderation_incidents(user_id);

-- Token usage tracking table (for cost monitoring)
CREATE TABLE token_usage (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid REFERENCES users(id) ON DELETE CASCADE,
  date date DEFAULT CURRENT_DATE,
  tokens_used integer DEFAULT 0,
  requests_count integer DEFAULT 0,
  created_at timestamptz DEFAULT now(),
  UNIQUE(user_id, date)
);

-- Create index for token usage
CREATE INDEX idx_token_usage_user_date ON token_usage(user_id, date);

-- Row Level Security (RLS) policies
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE journals ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE token_usage ENABLE ROW LEVEL SECURITY;

-- Users can only see their own data
CREATE POLICY "Users can view own profile" ON users FOR SELECT USING (auth.uid() = id);
CREATE POLICY "Users can update own profile" ON users FOR UPDATE USING (auth.uid() = id);

-- Journal policies
CREATE POLICY "Users can view own journals" ON journals FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "Users can insert own journals" ON journals FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "Users can update own journals" ON journals FOR UPDATE USING (auth.uid() = user_id);
CREATE POLICY "Users can delete own journals" ON journals FOR DELETE USING (auth.uid() = user_id);

-- Conversation policies
CREATE POLICY "Users can view own conversations" ON conversations FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "Users can insert own conversations" ON conversations FOR INSERT WITH CHECK (auth.uid() = user_id);

-- Message policies
CREATE POLICY "Users can view own messages" ON messages FOR SELECT USING (
  auth.uid() = (SELECT user_id FROM conversations WHERE id = conversation_id)
);
CREATE POLICY "Users can insert own messages" ON messages FOR INSERT WITH CHECK (
  auth.uid() = (SELECT user_id FROM conversations WHERE id = conversation_id)
);

-- Subscription policies
CREATE POLICY "Users can view own subscriptions" ON subscriptions FOR SELECT USING (auth.uid() = user_id);

-- Token usage policies
CREATE POLICY "Users can view own token usage" ON token_usage FOR SELECT USING (auth.uid() = user_id);

-- Plans are public (no RLS needed)
-- Moderation incidents are admin-only (no user policies)

-- Functions for token usage tracking
CREATE OR REPLACE FUNCTION increment_token_usage(p_user_id uuid, p_tokens integer)
RETURNS void AS $$
BEGIN
  INSERT INTO token_usage (user_id, tokens_used, requests_count)
  VALUES (p_user_id, p_tokens, 1)
  ON CONFLICT (user_id, date)
  DO UPDATE SET
    tokens_used = token_usage.tokens_used + p_tokens,
    requests_count = token_usage.requests_count + 1;
END;
$$ LANGUAGE plpgsql;

-- Function to get user's daily token usage
CREATE OR REPLACE FUNCTION get_daily_token_usage(p_user_id uuid)
RETURNS integer AS $$
BEGIN
  RETURN COALESCE(
    (SELECT tokens_used FROM token_usage WHERE user_id = p_user_id AND date = CURRENT_DATE),
    0
  );
END;
$$ LANGUAGE plpgsql;
