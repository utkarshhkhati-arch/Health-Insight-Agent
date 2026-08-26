-- Run this in the Supabase SQL editor (Project -> SQL Editor -> New query).
-- It creates the two tables the app needs and locks them down with
-- Row Level Security so each user can only ever see their own data.

create extension if not exists "pgcrypto";

-- One row per uploaded report / analysis session
create table if not exists public.sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete cascade not null,
  title text not null default 'Untitled session',
  report_filename text,
  report_text text,
  analysis text,
  created_at timestamptz not null default now()
);

-- Chat messages that belong to a session
create table if not exists public.chat_messages (
  id uuid primary key default gen_random_uuid(),
  session_id uuid references public.sessions(id) on delete cascade not null,
  role text not null check (role in ('user', 'assistant')),
  content text not null,
  created_at timestamptz not null default now()
);

create index if not exists chat_messages_session_id_idx on public.chat_messages(session_id);
create index if not exists sessions_user_id_idx on public.sessions(user_id);

alter table public.sessions enable row level security;
alter table public.chat_messages enable row level security;

-- Sessions: a user may only read/write their own rows
drop policy if exists "sessions_select_own" on public.sessions;
create policy "sessions_select_own" on public.sessions
  for select using (auth.uid() = user_id);

drop policy if exists "sessions_insert_own" on public.sessions;
create policy "sessions_insert_own" on public.sessions
  for insert with check (auth.uid() = user_id);

drop policy if exists "sessions_update_own" on public.sessions;
create policy "sessions_update_own" on public.sessions
  for update using (auth.uid() = user_id);

drop policy if exists "sessions_delete_own" on public.sessions;
create policy "sessions_delete_own" on public.sessions
  for delete using (auth.uid() = user_id);

-- Chat messages: access gated through ownership of the parent session
drop policy if exists "chat_select_via_session" on public.chat_messages;
create policy "chat_select_via_session" on public.chat_messages
  for select using (
    exists (
      select 1 from public.sessions s
      where s.id = chat_messages.session_id and s.user_id = auth.uid()
    )
  );

drop policy if exists "chat_insert_via_session" on public.chat_messages;
create policy "chat_insert_via_session" on public.chat_messages
  for insert with check (
    exists (
      select 1 from public.sessions s
      where s.id = chat_messages.session_id and s.user_id = auth.uid()
    )
  );

drop policy if exists "chat_delete_via_session" on public.chat_messages;
create policy "chat_delete_via_session" on public.chat_messages
  for delete using (
    exists (
      select 1 from public.sessions s
      where s.id = chat_messages.session_id and s.user_id = auth.uid()
    )
  );
