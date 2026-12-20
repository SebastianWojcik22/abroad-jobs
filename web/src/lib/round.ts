/** Zaokrąglenie w dół do kroku (prawdziwe „ponad X” na stronie): floorTo(5125, 500) = 5000. */
export const floorTo = (n: number, step: number) => Math.floor(n / step) * step;
