export const STATUSES = ['new', 'contacted', 'interested', 'partner', 'declined', 'inactive'] as const;
export type AgencyStatus = (typeof STATUSES)[number];
export const CHANNELS = ['phone', 'email', 'whatsapp', 'other'] as const;
