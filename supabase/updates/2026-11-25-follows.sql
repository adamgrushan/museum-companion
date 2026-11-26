-- Adds follows and the Activity tab (2026-11-25), to a project set up from an earlier
-- schema.sql. New projects get this from schema.sql. Run once: SQL Editor → New query → paste → Run.

-- MARK: Follows

-- Whom each person follows: one tap on someone's museum, no approval. Private: only the follower
-- sees their rows, and museums show no follower counts. Goes when either account is deleted.
create table public.follows (
    follower uuid not null default auth.uid() references public.profiles (id) on delete cascade,
    followee uuid not null references public.profiles (id) on delete cascade,
    created_at timestamptz not null default now(),
    primary key (follower, followee),
    constraint follows_not_self check (follower <> followee)
);

create index follows_followee on public.follows (followee);

alter table public.follows enable row level security;

create policy "People see whom they follow"
    on public.follows for select to authenticated
    using ((select auth.uid()) = follower);

create policy "People follow as themselves"
    on public.follows for insert to authenticated
    with check ((select auth.uid()) = follower);

create policy "People unfollow as themselves"
    on public.follows for delete to authenticated
    using ((select auth.uid()) = follower);

revoke all on public.follows from anon, authenticated;
grant select, insert, delete on public.follows to authenticated;

-- Everyone the signed-in person follows, by username.
create function public.following()
returns table (id uuid, username text, photo_path text)
language sql stable set search_path = '' as $$
    select p.id, p.username, p.photo_path
    from public.follows f
    join public.profiles p on p.id = f.followee
    where f.follower = (select auth.uid())
    order by p.username;
$$;

-- The Activity tab: what the people the signed-in person follows have favorited, newest first,
-- 60 at a time (`older_than`: the last `liked_at` already shown). Each favorite is as the app
-- saved it ({artwork, date}); its date is UTC ISO 8601 text, so it sorts as text.
create function public.friend_activity(older_than text default null)
returns table (id uuid, username text, photo_path text, favorite jsonb, liked_at text)
language sql stable set search_path = '' as $$
    select p.id, p.username, p.photo_path, e.value, e.value ->> 'date'
    from public.follows f
    join public.profiles p on p.id = f.followee
    cross join lateral jsonb_array_elements(p.favorites) as e (value)
    where f.follower = (select auth.uid())
      and jsonb_typeof(e.value) = 'object'
      and e.value ->> 'date' is not null
      and (older_than is null or e.value ->> 'date' < older_than)
    order by e.value ->> 'date' desc, p.username
    limit 60;
$$;

revoke execute on function public.following() from public, anon;
revoke execute on function public.friend_activity(text) from public, anon;
grant execute on function public.following() to authenticated;
grant execute on function public.friend_activity(text) to authenticated;
