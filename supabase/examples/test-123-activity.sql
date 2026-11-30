-- Example activity for @test_123: three example accounts (@maya_v, @jonas_k, @priya_s) that like
-- and collect real works from the museum packs, followed by @test_123, so its Activity tab has a
-- feed. Their Artrooms have a Top 5, favorites, a collection and Recent Activity too.
--
-- Run once: SQL Editor → New query → paste → Run. The dates are set from when it runs, from 40
-- minutes to six days before. The accounts have no password, so nobody can sign in as them, but
-- their profiles are real: anyone signed in can find them in @username search. Remove them with
-- remove-example-accounts.sql.
--
-- It needs the collection column and friend_activity_with_collects (supabase/updates/2026-11-26-*).

do $$
declare
    tester uuid;
    taken text;
begin
    select id into tester from public.profiles where username = 'test_123';
    if tester is null then
        raise exception 'There''s no account with the username test_123.';
    end if;
    if exists (select 1 from auth.users where raw_app_meta_data ->> 'artroom_example' = 'true') then
        raise exception 'The example accounts are already there. Run remove-example-accounts.sql first to make them again.';
    end if;
    select string_agg(username, ', ') into taken
    from public.profiles where username in ('maya_v', 'jonas_k', 'priya_s');
    if taken is not null then
        raise exception 'These usernames are taken: %', taken;
    end if;

    -- The accounts. The on_auth_user_created trigger gives each its profile, with the username.
    -- No password (encrypted_password is empty), so no one can sign in as them; the app-metadata
    -- flag is what remove-example-accounts.sql looks for.
    insert into auth.users (instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
                            raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
                            confirmation_token, recovery_token, email_change_token_new, email_change)
    select '00000000-0000-0000-0000-000000000000'::uuid, gen_random_uuid(), 'authenticated', 'authenticated',
           example.username || '@example.invalid', '', now(),
           '{"provider": "email", "providers": ["email"], "artroom_example": true}'::jsonb,
           jsonb_build_object('username', example.username), now(), now(), '', '', '', ''
    from unnest(array['maya_v', 'jonas_k', 'priya_s']) as example (username);

    -- Their likes (favorites) and collects, newest first, each {artwork, date} as the app saves it,
    -- with dates in the app's format (UTC, milliseconds). Recent Activity is the last five collects;
    -- the Top 5 is the works with a slot, the other slots empty.
    with works (username, kind, hours_ago, top_slot, artwork) as (values
        ('maya_v', 'like', 0.7, 1, '{"artworkID": "art-institute-of-chicago/1942.51", "title": "Nighthawks", "creatorInfo": "Edward Hopper (American, 1882–1967)", "museumName": "Art Institute of Chicago", "imageURL": "https://www.artic.edu/iiif/2/831a05de-d3f6-f4fa-a460-23008dd58dda/full/1686,/0/default.jpg", "heightCM": 84.1, "widthCM": 152.4}'::jsonb),
        ('maya_v', 'like', 1.1, null, '{"artworkID": "art-institute-of-chicago/1930.934", "title": "American Gothic", "creatorInfo": "Grant Wood (American, 1891–1942)", "museumName": "Art Institute of Chicago", "imageURL": "https://www.artic.edu/iiif/2/b272df73-a965-ac37-4172-be4e99483637/full/1686,/0/default.jpg", "heightCM": 78, "widthCM": 65.3}'::jsonb),
        ('maya_v', 'like', 1.6, 2, '{"artworkID": "museum-of-modern-art/472.1941", "title": "The Starry Night", "creatorInfo": "Vincent van Gogh, Saint Rémy, June 1889", "museumName": "Museum of Modern Art", "imageURL": "https://www.moma.org/media/W1siZiIsIjQ2NzUxNyJdLFsicCIsImNvbnZlcnQiLCItcmVzaXplIDEwMjR4MTAyNFx1MDAzZSJdXQ.jpg?sha=d518423159c0c0ae", "heightCM": 73.7, "widthCM": 92.1}'::jsonb),
        ('maya_v', 'like', 30, null, '{"artworkID": "museum-of-modern-art/162.1934", "title": "The Persistence of Memory", "creatorInfo": "Salvador Dalí, 1931", "museumName": "Museum of Modern Art", "imageURL": "https://www.moma.org/media/W1siZiIsIjYxOTY1OSJdLFsicCIsImNvbnZlcnQiLCItcmVzaXplIDEwMjR4MTAyNFx1MDAzZSJdXQ.jpg?sha=7e2e6d3c2cc1aec0", "heightCM": 24.1, "widthCM": 33}'::jsonb),
        ('maya_v', 'collect', 98, 3, '{"artworkID": "art-institute-of-chicago/1926.224", "title": "A Sunday on La Grande Jatte — 1884", "creatorInfo": "Georges Seurat (French, 1859–1891)", "museumName": "Art Institute of Chicago", "imageURL": "https://www.artic.edu/iiif/2/2d484387-2509-5e8e-2c43-22f9981972eb/full/1686,/0/default.jpg", "heightCM": 207.5, "widthCM": 308.1}'::jsonb),
        ('maya_v', 'collect', 98.4, null, '{"artworkID": "art-institute-of-chicago/1926.417", "title": "The Bedroom", "creatorInfo": "Vincent van Gogh (Dutch, 1853–1890)", "museumName": "Art Institute of Chicago", "imageURL": "https://www.artic.edu/iiif/2/6644829f-f292-c5c4-a73c-0356a6fdbf0d/full/1686,/0/default.jpg", "heightCM": 73.6, "widthCM": 92.3}'::jsonb),
        ('jonas_k', 'collect', 3, 1, '{"artworkID": "rijksmuseum/SK-A-2344", "title": "The Milkmaid", "creatorInfo": "Johannes Vermeer, c. 1660", "museumName": "Rijksmuseum", "imageURL": "https://iiif.micr.io/QkOGy/full/400,/0/default.jpg", "heightCM": 45.5, "widthCM": 41}'::jsonb),
        ('jonas_k', 'collect', 3.3, null, '{"artworkID": "rijksmuseum/SK-A-135", "title": "The Merry Drinker", "creatorInfo": "Frans Hals, c. 1628 - c. 1630", "museumName": "Rijksmuseum", "imageURL": "https://iiif.micr.io/CgrHr/full/400,/0/default.jpg", "heightCM": 81, "widthCM": 66.5}'::jsonb),
        ('jonas_k', 'collect', 3.7, 2, '{"artworkID": "rijksmuseum/SK-C-216", "title": "Isaac and Rebecca, Known as ‘The Jewish Bride’", "creatorInfo": "Rembrandt van Rijn, c. 1665 - c. 1669", "museumName": "Rijksmuseum", "imageURL": "https://iiif.micr.io/uRWXq/full/400,/0/default.jpg", "heightCM": 121.5, "widthCM": 166.5}'::jsonb),
        ('jonas_k', 'like', 74, 3, '{"artworkID": "mauritshuis/92", "title": "View of Delft", "creatorInfo": "Johannes Vermeer, 1661", "museumName": "Mauritshuis", "imageURL": "https://commons.wikimedia.org/wiki/File:Johannes%20Vermeer%20-%20View%20of%20Delft%20-%2092%20-%20Mauritshuis.jpg", "heightCM": 96.5, "widthCM": 115.7}'::jsonb),
        ('jonas_k', 'like', 74.5, null, '{"artworkID": "mauritshuis/605", "title": "The Goldfinch", "creatorInfo": "Carel Fabritius, 1654", "museumName": "Mauritshuis", "imageURL": "https://commons.wikimedia.org/wiki/File:Carel%20Fabritius%20-%20The%20Goldfinch%20-%20605%20-%20Mauritshuis.jpg", "heightCM": 33.5, "widthCM": 22.8}'::jsonb),
        ('priya_s', 'like', 5, 1, '{"artworkID": "mauritshuis/670", "title": "Girl with a Pearl Earring", "creatorInfo": "Johannes Vermeer, 1665", "museumName": "Mauritshuis", "imageURL": "https://commons.wikimedia.org/wiki/File:1665%20Girl%20with%20a%20Pearl%20Earring.jpg", "heightCM": 44.5, "widthCM": 39}'::jsonb),
        ('priya_s', 'collect', 26, null, '{"artworkID": "metropolitan-museum-of-art/97.34", "title": "Washington Crossing the Delaware", "creatorInfo": "Emanuel Leutze, 1851", "museumName": "Metropolitan Museum of Art", "imageURL": "https://images.metmuseum.org/CRDImages/ad/original/DP215410.jpg", "heightCM": 378.5, "widthCM": 647.7}'::jsonb),
        ('priya_s', 'collect', 26.4, 2, '{"artworkID": "metropolitan-museum-of-art/16.53", "title": "Madame X (Virginie Amélie Avegno Gautreau)", "creatorInfo": "John Singer Sargent, 1883–84", "museumName": "Metropolitan Museum of Art", "imageURL": "https://images.metmuseum.org/CRDImages/ad/original/DP-29006-001.jpg", "heightCM": 208.6, "widthCM": 109.9}'::jsonb),
        ('priya_s', 'collect', 26.9, 3, '{"artworkID": "metropolitan-museum-of-art/1993.132", "title": "Wheat Field with Cypresses", "creatorInfo": "Vincent van Gogh, 1889", "museumName": "Metropolitan Museum of Art", "imageURL": "https://images.metmuseum.org/CRDImages/ep/original/DP-42549-001.jpg", "heightCM": 73.2, "widthCM": 93.4}'::jsonb),
        ('priya_s', 'like', 140, null, '{"artworkID": "museum-of-modern-art/333.1939", "title": "Les Demoiselles d''Avignon", "creatorInfo": "Pablo Picasso, Paris, June-July 1907", "museumName": "Museum of Modern Art", "imageURL": "https://www.moma.org/media/W1siZiIsIjYxOTg4OCJdLFsicCIsImNvbnZlcnQiLCItcmVzaXplIDEwMjR4MTAyNFx1MDAzZSJdXQ.jpg?sha=8c09084b964ace88", "heightCM": 243.9, "widthCM": 233.7}'::jsonb)
    ),
    entries as (
        select username, kind, hours_ago, top_slot, artwork,
               jsonb_build_object(
                   'artwork', artwork,
                   'date', to_char((now() - make_interval(secs => hours_ago * 3600)) at time zone 'utc',
                                   'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')) as entry
        from works
    )
    update public.profiles p set
        favorites = coalesce((select jsonb_agg(e.entry order by e.hours_ago) from entries e
                              where e.username = p.username and e.kind = 'like'), '[]'),
        collection = coalesce((select jsonb_agg(e.entry order by e.hours_ago) from entries e
                               where e.username = p.username and e.kind = 'collect'), '[]'),
        recent = coalesce((select jsonb_agg(c.entry order by c.hours_ago)
                           from (select e.entry, e.hours_ago from entries e
                                 where e.username = p.username and e.kind = 'collect'
                                 order by e.hours_ago limit 5) c), '[]'),
        top_five = (select jsonb_agg(coalesce((select e.artwork from entries e
                                               where e.username = p.username and e.top_slot = slot),
                                              'null'::jsonb) order by slot)
                    from generate_series(1, 5) as slot)
    where p.username in ('maya_v', 'jonas_k', 'priya_s');

    -- @test_123 follows all three.
    insert into public.follows (follower, followee)
    select tester, id from public.profiles where username in ('maya_v', 'jonas_k', 'priya_s');
end $$;
