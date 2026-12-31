/* Result-set comparison used by every exercise checker (browser) and by tools/check_sql.mjs (Node).
   compare(learner, expected, ordered) -> { ok, message }
   A result is { columns: [...], values: [[...], ...] } as returned by sql.js db.exec().
   Rules: column names are ignored; column order is ignored (columns are matched by their values);
   numbers are compared to 2 decimal places; row order matters only when ordered = true. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.SQLCheck = factory();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  function norm(v) {
    if (v === null || v === undefined) return '\u0000NULL';
    if (typeof v === 'number') {
      var r = Math.round(v * 100) / 100;
      if (Object.is(r, -0)) r = 0;
      return 'n:' + r.toFixed(2);
    }
    if (typeof v === 'string' && /^-?\d+(\.\d+)?$/.test(v.trim()) && v.trim().length < 16) {
      return 'n:' + (Math.round(parseFloat(v) * 100) / 100).toFixed(2);
    }
    if (v instanceof Uint8Array) return 'b:' + Array.prototype.join.call(v, ',');
    return 's:' + String(v);
  }

  function colSig(values, j) {
    var a = values.map(function (row) { return norm(row[j]); });
    a.sort();
    return a.join('\u0001');
  }

  function rowKey(row) { return row.map(norm).join('\u0002'); }

  function last(res) {
    if (!res) return { columns: [], values: [] };
    if (Array.isArray(res)) return res.length ? res[res.length - 1] : { columns: [], values: [] };
    return res;
  }

  function compare(learnerRes, expectedRes, ordered) {
    var L = last(learnerRes), E = last(expectedRes);
    var lc = L.columns.length, ec = E.columns.length;
    if (!L.values.length && E.values.length) {
      return { ok: false, message: 'Your query returned no rows. The expected result has ' + E.values.length + ' row' + (E.values.length === 1 ? '' : 's') + '.' };
    }
    if (lc !== ec) {
      return { ok: false, message: 'Your result has ' + lc + ' column' + (lc === 1 ? '' : 's') + '; the expected result has ' + ec + '. Check your SELECT list.' };
    }
    if (L.values.length !== E.values.length) {
      return { ok: false, message: 'Your result has ' + L.values.length + ' row' + (L.values.length === 1 ? '' : 's') + '; the expected result has ' + E.values.length + '. Check your filters, joins and grouping.' };
    }
    // match learner columns to expected columns by their value signature
    var esig = [], lsig = [], map = [], used = [];
    for (var j = 0; j < ec; j++) { esig.push(colSig(E.values, j)); lsig.push(colSig(L.values, j)); }
    for (j = 0; j < ec; j++) {
      var found = -1;
      if (!used[j] && lsig[j] === esig[j]) found = j;
      for (var k = 0; found < 0 && k < lc; k++) if (!used[k] && lsig[k] === esig[j]) found = k;
      if (found < 0) {
        return { ok: false, message: 'The column "' + E.columns[j] + '" in the expected result does not match any of your columns. Compare your calculations, rounding and filters.' };
      }
      used[found] = true; map.push(found);
    }
    var Lr = L.values.map(function (row) { return map.map(function (k) { return row[k]; }); });
    var lk = Lr.map(rowKey), ek = E.values.map(rowKey);
    if (ordered) {
      for (var i = 0; i < ek.length; i++) {
        if (lk[i] !== ek[i]) {
          var a = lk.slice().sort().join('\u0003'), b = ek.slice().sort().join('\u0003');
          if (a === b) return { ok: false, message: 'Right rows, wrong order. Check your ORDER BY, including the direction and any tie-breaker.' };
          return { ok: false, message: 'Row ' + (i + 1) + ' differs from the expected result.' };
        }
      }
    } else {
      var sa = lk.slice().sort(), sb = ek.slice().sort();
      for (i = 0; i < sa.length; i++) {
        if (sa[i] !== sb[i]) return { ok: false, message: 'Your columns match, but some rows differ from the expected result. Check filters and how rows are combined.' };
      }
    }
    return { ok: true, message: 'Correct. Your result matches the expected ' + E.values.length + ' row' + (E.values.length === 1 ? '' : 's') + '.' };
  }

  return { compare: compare, norm: norm };
}));
