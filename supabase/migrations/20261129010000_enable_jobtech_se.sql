-- Szwecja: Platsbanken (JobTech JobSearch, bez klucza), tylko proste zawody.
update public.sources
set is_enabled = true,
    config = '{
      "adapter": "jobtech",
      "per_query": 50,
      "delay_s": 1,
      "queries": ["städare", "lokalvårdare", "hotellstädare", "diskare", "köksbiträde", "restaurangbiträde",
                  "lagerarbetare", "truckförare", "plockare", "produktionsarbetare", "säsongsarbete",
                  "bärplockare", "lantarbetare", "djurskötare", "skogsarbetare", "fiskberedare"]
    }'::jsonb
where slug = 'jobtech_se';
