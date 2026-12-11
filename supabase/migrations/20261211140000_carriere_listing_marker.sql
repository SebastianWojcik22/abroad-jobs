-- Carrière: zdjęta oferta przekierowuje na listę ofert – taką stronę pomijamy (zamiast zapisywać listę jako opis).
update sources
set config = config || '{"listing_marker": "Zobacz ofertę"}'::jsonb
where slug = 'carriere_nl';
