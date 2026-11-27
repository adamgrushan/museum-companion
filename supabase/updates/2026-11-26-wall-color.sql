-- Adds the wall color (2026-11-26), to a project set up from an earlier schema.sql: the color each
-- person picks for their Artroom, which everyone who visits sees. New projects get this from schema.sql.
-- Run once: SQL Editor → New query → paste → Run. Apps from before this keep working without it,
-- and apps from after it keep working until it's run (the color just stays on the iPhone it was picked on).

alter table public.profiles
    add column wall_color text not null default 'galleryWhite',
    add constraint wall_color_name check (wall_color in
        ('galleryWhite', 'plaster', 'afterHours', 'salonRed', 'cabinetGreen', 'prussian'));

-- People change only their own profile (the row policy); this lets them write the new column.
grant update (wall_color) on public.profiles to authenticated;
