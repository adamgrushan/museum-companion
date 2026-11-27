-- Museum Companion: accounts and public profiles (docs/accounts.md).
--
-- Supabase Auth holds each account's email and password; this file adds what the app shares:
-- a profile per account (username, photo, Top 5, favorites, the last five artworks identified),
-- which every signed-in person can see, and a public bucket for profile photos.
--
-- Run it once in the project's SQL Editor (Dashboard → SQL Editor → New query → paste → Run).

-- MARK: Profiles

create table public.profiles (
    id uuid primary key references auth.users (id) on delete cascade,
    -- Lowercase letters, digits and underscores, 3 to 20 long. Set at sign-up; can't be changed.
    username text not null unique
        constraint username_format check (username ~ '^[a-z0-9_]{3,20}$'),
    -- The photo's path in the avatars bucket (`<user id>/<random>.jpg`), or null.
    photo_path text,
    -- My Museum, as the app encodes it: five slots ([SavedArtwork?]), [Favorite] newest first,
    -- and the last five artworks identified ([{artwork, date}], newest first).
    top_five jsonb not null default '[]'::jsonb,
    favorites jsonb not null default '[]'::jsonb,
    recent jsonb not null default '[]'::jsonb,
    -- Works collected (identified at the museum where each hangs): [{artwork, date}], newest first.
    collection jsonb not null default '[]'::jsonb,
    -- The Artroom's wall color, as the app names it (RoomWall); everyone who visits sees it.
    wall_color text not null default 'galleryWhite'
        constraint wall_color_name check (wall_color in
            ('galleryWhite', 'plaster', 'afterHours', 'salonRed', 'cabinetGreen', 'prussian')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    -- The app writes these as it likes, so keep them arrays of a sane size (1 MB holds
    -- thousands of favorites).
    constraint my_museum_shape check (
        jsonb_typeof(top_five) = 'array' and jsonb_array_length(top_five) <= 5
        and jsonb_typeof(favorites) = 'array' and pg_column_size(favorites) < 1048576
        and jsonb_typeof(recent) = 'array' and jsonb_array_length(recent) <= 20
        and jsonb_typeof(collection) = 'array' and pg_column_size(collection) < 1048576
    )
);

alter table public.profiles enable row level security;

create policy "Signed-in people can see every profile"
    on public.profiles for select to authenticated
    using (true);

create policy "People change only their own profile"
    on public.profiles for update to authenticated
    using ((select auth.uid()) = id)
    with check ((select auth.uid()) = id);

-- Profiles are made by the trigger below and deleted with the account, never by the app; and the
-- app can change only these columns (not the username). The grants are spelled out because new
-- Supabase projects don't grant table access to `authenticated` by default.
revoke all on public.profiles from anon, authenticated;
grant select on public.profiles to authenticated;
grant update (photo_path, top_five, favorites, recent, collection, wall_color) on public.profiles to authenticated;

create function public.touch_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin
    new.updated_at = now();
    return new;
end $$;

create trigger profiles_touch_updated_at
    before update on public.profiles
    for each row execute function public.touch_updated_at();

-- Every new account gets its profile, with the username the app sent at sign-up
-- (`signUp(..., data: ["username": ...])`). A missing, invalid or taken username fails the sign-up.
create function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
    insert into public.profiles (id, username)
    values (new.id, lower(new.raw_user_meta_data ->> 'username'));
    return new;
end $$;

create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_user();

-- MARK: Functions the app calls

-- Whether a username is free, asked while signing up (before there's an account to see profiles with).
create function public.username_available(name text) returns boolean
language sql stable security definer set search_path = '' as $$
    select not exists (select 1 from public.profiles where username = lower(trim(name)));
$$;

-- People whose username contains the search ("@" optional), exact match first, then those that
-- start with it, then shortest. Never the person searching.
create function public.search_profiles(query text)
returns table (id uuid, username text, photo_path text)
language sql stable set search_path = '' as $$
    with q as (select ltrim(lower(trim(query)), '@') as text)
    select p.id, p.username, p.photo_path
    from public.profiles p, q
    where length(q.text) > 0
      and strpos(p.username, q.text) > 0
      and p.id <> (select auth.uid())
    order by p.username = q.text desc, starts_with(p.username, q.text) desc,
             length(p.username), p.username
    limit 20;
$$;

-- Deletes the signed-in account (and with it, its profile). The app removes the photo first.
create function public.delete_account() returns void
language sql security definer set search_path = '' as $$
    delete from auth.users where id = (select auth.uid());
$$;

revoke execute on function public.username_available(text) from public;
revoke execute on function public.search_profiles(text) from public, anon;
revoke execute on function public.delete_account() from public, anon;
grant execute on function public.username_available(text) to anon, authenticated;
grant execute on function public.search_profiles(text) to authenticated;
grant execute on function public.delete_account() to authenticated;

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

-- MARK: Profile photos

-- Public, so the app shows anyone's photo from its URL. Each person writes only in their own folder.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('avatars', 'avatars', true, 2097152, array['image/jpeg'])
on conflict (id) do nothing;

create policy "People see their own photos"
    on storage.objects for select to authenticated
    using (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);

create policy "People add their own photos"
    on storage.objects for insert to authenticated
    with check (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);

create policy "People delete their own photos"
    on storage.objects for delete to authenticated
    using (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);
