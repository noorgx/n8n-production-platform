-- Second database for the starter workflows' own data (n8n's database stays n8n's).
create database ops;
\c ops
create table leads (
  id bigserial primary key,
  email text not null unique,
  name text not null,
  company text,
  source text not null check (source in ('website', 'event', 'referral', 'ads')),
  message text,
  created_at timestamptz not null default now()
);
create table invoices (
  id bigserial primary key,
  vendor text not null,
  invoice_no text not null,
  invoice_date date,
  currency text not null default 'EUR',
  total numeric(12,2) not null check (total >= 0),
  received_at timestamptz not null default now(),
  unique (vendor, invoice_no)
);
create table review_queue (id bigserial primary key, kind text not null, reason text not null, payload jsonb, created_at timestamptz default now());
create table failures (
  id bigserial primary key,
  workflow text not null,
  execution_id text,
  node text,
  message text,
  url text,
  created_at timestamptz not null default now()
);
