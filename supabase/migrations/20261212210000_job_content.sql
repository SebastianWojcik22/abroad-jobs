-- Opis oferty w języku strony + wynik kontroli przed publikacją (engine/app/localize.py).
-- Zastępuje samo podsumowanie (summary_tr – jeszcze puste, więc tylko zmiana nazwy).
-- Postać: {"src": skrót tytułu, opisu i pola stawki,
--          "<język>": {"title", "summary", "sections": [{"k", "items"}], "check": {"ok", "issues", "rounds", "by", "at"}}}
alter table public.jobs rename column summary_tr to content_tr;

comment on column public.jobs.content_tr is
  'Opis oferty w językach strony z wynikiem kontroli: {"src", "<język>": {"title","summary","sections","check"}}; czyszczony, gdy zmieni się tytuł, opis lub pole stawki';
