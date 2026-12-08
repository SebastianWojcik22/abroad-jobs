export const LEVELS = ['none', 'some', 'specialist'] as const;
export type Level = (typeof LEVELS)[number];
export const CATS = ['warehouse', 'production', 'harvest', 'fish', 'hospitality', 'cleaning', 'construction', 'transport', 'care', 'other'] as const;
export type Cat = (typeof CATS)[number];

export const parseLevel = (v?: string): Level | null => (LEVELS.includes(v as Level) ? (v as Level) : null);
export const parseCat = (v?: string): Cat | null => (CATS.includes(v as Cat) ? (v as Cat) : null);
