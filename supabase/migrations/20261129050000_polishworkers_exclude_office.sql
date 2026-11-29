-- Polish Workers publikuje też oferty biurowe/IT – wykluczamy je (grupa docelowa: prace fizyczne/usługowe).
update public.sources
set config = config || '{"exclude_title": "engineer|developer|full.?stack|software|marketing|analytics|\\bdata\\b|manager|consultant|recruiter|accountant|sales executive|customer care|customer service|head of|director|it support|graphic|designer"}'::jsonb
where slug = 'polishworkers_eu';
