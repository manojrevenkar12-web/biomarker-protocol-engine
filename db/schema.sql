-- Postgres schema for the engine. pgvector holds the evidence library; panels keep both the raw report and what
-- the parser made of it, so every protocol can be traced back to the exact lab line.
create extension if not exists vector;

create table if not exists evidence_docs (
  id        text primary key,
  title     text not null,
  topics    text[] not null,          -- finding and protocol-item ids the document may be cited for
  text      text not null,
  embedding vector(512) not null
);
create index if not exists evidence_docs_embedding on evidence_docs using hnsw (embedding vector_cosine_ops);
create index if not exists evidence_docs_topics on evidence_docs using gin (topics);

create table if not exists panels (
  id           bigserial primary key,
  user_id      text not null,
  lab          text not null,
  collected_at date not null,
  report       text not null,         -- exactly what the lab sent
  values       jsonb not null,        -- canonical values the parser accepted
  quarantined  jsonb not null,        -- results put aside, with reasons
  flags        text[] not null default '{}'
);
create index if not exists panels_user on panels (user_id, collected_at);

create table if not exists assessments (
  id          bigserial primary key,
  panel_id    bigint not null references panels (id),
  design      text not null,
  level       text not null,          -- none | physician | urgent
  body        jsonb not null,         -- findings, items, citations, fallbacks, trace
  reviewed_by text,                   -- the physician who signed it off
  created_at  timestamptz not null default now()
);

create table if not exists alias_proposals (   -- unknown test names the model mapped; a person confirms before they become aliases
  lab text not null, test_name text not null, unit text, proposed text not null, status text not null default 'pending',
  primary key (lab, test_name)
);
