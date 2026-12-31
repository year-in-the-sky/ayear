// Staedte, die der Globus immer beschriftet; Ortsnamen der uebrigen Sprachen stehen in ../namen.json
export const GROSS = ['london', 'new-york', 'tokio', 'sydney', 'kapstadt', 'reykjavik', 'madrid', 'mexiko-stadt', 'buenos-aires', 'quito',
  'nairobi', 'kairo', 'neu-delhi', 'peking', 'singapur', 'moskau', 'los-angeles', 'honolulu', 'kiel', 'anchorage', 'lima', 'sao-paulo',
  'auckland', 'dakar', 'dubai', 'nuuk', 'perth', 'ushuaia', 'novosibirsk'];
/** Ortsname; namen: Eintrag der Sprache aus namen.json (fehlt er, gilt der englische Name) */
export const name = (o, lang, namen) => lang === 'de' ? o.name_de : (namen && namen[o.id]) || o.name_en;
