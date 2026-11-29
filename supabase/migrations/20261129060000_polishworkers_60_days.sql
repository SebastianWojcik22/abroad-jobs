-- Realność ofert: z bloga agencji bierzemy tylko wpisy z ostatnich 60 dni (starsze mogły zostać obsadzone).
update public.sources set config = config || '{"max_age_days": 60}'::jsonb where slug = 'polishworkers_eu';
