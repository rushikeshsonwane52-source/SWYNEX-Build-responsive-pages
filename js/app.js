/* app.js - loads the CSV, validates it, and renders the pages. */
(function () {
  'use strict';

  var DEFAULT_PATH = 'data/practice-data.csv';

  // Test hook: ?data=tests/fixtures/<name>.csv loads a synthetic test file instead.
  // Only that folder is allowed, so the page can't be pointed at arbitrary URLs.
  function dataPath() {
    var p = new URLSearchParams(location.search).get('data');
    return p && /^tests\/fixtures\/[\w.-]+\.csv$/.test(p) ? p : null;
  }

  function loadData() {
    var custom = dataPath();
    var path = custom || DEFAULT_PATH;
    return fetch(path, { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); })
      .then(function (t) { return { text: t, source: path }; })
      .catch(function (err) {
        if (!custom && window.PRACTICE_CSV) // opened from file:// - use the embedded copy
          return { text: window.PRACTICE_CSV, source: DEFAULT_PATH + ' (embedded copy)' };
        throw err;
      });
  }

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') node.textContent = attrs[k];
      else node.setAttribute(k, attrs[k]);
    });
    (children || []).forEach(function (c) { node.appendChild(c); });
    return node;
  }

  function fmtDuration(m) { return m + ' min'; }
  function fmtPrice(p) { return String(p); }

  function setSource(source) {
    var s = document.getElementById('data-source');
    if (s) s.textContent = 'Data source: ' + source + '. All values are fictional practice data.';
  }

  function showFailure(container, message) {
    container.replaceChildren(el('p', { 'class': 'notice notice-error', role: 'alert', text: message }));
  }

  /* ---------------- Services page ---------------- */
  function initList() {
    var list = document.getElementById('service-list');
    var count = document.getElementById('result-count');
    var chips = document.getElementById('slot-filter');
    var sortSel = document.getElementById('sort');
    var review = document.getElementById('review');
    var reviewList = document.getElementById('review-list');
    var reviewTitle = document.getElementById('review-title');
    var state = { slot: 'all', sort: 'id', data: null };

    loadData().then(function (res) {
      setSource(res.source);
      state.data = ServiceData.validate(res.text);
      if (state.data.headerError) {
        document.getElementById('controls').hidden = true;
        count.textContent = '';
        showFailure(list.parentNode, 'Services cannot be shown. ' + state.data.headerError);
        list.hidden = true;
        return;
      }
      buildChips();
      renderReview();
      render();
    }).catch(function () {
      document.getElementById('controls').hidden = true;
      count.textContent = '';
      showFailure(list.parentNode, 'Services could not be loaded. Check that data/practice-data.csv is in the project folder, then reload.');
      list.hidden = true;
    });

    function slots() {
      var set = {};
      state.data.valid.forEach(function (s) { set[s.available_slot] = (set[s.available_slot] || 0) + 1; });
      return Object.keys(set).sort().map(function (k) { return { slot: k, n: set[k] }; });
    }

    function buildChips() {
      var items = [{ slot: 'all', n: state.data.valid.length }].concat(slots());
      chips.replaceChildren.apply(chips, items.map(function (it, i) {
        var id = 'slot-' + (it.slot === 'all' ? 'all' : it.slot.replace(':', ''));
        var input = el('input', { type: 'radio', name: 'slot', id: id, value: it.slot });
        if (i === 0) input.checked = true;
        input.addEventListener('change', function () { state.slot = it.slot; render(); });
        var label = el('label', { 'class': 'chip', 'for': id }, [
          input,
          el('span', { text: (it.slot === 'all' ? 'All times' : it.slot) + ' (' + it.n + ')' })
        ]);
        return label;
      }));
      sortSel.addEventListener('change', function () { state.sort = sortSel.value; render(); });
    }

    function sorted(items) {
      var by = {
        'id': function (a, b) { return a.service_id.localeCompare(b.service_id); },
        'price-asc': function (a, b) { return a.price - b.price; },
        'price-desc': function (a, b) { return b.price - a.price; },
        'duration-asc': function (a, b) { return a.duration_min - b.duration_min; },
        'duration-desc': function (a, b) { return b.duration_min - a.duration_min; }
      }[state.sort];
      return items.slice().sort(function (a, b) { return by(a, b) || a.service_id.localeCompare(b.service_id); });
    }

    function render() {
      var all = state.data.valid;
      var shown = sorted(all.filter(function (s) { return state.slot === 'all' || s.available_slot === state.slot; }));
      list.replaceChildren.apply(list, shown.map(card));
      var where = state.slot === 'all' ? '' : ' starting at ' + state.slot;
      if (!all.length) {
        count.textContent = 'No services found in the data file.';
        count.className = 'notice';
      } else {
        count.className = 'count';
        count.textContent = 'Showing ' + shown.length + ' of ' + all.length + ' services' + where + '.';
      }
    }

    function card(s) {
      var id = 'svc-' + s.service_id;
      var link = el('a', {
        'class': 'btn', href: 'service.html?id=' + encodeURIComponent(s.service_id),
        'aria-label': 'View details for ' + s.name + ', ' + s.service_id, text: 'View details'
      });
      return el('li', { 'class': 'card' }, [
        el('h2', { id: id, text: s.name }),
        el('p', { 'class': 'sid', text: s.service_id }),
        el('dl', {}, [
          el('div', {}, [el('dt', { text: 'Start time' }), el('dd', { 'class': 'slot', text: s.available_slot })]),
          el('div', {}, [el('dt', { text: 'Duration' }), el('dd', { text: fmtDuration(s.duration_min) })]),
          el('div', {}, [el('dt', { text: 'Price' }), el('dd', { text: fmtPrice(s.price) })])
        ]),
        link
      ]);
    }

    function renderReview() {
      var bad = state.data.invalid;
      review.hidden = bad.length === 0;
      if (!bad.length) return;
      reviewTitle.textContent = bad.length + (bad.length === 1 ? ' record needs review' : ' records need review');
      reviewList.replaceChildren.apply(reviewList, bad.map(function (b) {
        var who = b.service_id ? 'Record ' + b.record + ' (' + b.service_id + ')' : 'Record ' + b.record;
        return el('li', {}, [
          el('strong', { text: who + ': ' }),
          document.createTextNode(b.issues.join(' '))
        ]);
      }));
    }
  }

  /* ---------------- Service detail page ---------------- */
  function initDetail() {
    var box = document.getElementById('detail');
    var id = new URLSearchParams(location.search).get('id') || '';

    function notFound(msg) {
      document.title = 'Service not found - Practice Booking Desk';
      box.replaceChildren(
        el('h1', { text: 'Service not found' }),
        el('p', { 'class': 'notice notice-error', role: 'alert', text: msg }),
        el('a', { 'class': 'btn', href: 'index.html', text: 'Back to all services' })
      );
    }

    loadData().then(function (res) {
      setSource(res.source);
      var data = ServiceData.validate(res.text);
      if (data.headerError) return notFound('Services cannot be shown. ' + data.headerError);
      var s = data.valid.filter(function (x) { return x.service_id === id; })[0];
      if (!s) return notFound(id ? 'No valid service with ID "' + id + '" exists in the data.' : 'No service ID was given in the link.');

      document.title = s.name + ' (' + s.service_id + ') - Practice Booking Desk';
      var status = el('p', { 'class': 'notice notice-ok', id: 'request-status', role: 'status' });
      var btn = el('button', { type: 'button', 'class': 'btn btn-primary', text: 'Request the ' + s.available_slot + ' slot' });
      btn.addEventListener('click', function () {
        status.textContent = 'Practice request shown on this screen only: ' + s.name + ' (' + s.service_id +
          ') at ' + s.available_slot + '. Nothing was saved or sent.';
      });
      box.replaceChildren(
        el('a', { 'class': 'back', href: 'index.html', text: 'Back to all services' }),
        el('h1', { text: s.name }),
        el('p', { 'class': 'sid', text: s.service_id }),
        el('dl', { 'class': 'detail-list' }, [
          el('div', {}, [el('dt', { text: 'Start time' }), el('dd', { 'class': 'slot', text: s.available_slot })]),
          el('div', {}, [el('dt', { text: 'Duration' }), el('dd', { text: fmtDuration(s.duration_min) })]),
          el('div', {}, [el('dt', { text: 'Price' }), el('dd', { text: fmtPrice(s.price) })])
        ]),
        btn, status
      );
    }).catch(function () {
      notFound('The service data could not be loaded. Check that data/practice-data.csv is in the project folder, then reload.');
    });
  }

  var page = document.body.getAttribute('data-page');
  if (page === 'list') initList();
  else if (page === 'detail') initDetail();
  else if (page === 'notes') loadData().then(function (r) { setSource(r.source); });
})();
