-- ====================================================================
-- Post Project Manager - Supabase SQL Schema (Real-Time Multi-User Sync)
-- ====================================================================
-- Run this script in your Supabase SQL Editor (https://supabase.com/dashboard)
-- to create the necessary tables and allow anonymous client sync.

-- 1. Active Locks (Concurrency & Shot Locking)
create table if not exists public.active_locks (
    project_uuid text not null,
    shot_key text not null,
    user_name text not null,
    client_id text not null,
    software text default 'DCC',
    version text default 'v001',
    updated_at timestamptz default now(),
    primary key (project_uuid, shot_key)
);

-- 2. Published Versions (Version Freeze & Audit)
create table if not exists public.published_versions (
    project_uuid text not null,
    shot_key text not null,
    version text not null,
    published_by text not null,
    notes text default '',
    published_at text default '',
    created_at timestamptz default now(),
    primary key (project_uuid, shot_key, version)
);

-- 3. Activity Feed (Timeline & Real-Time Audit Log)
create table if not exists public.activity_feed (
    id uuid default gen_random_uuid() primary key,
    project_uuid text not null,
    user_name text not null,
    action_type text not null,
    message text not null,
    created_at timestamptz default now()
);

-- 4. Shots Status (Collaborative Shot Tracking & Notes)
create table if not exists public.shots_status (
    project_uuid text not null,
    shot_key text not null,
    status text default 'Not Started',
    notes text default '',
    updated_by text default '',
    updated_at timestamptz default now(),
    primary key (project_uuid, shot_key)
);

-- Enable Row Level Security (RLS) but allow anonymous read/write for studio collaboration
alter table public.active_locks enable row level security;
alter table public.published_versions enable row level security;
alter table public.activity_feed enable row level security;
alter table public.shots_status enable row level security;

-- Policies for public / anon access
create policy "Allow anon full access on active_locks"
    on public.active_locks for all
    using (true)
    with check (true);

create policy "Allow anon full access on published_versions"
    on public.published_versions for all
    using (true)
    with check (true);

create policy "Allow anon full access on activity_feed"
    on public.activity_feed for all
    using (true)
    with check (true);

create policy "Allow anon full access on shots_status"
    on public.shots_status for all
    using (true)
    with check (true);

-- Enable Realtime publication for tables
alter publication supabase_realtime add table public.active_locks;
alter publication supabase_realtime add table public.published_versions;
alter publication supabase_realtime add table public.activity_feed;
alter publication supabase_realtime add table public.shots_status;
