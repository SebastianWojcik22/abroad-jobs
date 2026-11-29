-- AB Job Service: wycinaj z opisu tylko treść oferty (bez stopki/udostępniania).
update public.sources
set config = config || '{"content_end": ["Oferta Pracy Tymczasowej", "Udostępnij:"]}'::jsonb
where slug = 'ab_job_service_nl';
