// Node unit tests for js/csv.js. Prints one JSON line per case.
const S = require('../js/csv.js');
const out = [];
function t(name, expected, observed) {
  out.push({ name, expected, observed, pass: JSON.stringify(expected) === JSON.stringify(observed) });
}
t('quoted comma kept in one field', ['Cut, wash', '30'], S.parseCSV('a,b\n"Cut, wash",30')[1]);
t('escaped quote', ['5" nail'], S.parseCSV('a\n"5"" nail"')[1]);
t('CRLF line endings', 3, S.parseCSV('a,b\r\n1,2\r\n3,4\r\n').length);
t('BOM removed from header', 'service_id', S.parseCSV('\uFEFFservice_id,name')[0][0]);
t('blank lines ignored', 2, S.parseCSV('a\n\n1\n\n').length);
const r = S.validate('service_id,name,duration_min,price,available_slot\n SERVICE-0001 , Spaced ,30,10.50, 09:00 ');
t('whitespace trimmed and price decimal accepted', [1, 0, 'Spaced', 10.5, '09:00'],
  [r.valid.length, r.invalid.length, r.valid[0] && r.valid[0].name, r.valid[0] && r.valid[0].price, r.valid[0] && r.valid[0].available_slot]);
t('missing column reported', 'Missing column(s): price.', S.validate('service_id,name,duration_min,available_slot\n').headerError);
t('boundary durations 1 and 480 valid, 0 and 481 invalid', [2, 2],
  (() => { const q = S.validate('service_id,name,duration_min,price,available_slot\nSERVICE-0001,a,1,1,09:00\nSERVICE-0002,a,480,1,09:00\nSERVICE-0003,a,0,1,09:00\nSERVICE-0004,a,481,1,09:00'); return [q.valid.length, q.invalid.length]; })());
t('time boundaries 00:00 and 23:59 valid, 24:00 invalid', [2, 1],
  (() => { const q = S.validate('service_id,name,duration_min,price,available_slot\nSERVICE-0001,a,5,1,00:00\nSERVICE-0002,a,5,1,23:59\nSERVICE-0003,a,5,1,24:00'); return [q.valid.length, q.invalid.length]; })());
console.log(JSON.stringify(out));
