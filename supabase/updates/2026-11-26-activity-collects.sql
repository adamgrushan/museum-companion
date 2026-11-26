-- Adds collects to Activity (2026-11-26), to a project set up from an earlier schema.sql and
-- updated with 2026-11-26-collection.sql (it reads the profile's collection column). New projects get
-- this from schema.sql. Run once: SQL Editor → New query → paste → Run. Until it runs, the app shows
-- likes only, as before.

-- What the people you follow liked and collected, newest first, 60 at a time (`older_than`: the
-- last `happened_at` already shown). `kind` is 'like' or 'collect'; `entry` is the work as the app
-- saved it ({artwork, date}; a collected work's artwork names its museum). Dates are UTC ISO 8601
-- text, so they sort as text. `friend_activity` (likes only) stays for apps from before collects.
create function public.friend_activity_with_collects(older_than text default null)
returns table (id uuid, username text, photo_path text, kind text, entry jsonb, happened_at text)
language sql stable set search_path = '' as $$
    select a.id, a.username, a.photo_path, a.kind, a.entry, a.happened_at
    from (
        select p.id, p.username, p.photo_path, 'like'::text as kind, e.value as entry, e.value ->> 'date' as happened_at
        from public.follows f
        join public.profiles p on p.id = f.followee
        cross join lateral jsonb_array_elements(p.favorites) as e (value)
        where f.follower = (select auth.uid())
          and jsonb_typeof(e.value) = 'object'
          and e.value ->> 'date' is not null
        union all
        select p.id, p.username, p.photo_path, 'collect'::text, e.value, e.value ->> 'date'
        from public.follows f
        join public.profiles p on p.id = f.followee
        cross join lateral jsonb_array_elements(p.collection) as e (value)
        where f.follower = (select auth.uid())
          and jsonb_typeof(e.value) = 'object'
          and e.value ->> 'date' is not null
    ) as a
    where older_than is null or a.happened_at < older_than
    order by a.happened_at desc, a.username
    limit 60;
$$;

revoke execute on function public.friend_activity_with_collects(text) from public, anon;
grant execute on function public.friend_activity_with_collects(text) to authenticated;
