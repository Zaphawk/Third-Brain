-- Research Knowledge Hub initial schema

create extension if not exists pgcrypto;
create extension if not exists vector;

-- Enums
create type content_type as enum ('url', 'pdf', 'image', 'text');
create type processing_status as enum ('pending', 'processing', 'complete', 'failed');
create type theme_scope as enum ('personal', 'team');
create type relation_type as enum ('similar_topic', 'contradicts', 'builds_on', 'references');
create type user_role as enum ('researcher', 'lead', 'admin');

-- Users
create table if not exists users (
  id uuid primary key default gen_random_uuid(),
  email text not null unique,
  display_name text not null,
  avatar_url text,
  role user_role not null default 'researcher',
  created_at timestamptz not null default now()
);

-- Themes
create table if not exists themes (
  id uuid primary key default gen_random_uuid(),
  name varchar(200) not null,
  slug varchar(200) not null unique,
  description text,
  parent_theme_id uuid references themes(id) on delete set null,
  is_system boolean not null default true,
  scope theme_scope not null default 'personal',
  created_by uuid not null references users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Notes
create table if not exists notes (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id),
  raw_content text not null,
  content_type content_type not null,
  extracted_text text,
  summary text,
  embedding vector(1536),
  source_url text,
  source_title text,
  file_path text,
  is_shared boolean not null default false,
  processing_status processing_status not null default 'pending',
  deleted_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Note-theme mapping
create table if not exists note_themes (
  note_id uuid not null references notes(id) on delete cascade,
  theme_id uuid not null references themes(id) on delete cascade,
  confidence real not null check (confidence >= 0 and confidence <= 1),
  confirmed_by_user boolean not null default false,
  created_at timestamptz not null default now(),
  primary key (note_id, theme_id)
);

-- Note relations
create table if not exists note_relations (
  source_note_id uuid not null references notes(id) on delete cascade,
  target_note_id uuid not null references notes(id) on delete cascade,
  relation_type relation_type not null,
  strength real not null check (strength >= 0 and strength <= 1),
  description text,
  created_at timestamptz not null default now(),
  primary key (source_note_id, target_note_id, relation_type),
  constraint note_relations_no_self_reference check (source_note_id <> target_note_id)
);

-- Helpful indexes
create index if not exists idx_notes_user_created_at on notes(user_id, created_at desc);
create index if not exists idx_notes_processing_status on notes(processing_status);
create index if not exists idx_notes_is_shared on notes(is_shared);
create index if not exists idx_note_themes_theme on note_themes(theme_id);
create index if not exists idx_note_relations_source on note_relations(source_note_id);

-- Full-text search vector for notes
alter table notes
  add column if not exists search_tsv tsvector generated always as (
    to_tsvector('english', coalesce(source_title, '') || ' ' || coalesce(summary, '') || ' ' || coalesce(extracted_text, ''))
  ) stored;

create index if not exists idx_notes_search_tsv on notes using gin (search_tsv);

-- Vector similarity index (ivfflat)
create index if not exists idx_notes_embedding_ivfflat
  on notes using ivfflat (embedding vector_cosine_ops)
  with (lists = 100);
