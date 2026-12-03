-- CampusMind shared-demo schema.
-- The Streamlit server uses the service-role key; browser roles receive no
-- table or RPC grants. Keep the Storage bucket private.

create extension if not exists vector with schema extensions;

create table if not exists public.documents (
    id text primary key,
    source_name text not null,
    status text not null default 'processed',
    total_pages integer not null default 0 check (total_pages >= 0),
    chunk_count integer not null default 0 check (chunk_count >= 0),
    pdf_sha256 char(64),
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.document_chunks (
    id text primary key,
    document_id text not null references public.documents(id) on delete cascade,
    source_name text not null,
    page integer not null check (page > 0),
    total_pages integer not null default 0 check (total_pages >= 0),
    chunk_index integer not null check (chunk_index >= 0),
    content text not null,
    embedding extensions.vector(384) not null,
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    unique (document_id, page, chunk_index)
);

create index if not exists idx_document_chunks_document_page
    on public.document_chunks(document_id, page, chunk_index);

-- The local Chroma constructor does not set a metric; its default is L2.
-- The configured retrieval threshold remains adjustable by the application.
create index if not exists idx_document_chunks_embedding_l2
    on public.document_chunks
    using hnsw (embedding extensions.vector_l2_ops);

create table if not exists public.workspace_conversations (
    id text primary key,
    title text not null,
    source_filenames_json jsonb not null default '[]'::jsonb,
    created_at timestamptz not null,
    updated_at timestamptz not null
);

create table if not exists public.workspace_items (
    id text primary key,
    conversation_id text references public.workspace_conversations(id)
        on delete cascade,
    turn_id text,
    title text not null,
    category text not null check (
        category in (
            'my_documents',
            'my_questions',
            'ai_study_notes',
            'exam_preparation'
        )
    ),
    item_type text not null,
    input_text text not null default '',
    content text not null default '',
    document_id text,
    document_ids_json jsonb not null default '[]'::jsonb,
    source_filenames_json jsonb not null default '[]'::jsonb,
    page_references_json jsonb not null default '[]'::jsonb,
    metadata_json jsonb not null default '{}'::jsonb,
    created_at timestamptz not null,
    updated_at timestamptz not null
);

create table if not exists public.workspace_quiz_attempts (
    id text primary key,
    document_id text not null,
    source_name text not null,
    subject text not null,
    title text not null,
    total_questions integer not null check (total_questions > 0),
    correct_count integer not null check (
        correct_count >= 0 and correct_count <= total_questions
    ),
    percentage double precision not null check (
        percentage >= 0 and percentage <= 100
    ),
    questions_json jsonb not null,
    completed_at timestamptz not null
);

create table if not exists public.workspace_flashcard_decks (
    id text primary key,
    document_id text not null,
    source_name text not null,
    subject text not null,
    title text not null,
    created_at timestamptz not null,
    updated_at timestamptz not null
);

create table if not exists public.workspace_flashcards (
    id text primary key,
    deck_id text not null references public.workspace_flashcard_decks(id)
        on delete cascade,
    position integer not null check (position >= 0),
    question text not null,
    answer text not null,
    source_pages_json jsonb not null default '[]'::jsonb,
    review_status text not null default 'new' check (
        review_status in ('new', 'known', 'revision')
    ),
    reviewed_at timestamptz,
    unique (deck_id, position)
);

create index if not exists idx_workspace_items_category_created
    on public.workspace_items(category, created_at desc);
create index if not exists idx_workspace_items_conversation
    on public.workspace_items(conversation_id, created_at);
create index if not exists idx_workspace_items_turn
    on public.workspace_items(turn_id);
create unique index if not exists idx_workspace_documents_document_id
    on public.workspace_items(document_id)
    where category = 'my_documents' and document_id is not null;
create index if not exists idx_workspace_conversations_updated
    on public.workspace_conversations(updated_at desc);
create index if not exists idx_workspace_quiz_completed
    on public.workspace_quiz_attempts(completed_at desc);
create index if not exists idx_workspace_quiz_subject
    on public.workspace_quiz_attempts(subject, completed_at desc);
create index if not exists idx_workspace_flashcard_decks_updated
    on public.workspace_flashcard_decks(updated_at desc);
create index if not exists idx_workspace_flashcards_deck_position
    on public.workspace_flashcards(deck_id, position);
create index if not exists idx_workspace_flashcards_review_status
    on public.workspace_flashcards(review_status);

create or replace function public.search_document_chunks(
    query_embedding extensions.vector,
    match_count integer default 5,
    filter_document_id text default null,
    max_distance double precision default 1.2
)
returns table (
    id text,
    document_id text,
    source_name text,
    page integer,
    chunk_index integer,
    content text,
    metadata jsonb,
    distance double precision
)
language plpgsql
stable
security invoker
set search_path = public, extensions
as $function$
begin
    if query_embedding is null then
        raise exception using
            errcode = '22023',
            message = 'query_embedding must be provided';
    end if;

    if extensions.vector_dims(query_embedding) <> 384 then
        raise exception using
            errcode = '22023',
            message = 'query_embedding must have exactly 384 dimensions';
    end if;

    if match_count is null or match_count < 1 or match_count > 5000 then
        raise exception using
            errcode = '22023',
            message = 'match_count must be between 1 and 5000';
    end if;

    if max_distance is null or max_distance < 0 or max_distance > 2 then
        raise exception using
            errcode = '22023',
            message = 'max_distance must be between 0 and 2';
    end if;

    return query
    select
        chunk.id,
        chunk.document_id,
        chunk.source_name,
        chunk.page,
        chunk.chunk_index,
        chunk.content,
        chunk.metadata,
        (chunk.embedding <-> query_embedding)::double precision as distance
    from public.document_chunks as chunk
    where (filter_document_id is null or chunk.document_id = filter_document_id)
      and (chunk.embedding <-> query_embedding) <= max_distance
    order by chunk.embedding <-> query_embedding
    limit match_count;
end;
$function$;

create or replace function public.upsert_document_chunks(
    document_record jsonb,
    chunk_records jsonb
)
returns integer
language plpgsql
security invoker
set search_path = public, extensions
as $function$
declare
    written integer := 0;
    document_id_value text;
    chunk_count_value integer;
    chunk_record jsonb;
begin
    if document_record is null
       or jsonb_typeof(document_record) <> 'object'
       or nullif(btrim(document_record->>'id'), '') is null then
        raise exception using
            errcode = '22023',
            message = 'document_record must contain a non-empty id';
    end if;

    if chunk_records is null or jsonb_typeof(chunk_records) <> 'array' then
        raise exception using
            errcode = '22023',
            message = 'chunk_records must be a JSON array';
    end if;

    document_id_value := document_record->>'id';
    chunk_count_value := jsonb_array_length(chunk_records);

    if exists (
        select 1
        from jsonb_array_elements(chunk_records) as supplied(value)
        where jsonb_typeof(supplied.value) <> 'object'
           or nullif(btrim(supplied.value->>'id'), '') is null
           or nullif(btrim(supplied.value->>'source_name'), '') is null
           or supplied.value->>'page' is null
           or supplied.value->>'chunk_index' is null
           or supplied.value->>'content' is null
           or coalesce(
               jsonb_typeof(supplied.value->'embedding'),
               ''
           ) <> 'array'
    ) then
        raise exception using
            errcode = '22023',
            message = 'each chunk must contain valid identifying and vector data';
    end if;

    if exists (
        select 1
        from jsonb_array_elements(chunk_records) as supplied(value)
        where jsonb_array_length(supplied.value->'embedding') <> 384
    ) then
        raise exception using
            errcode = '22023',
            message = 'each chunk embedding must have exactly 384 dimensions';
    end if;

    if exists (
        select 1
        from jsonb_array_elements(chunk_records) as supplied(value)
        group by supplied.value->>'id'
        having count(*) > 1
    ) then
        raise exception using
            errcode = '22023',
            message = 'chunk_records contains duplicate chunk ids';
    end if;

    if exists (
        select 1
        from jsonb_array_elements(chunk_records) as supplied(value)
        group by
            (supplied.value->>'page')::integer,
            (supplied.value->>'chunk_index')::integer
        having count(*) > 1
    ) then
        raise exception using
            errcode = '22023',
            message = 'chunk_records contains duplicate document page positions';
    end if;

    if exists (
        select 1
        from jsonb_array_elements(chunk_records) as supplied(value)
        where (supplied.value->>'page')::integer < 1
           or (supplied.value->>'chunk_index')::integer < 0
    ) then
        raise exception using
            errcode = '22023',
            message = 'chunk page and index values are out of range';
    end if;

    if exists (
        select 1
        from public.document_chunks as existing
        join jsonb_array_elements(chunk_records) as supplied(value)
          on existing.id = supplied.value->>'id'
        where existing.document_id <> document_id_value
    ) then
        raise exception using
            errcode = '22023',
            message = 'a chunk id is already owned by another document';
    end if;

    insert into public.documents (
        id, source_name, status, total_pages, chunk_count, pdf_sha256, metadata,
        updated_at
    )
    values (
        document_record->>'id',
        document_record->>'source_name',
        coalesce(document_record->>'status', 'processed'),
        coalesce((document_record->>'total_pages')::integer, 0),
        chunk_count_value,
        nullif(document_record->>'pdf_sha256', ''),
        coalesce(document_record->'metadata', '{}'::jsonb),
        now()
    )
    on conflict (id) do update set
        source_name = excluded.source_name,
        status = excluded.status,
        total_pages = excluded.total_pages,
        chunk_count = chunk_count_value,
        pdf_sha256 = coalesce(excluded.pdf_sha256, public.documents.pdf_sha256),
        metadata = public.documents.metadata || excluded.metadata,
        updated_at = now();

    delete from public.document_chunks
    where document_id = document_id_value;

    for chunk_record in select value from jsonb_array_elements(chunk_records)
    loop
        insert into public.document_chunks (
            id, document_id, source_name, page, total_pages, chunk_index,
            content, embedding, metadata
        )
        values (
            chunk_record->>'id',
            document_record->>'id',
            chunk_record->>'source_name',
            (chunk_record->>'page')::integer,
            coalesce((chunk_record->>'total_pages')::integer, 0),
            (chunk_record->>'chunk_index')::integer,
            chunk_record->>'content',
            (chunk_record->>'embedding')::extensions.vector(384),
            coalesce(chunk_record->'metadata', '{}'::jsonb)
        );
        written := written + 1;
    end loop;
    return written;
end;
$function$;

create or replace function public.save_flashcard_deck(
    deck_record jsonb,
    card_records jsonb
)
returns text
language plpgsql
security invoker
set search_path = public, extensions
as $function$
declare
    deck_id_value text;
    normalized_card_records jsonb;
    card_record jsonb;
begin
    if deck_record is null
       or jsonb_typeof(deck_record) <> 'object'
       or nullif(btrim(deck_record->>'id'), '') is null then
        raise exception using
            errcode = '22023',
            message = 'deck_record must contain a non-empty id';
    end if;

    if card_records is null or jsonb_typeof(card_records) <> 'array' then
        raise exception using
            errcode = '22023',
            message = 'card_records must be a JSON array';
    end if;

    deck_id_value := deck_record->>'id';

    if exists (
        select 1
        from jsonb_array_elements(card_records) as supplied(value)
        where jsonb_typeof(supplied.value) <> 'object'
           or nullif(btrim(supplied.value->>'id'), '') is null
           or supplied.value->>'position' is null
           or nullif(btrim(supplied.value->>'question'), '') is null
           or nullif(btrim(supplied.value->>'answer'), '') is null
           or (
               supplied.value ? 'source_pages_json'
               and jsonb_typeof(supplied.value->'source_pages_json') <> 'array'
           )
           or (
               supplied.value ? 'review_status'
               and coalesce(supplied.value->>'review_status', '')
                   not in ('new', 'known', 'revision')
           )
    ) then
        raise exception using
            errcode = '22023',
            message = 'each flashcard must contain valid card data';
    end if;

    if exists (
        select 1
        from jsonb_array_elements(card_records) as supplied(value)
        group by supplied.value->>'id'
        having count(*) > 1
    ) then
        raise exception using
            errcode = '22023',
            message = 'card_records contains duplicate card ids';
    end if;

    if exists (
        select 1
        from jsonb_array_elements(card_records) as supplied(value)
        group by (supplied.value->>'position')::integer
        having count(*) > 1
    ) then
        raise exception using
            errcode = '22023',
            message = 'card_records contains duplicate positions';
    end if;

    if exists (
        select 1
        from jsonb_array_elements(card_records) as supplied(value)
        where (supplied.value->>'position')::integer < 0
    ) then
        raise exception using
            errcode = '22023',
            message = 'flashcard positions must be non-negative';
    end if;

    if exists (
        select 1
        from public.workspace_flashcards as existing
        join jsonb_array_elements(card_records) as supplied(value)
          on existing.id = supplied.value->>'id'
        where existing.deck_id <> deck_id_value
    ) then
        raise exception using
            errcode = '22023',
            message = 'a card id is already owned by another deck';
    end if;

    select coalesce(
        jsonb_agg(
            supplied.value || jsonb_build_object(
                'review_status',
                    coalesce(
                        supplied.value->>'review_status',
                        existing.review_status,
                        'new'
                    ),
                'reviewed_at',
                    case
                        when supplied.value ? 'reviewed_at'
                            then supplied.value->'reviewed_at'
                        when existing.id is not null
                            then to_jsonb(existing.reviewed_at)
                        else 'null'::jsonb
                    end,
                'source_pages_json',
                    case
                        when supplied.value ? 'source_pages_json'
                            then supplied.value->'source_pages_json'
                        when existing.id is not null
                            then existing.source_pages_json
                        else '[]'::jsonb
                    end
            )
        ),
        '[]'::jsonb
    )
    into normalized_card_records
    from jsonb_array_elements(card_records) as supplied(value)
    left join public.workspace_flashcards as existing
      on existing.id = supplied.value->>'id'
     and existing.deck_id = deck_id_value;

    insert into public.workspace_flashcard_decks (
        id, document_id, source_name, subject, title, created_at, updated_at
    )
    values (
        deck_record->>'id',
        deck_record->>'document_id',
        deck_record->>'source_name',
        deck_record->>'subject',
        deck_record->>'title',
        (deck_record->>'created_at')::timestamptz,
        (deck_record->>'updated_at')::timestamptz
    )
    on conflict (id) do update set
        document_id = excluded.document_id,
        source_name = excluded.source_name,
        subject = excluded.subject,
        title = excluded.title,
        updated_at = excluded.updated_at;

    delete from public.workspace_flashcards
    where deck_id = deck_id_value;

    for card_record in
        select value from jsonb_array_elements(normalized_card_records)
    loop
        insert into public.workspace_flashcards (
            id, deck_id, position, question, answer, source_pages_json,
            review_status, reviewed_at
        )
        values (
            card_record->>'id',
            deck_id_value,
            (card_record->>'position')::integer,
            card_record->>'question',
            card_record->>'answer',
            coalesce(card_record->'source_pages_json', '[]'::jsonb),
            card_record->>'review_status',
            nullif(card_record->>'reviewed_at', '')::timestamptz
        );
    end loop;
    return deck_id_value;
end;
$function$;

alter table public.documents enable row level security;
alter table public.document_chunks enable row level security;
alter table public.workspace_conversations enable row level security;
alter table public.workspace_items enable row level security;
alter table public.workspace_quiz_attempts enable row level security;
alter table public.workspace_flashcard_decks enable row level security;
alter table public.workspace_flashcards enable row level security;

revoke all on public.documents, public.document_chunks,
    public.workspace_conversations, public.workspace_items,
    public.workspace_quiz_attempts, public.workspace_flashcard_decks,
    public.workspace_flashcards from public, anon, authenticated;
grant select, insert, update, delete on public.documents, public.document_chunks,
    public.workspace_conversations, public.workspace_items,
    public.workspace_quiz_attempts, public.workspace_flashcard_decks,
    public.workspace_flashcards to service_role;

revoke all on function public.search_document_chunks(
    extensions.vector, integer, text, double precision
) from public, anon, authenticated;
grant execute on function public.search_document_chunks(
    extensions.vector, integer, text, double precision
) to service_role;
revoke all on function public.upsert_document_chunks(jsonb, jsonb)
    from public, anon, authenticated;
grant execute on function public.upsert_document_chunks(jsonb, jsonb)
    to service_role;
revoke all on function public.save_flashcard_deck(jsonb, jsonb)
    from public, anon, authenticated;
grant execute on function public.save_flashcard_deck(jsonb, jsonb)
    to service_role;

insert into storage.buckets (id, name, public)
values ('campusmind-documents', 'campusmind-documents', false)
on conflict (id) do update set public = false;
