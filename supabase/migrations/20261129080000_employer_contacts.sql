-- Kontakty firmowe pracodawców (tylko adresy ogólne typu info@/jobb@ i telefon firmy ze strony www).
alter table public.employers add column if not exists contact_email text;
alter table public.employers add column if not exists contact_phone text;
alter table public.employers add column if not exists contact_source_url text;
alter table public.employers add column if not exists contact_checked_at timestamptz;
create index if not exists idx_employers_contact_check on public.employers (contact_checked_at nulls first) where website_url is not null;
-- Porządki w adresach stron: puste -> null, bez parametrów śledzących.
update public.employers set website_url = null where website_url is not null and btrim(website_url) = '';
update public.employers set website_url = regexp_replace(website_url, '[?#].*$', '') where website_url ~ '[?#]';
update public.employers set website_url = 'https://' || website_url where website_url is not null and website_url !~* '^https?://';
