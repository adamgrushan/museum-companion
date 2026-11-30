-- Removes the example accounts test-123-activity.sql made (@maya_v, @jonas_k, @priya_s), with
-- their profiles and everyone's follows of them. Only accounts it flagged as examples are deleted.
-- Run in the SQL Editor: New query → paste → Run.

delete from auth.users where raw_app_meta_data ->> 'artroom_example' = 'true';
