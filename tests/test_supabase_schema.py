import re
from pathlib import Path


SCHEMA_PATH = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "migrations"
    / "001_initial_schema.sql"
)


def _function_sql(name):
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    match = re.search(
        rf"create or replace function public\.{name}\(.*?\$function\$.*?\$function\$;",
        schema,
        flags=re.IGNORECASE | re.DOTALL,
    )
    assert match, f"SQL function public.{name} is missing"
    return " ".join(match.group(0).casefold().split())


def test_chunk_rpc_replaces_only_the_target_document_complete_chunk_set():
    sql = _function_sql("upsert_document_chunks")

    assert """group by supplied.value->>'id' having count(*) > 1""" in sql
    assert (
        "group by (supplied.value->>'page')::integer, "
        "(supplied.value->>'chunk_index')::integer having count(*) > 1"
    ) in sql
    assert "existing.document_id <> document_id_value" in sql
    delete_position = sql.index("delete from public.document_chunks")
    insert_position = sql.index("insert into public.document_chunks")
    assert delete_position < insert_position
    assert "where document_id = document_id_value" in sql
    assert "chunk_count_value := jsonb_array_length(chunk_records)" in sql
    assert "on conflict (id)" not in sql[insert_position:]


def test_flashcard_rpc_replaces_exact_deck_and_preserves_review_fields():
    sql = _function_sql("save_flashcard_deck")

    assert "group by supplied.value->>'id' having count(*) > 1" in sql
    assert "group by (supplied.value->>'position')::integer having count(*) > 1" in sql
    assert "existing.deck_id <> deck_id_value" in sql
    assert "'review_status'" in sql
    assert "'reviewed_at'" in sql
    assert "'source_pages_json'" in sql
    assert "delete from public.workspace_flashcards" in sql
    assert "where deck_id = deck_id_value" in sql
    assert sql.index("delete from public.workspace_flashcards") < sql.index(
        "insert into public.workspace_flashcards"
    )
    card_insert_position = sql.index("insert into public.workspace_flashcards")
    assert "on conflict (id)" not in sql[card_insert_position:]


def test_vector_search_rejects_invalid_bounds_and_keeps_l2_document_filter():
    sql = _function_sql("search_document_chunks")

    assert "query_embedding is null" in sql
    assert "vector_dims(query_embedding) <> 384" in sql
    assert "match_count < 1 or match_count > 5000" in sql
    assert "max_distance < 0 or max_distance > 2" in sql
    assert "errcode = '22023'" in sql
    assert "chunk.embedding <-> query_embedding" in sql
    assert "chunk.document_id = filter_document_id" in sql
    assert "limit match_count" in sql


def test_schema_keeps_service_role_only_and_private_storage():
    schema = SCHEMA_PATH.read_text(encoding="utf-8").casefold()

    assert "alter table public.document_chunks enable row level security" in schema
    assert "alter table public.workspace_flashcards enable row level security" in schema
    assert "from public, anon, authenticated" in schema
    assert "to service_role" in schema
    assert "values ('campusmind-documents', 'campusmind-documents', false)" in schema
