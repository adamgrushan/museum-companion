-- Adds the Collection (2026-11-26), to a project set up from an earlier schema.sql: the works each
-- person collected, identified at the museum where each hangs, so everyone who visits their
-- Artroom sees them with the red dot. New projects get this from schema.sql.
-- Run once: SQL Editor → New query → paste → Run. Apps from before this keep working without it,
-- and apps from after it keep working until it's run (they just can't share the Collection yet).

alter table public.profiles
    add column collection jsonb not null default '[]'::jsonb,
    add constraint collection_shape
        check (jsonb_typeof(collection) = 'array' and pg_column_size(collection) < 1048576);

-- People change only their own profile (the row policy); this lets them write the new column.
grant update (collection) on public.profiles to authenticated;
