/** Mail do pomocy dla klientów (publiczny, firmowy – nie prywatny). Nadpisywalny w Vercelu. */
export const CONTACT_EMAIL =
  process.env.NEXT_PUBLIC_CONTACT_EMAIL || "kontakt@getbetterjob.eu";

/**
 * Dane sprzedawcy do regulaminu i polityki prywatności (wymóg prawa konsumenckiego i RODO).
 * Ustawiane w Vercelu (SELLER_NAME, SELLER_ADDRESS) – nie w repo. Puste = tekst zastępczy.
 */
export const SELLER_NAME = process.env.SELLER_NAME || "";
export const SELLER_ADDRESS = process.env.SELLER_ADDRESS || "";
