-- Idempotent schema for the decree archive. Safe to run repeatedly.
create extension if not exists vector;

create table if not exists norms (
    gaceta_id      integer primary key,
    kind           text not null check (kind in ('DS', 'DP')),
    number         integer not null,
    decree_date    date not null,
    published_date date not null,
    edition        text not null,
    summary        text not null,
    text_status    text not null default 'pending'
                   check (text_status in ('pending', 'ok', 'unreadable')),
    unique (kind, number)
);

create table if not exists norm_texts (
    gaceta_id  integer primary key references norms on delete cascade,
    raw_text   text not null,
    method     text not null check (method in ('pdf', 'ocr')),
    page_count integer not null,
    fetched_at timestamptz not null default now()
);

create table if not exists articles (
    gaceta_id integer not null references norms on delete cascade,
    key       text not null,
    kind      text not null check (kind in ('considerando', 'articulo', 'disposicion')),
    number    text not null,
    heading   text,
    chapter   text,
    text      text not null,
    ordinal   integer not null,
    primary key (gaceta_id, key)
);

create table if not exists cited_norms (
    id         serial primary key,
    kind       text not null,
    number     text not null,
    title      text not null,
    text       text not null,
    source     text not null,
    url        text not null,
    fetched_at timestamptz not null default now(),
    unique (kind, number)
);

create table if not exists norm_references (
    id                     serial primary key,
    origin_gaceta_id       integer not null references norms on delete cascade,
    origin_article_key     text,
    target_kind            text not null,
    target_number          text not null,
    target_date            date,
    target_article         text,
    target_paragraph       text,
    target_inciso          text,
    relation               text not null
                           check (relation in ('modifica', 'deroga', 'reglamenta', 'fundamenta', 'cita')),
    raw                    text not null,
    resolution_status      text not null check (resolution_status in ('resuelta', 'sin_resolver')),
    resolved_gaceta_id     integer references norms on delete set null,
    resolved_cited_norm_id integer references cited_norms on delete set null,
    article_found          boolean
);

create table if not exists fichas (
    gaceta_id         integer primary key references norms on delete cascade,
    ficha             jsonb not null,
    model             text not null,
    prompt_version    text not null,
    status            text not null check (status in ('verificada', 'pendiente')),
    validation_errors jsonb not null default '[]',
    generated_at      timestamptz not null default now()
);

create index if not exists norms_summary_fts on norms using gin (to_tsvector('spanish', summary));
create index if not exists articles_text_fts on articles using gin (to_tsvector('spanish', text));
create index if not exists norm_references_target on norm_references (target_kind, target_number);
