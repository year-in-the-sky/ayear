// Ortsnamen auf Spanisch und Franzoesisch, wo sie vom englischen Namen abweichen; Staedte, die der Globus immer beschriftet
export const GROSS = ['london', 'new-york', 'tokio', 'sydney', 'kapstadt', 'reykjavik', 'madrid', 'mexiko-stadt', 'buenos-aires', 'quito',
  'nairobi', 'kairo', 'neu-delhi', 'peking', 'singapur', 'moskau', 'los-angeles', 'honolulu', 'kiel', 'anchorage', 'lima', 'sao-paulo',
  'auckland', 'dakar', 'dubai', 'nuuk', 'perth', 'ushuaia', 'novosibirsk'];
export const NAMEN = {
  es: { 'new-york': 'Nueva York', london: 'Londres', tokio: 'Tokio', sydney: 'Sídney', kapstadt: 'Ciudad del Cabo', reykjavik: 'Reikiavik',
    'mexiko-stadt': 'Ciudad de México', kairo: 'El Cairo', 'neu-delhi': 'Nueva Delhi', peking: 'Pekín', singapur: 'Singapur', moskau: 'Moscú',
    'sao-paulo': 'São Paulo', paris: 'París', berlin: 'Berlín', wien: 'Viena', rom: 'Roma', lissabon: 'Lisboa', athen: 'Atenas', bruessel: 'Bruselas',
    kopenhagen: 'Copenhague', stockholm: 'Estocolmo', warschau: 'Varsovia', prag: 'Praga', bern: 'Berna', zuerich: 'Zúrich', mailand: 'Milán',
    marseille: 'Marsella', muenchen: 'Múnich', hamburg: 'Hamburgo', koeln: 'Colonia', dresden: 'Dresde', edinburgh: 'Edimburgo', dublin: 'Dublín',
    luxemburg: 'Luxemburgo', kiew: 'Kiev', bukarest: 'Bucarest', belgrad: 'Belgrado', istanbul: 'Estambul', algier: 'Argel', tunis: 'Túnez',
    seoul: 'Seúl', jerewan: 'Ereván', montreal: 'Montreal', 'san-francisco': 'San Francisco', havanna: 'La Habana', 'panama-stadt': 'Ciudad de Panamá',
    'guatemala-stadt': 'Ciudad de Guatemala', bogota: 'Bogotá', asuncion: 'Asunción', brasilia: 'Brasilia', 'rio-de-janeiro': 'Río de Janeiro',
    'santiago-de-chile': 'Santiago de Chile', 'san-jose': 'San José', 'port-au-prince': 'Puerto Príncipe', 'washington-d-c': 'Washington D. C.',
    johannesburg: 'Johannesburgo', 'addis-abeba': 'Adís Abeba', teheran: 'Teherán', bagdad: 'Bagdad', damaskus: 'Damasco', riad: 'Riad' },
  fr: { london: 'Londres', tokio: 'Tokyo', kapstadt: 'Le Cap', 'mexiko-stadt': 'Mexico', kairo: 'Le Caire', peking: 'Pékin', singapur: 'Singapour',
    moskau: 'Moscou', dubai: 'Dubaï', wien: 'Vienne', rom: 'Rome', lissabon: 'Lisbonne', athen: 'Athènes', bruessel: 'Bruxelles', kopenhagen: 'Copenhague',
    warschau: 'Varsovie', prag: 'Prague', bern: 'Berne', zuerich: 'Zurich', mailand: 'Milan', marseille: 'Marseille', muenchen: 'Munich',
    hamburg: 'Hambourg', koeln: 'Cologne', dresden: 'Dresde', nuernberg: 'Nuremberg', edinburgh: 'Édimbourg', genf: 'Genève', barcelona: 'Barcelone',
    luxemburg: 'Luxembourg', kiew: 'Kiev', bukarest: 'Bucarest', algier: 'Alger', tripolis: 'Tripoli', seoul: 'Séoul', jerewan: 'Erevan',
    montreal: 'Montréal', havanna: 'La Havane', 'panama-stadt': 'Panama', 'guatemala-stadt': 'Guatemala', 'santiago-de-chile': 'Santiago du Chili',
    'addis-abeba': 'Addis-Abeba', teheran: 'Téhéran', bagdad: 'Bagdad', damaskus: 'Damas', beirut: 'Beyrouth', riad: 'Riyad', hanoi: 'Hanoï',
    'sao-paulo': 'São Paulo', nouakchott: 'Nouakchott', manila: 'Manille', 'neu-delhi': 'New Delhi', dakar: 'Dakar' }
};
export const name = (o, lang) => lang === 'de' ? o.name_de : (NAMEN[lang] && NAMEN[lang][o.id]) || o.name_en;
