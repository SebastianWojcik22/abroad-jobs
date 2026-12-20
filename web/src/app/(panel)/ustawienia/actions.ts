'use server';
import { revalidatePath } from 'next/cache';
import { createClient } from '@/lib/supabase/server';

const num = (f: FormData, k: string, min: number, max: number) => {
  const v = Number(String(f.get(k) ?? '').replace(',', '.'));
  if (!Number.isFinite(v) || v < min || v > max) throw new Error(`Nieprawidłowa wartość: ${k}`);
  return v;
};

/** Godziny/tydz. kraju + progi płacy marki dla kraju (country='*' = domyślne). RLS: owner/editor. */
export async function saveCountry(f: FormData) {
  const country = String(f.get('country') ?? '');
  const brandId = String(f.get('brand_id') ?? '');
  if (!/^([A-Z]{2}|\*)$/.test(country) || !brandId) throw new Error('Brak danych');
  const min = num(f, 'min', 0, 200000);
  const target = num(f, 'target', 1, 300000);
  if (target <= min) throw new Error('Cel musi być większy od minimum');
  const max = String(f.get('max') ?? '').trim() ? num(f, 'max', 1, 1000000) : null;
  if (max != null && max <= target) throw new Error('Próg „podejrzanie wysoko” musi być większy od celu');
  const rawColor = String(f.get('color') ?? '').trim();
  if (rawColor && !/^#[0-9a-fA-F]{6}$/.test(rawColor)) throw new Error('Zły kolor');
  const color = rawColor ? rawColor.toLowerCase() : null;
  const supabase = await createClient();
  if (country !== '*') {
    const { error } = await supabase
      .from('country_settings')
      .update({
        hours_per_week: num(f, 'hours', 10, 70),
        showcase_rank: String(f.get('showcase') ?? '').trim() ? Math.round(num(f, 'showcase', 1, 99)) : null,
        ...(color ? { color } : {}),
        is_europe: f.get('is_europe') === 'on',
      })
      .eq('country', country);
    if (error) throw new Error(error.message);
  }
  const { error } = await supabase
    .from('brand_pay_thresholds')
    .upsert(
      { brand_id: brandId, country, monthly_pln_min: min, monthly_pln_target: target, monthly_pln_max: max },
      { onConflict: 'brand_id,country' },
    );
  if (error) throw new Error(error.message);
  revalidatePath('/ustawienia');
  revalidatePath('/pl');
  revalidatePath('/premium');
}
