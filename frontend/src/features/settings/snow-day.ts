const DAY_RE = /^(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/;
const DAYS = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];

/** Een geldige maand-dag zoals 12-01 (02-29 mag), zoals de api het vraagt. */
export function validDay(value: string): boolean {
  const match = DAY_RE.exec(value);
  if (!match) return false;
  return Number(match[2]) <= (DAYS[Number(match[1]) - 1] ?? 0);
}
