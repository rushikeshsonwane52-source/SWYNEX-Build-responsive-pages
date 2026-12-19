/* csv.js - CSV parser + validator for the practice data.
   Works in the browser (window.ServiceData) and in Node (require). */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.ServiceData = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var FIELDS = ['service_id', 'name', 'duration_min', 'price', 'available_slot'];
  var MIN_DURATION = 1;
  var MAX_DURATION = 480; // documented assumption: no service is longer than 8 hours

  // Minimal RFC 4180 parser: quoted fields, escaped quotes, CRLF or LF, optional BOM.
  function parseCSV(text) {
    text = String(text == null ? '' : text);
    if (text.charCodeAt(0) === 0xFEFF) text = text.slice(1);
    var rows = [], row = [], field = '', inQ = false, c;
    for (var i = 0; i < text.length; i++) {
      c = text.charAt(i);
      if (inQ) {
        if (c === '"') {
          if (text.charAt(i + 1) === '"') { field += '"'; i++; } else inQ = false;
        } else field += c;
      } else if (c === '"' && field === '') inQ = true;
      else if (c === ',') { row.push(field); field = ''; }
      else if (c === '\r') { /* ignore, \n ends the row */ }
      else if (c === '\n') { row.push(field); rows.push(row); row = []; field = ''; }
      else field += c;
    }
    if (field !== '' || row.length) { row.push(field); rows.push(row); }
    return rows.filter(function (r) { return !(r.length === 1 && r[0].trim() === ''); });
  }

  // Validate every record. Nothing is repaired or replaced: bad records are
  // reported with a reason and kept out of the service list.
  function validate(text) {
    var result = { valid: [], invalid: [], headerError: null, totalRecords: 0 };
    var rows = parseCSV(text);
    if (!rows.length) {
      result.headerError = 'The data file is empty (no header row found).';
      return result;
    }
    var header = rows[0].map(function (h) { return h.trim(); });
    var missing = FIELDS.filter(function (f) { return header.indexOf(f) === -1; });
    if (missing.length) {
      result.headerError = 'Missing column(s): ' + missing.join(', ') + '.';
      return result;
    }
    var seen = {};
    rows.slice(1).forEach(function (cells, idx) {
      var n = idx + 1, rec = {}, issues = [];
      header.forEach(function (h, k) { rec[h] = (cells[k] === undefined ? '' : cells[k]).trim(); });

      if (!rec.service_id) issues.push('Service ID is missing.');
      else if (!/^SERVICE-\d{4}$/.test(rec.service_id))
        issues.push('Service ID "' + rec.service_id + '" does not match the pattern SERVICE-0000.');
      else if (seen[rec.service_id])
        issues.push('Service ID "' + rec.service_id + '" is already used by record ' + seen[rec.service_id] + '.');
      else seen[rec.service_id] = n;

      if (!rec.name) issues.push('Name is missing.');

      var dur = Number(rec.duration_min);
      if (!rec.duration_min) issues.push('Duration is missing.');
      else if (!/^\d+$/.test(rec.duration_min) || dur < MIN_DURATION || dur > MAX_DURATION)
        issues.push('Duration must be a whole number from ' + MIN_DURATION + ' to ' + MAX_DURATION +
          ' minutes (found "' + rec.duration_min + '").');

      var price = Number(rec.price);
      if (!rec.price) issues.push('Price is missing.');
      else if (!/^\d+(\.\d+)?$/.test(rec.price))
        issues.push('Price must be a number of 0 or more (found "' + rec.price + '").');

      if (!rec.available_slot) issues.push('Start time is missing.');
      else if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(rec.available_slot))
        issues.push('Start time must be HH:MM in 24-hour time (found "' + rec.available_slot + '").');

      if (issues.length) {
        result.invalid.push({ record: n, service_id: rec.service_id, issues: issues });
      } else {
        result.valid.push({
          record: n, service_id: rec.service_id, name: rec.name,
          duration_min: dur, price: price, available_slot: rec.available_slot
        });
      }
    });
    result.totalRecords = rows.length - 1;
    return result;
  }

  return { FIELDS: FIELDS, MIN_DURATION: MIN_DURATION, MAX_DURATION: MAX_DURATION,
           parseCSV: parseCSV, validate: validate };
});
