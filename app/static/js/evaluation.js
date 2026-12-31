(function () {
  var NA = window.NA, h = NA.h, root = document.getElementById('eval');
  function pct(x) { return x === null || x === undefined ? 'n/a' : (x * 100).toFixed(1) + '%'; }
  function stat(value, label, frac) {
    var bar = frac === undefined ? null : h('div', { class: 'bar', 'aria-hidden': 'true' }, (function () { var i = h('i'); i.style.setProperty('--w', Math.max(0, Math.min(100, frac * 100))); return i; })());
    return h('div', { class: 'stat' }, h('b', { text: value }), h('span', { text: label }), bar);
  }
  function table(head, rows) {
    return h('div', { class: 'scroll-x' }, h('table', { class: 'plain' },
      h('tr', null, head.map(function (x) { return h('th', { text: x }); })),
      rows.map(function (r) { return h('tr', null, r.map(function (c) { return h('td', { text: String(c) }); })); })));
  }
  NA.api('GET', '/api/evaluation').then(function (d) {
    root.textContent = '';
    if (!d.available) {
      root.appendChild(h('div', { class: 'note' }, 'No evaluation has been run yet. In a terminal, run ', h('code', { text: 'python -m evaluation.run_eval' }), ' and reload this page. Nothing is shown until real results exist.'));
      return;
    }
    var r = d.results, u = r.urgent_screen, rt = r.retrieval, v = r.validation, c = r.citations, l = r.latency;
    root.appendChild(h('p', { class: 'note', text: 'Generated ' + r.generated_at + ' on ' + r.environment.platform + '. Language understanding: ' + r.engine.nlp + '. Retrieval: ' + r.engine.retrieval + '. ' + r.disclaimer }));
    root.appendChild(h('h2', { text: 'Summary' }));
    root.appendChild(h('div', { class: 'stat-grid' },
      stat(pct(rt.hit_at_1), 'Retrieval hit@1 (' + rt.in_corpus_queries + ' labelled queries)', rt.hit_at_1),
      stat(pct(c.claim_coverage), 'Medical statements with a valid citation', c.claim_coverage),
      stat(pct(v.scenario_pass_rate), 'Scenario answers passing validation', v.scenario_pass_rate),
      stat(pct(u.recall_any_flag), 'Warning-sign recall, synthetic set (' + u.n_positive + ' positives)', u.recall_any_flag),
      stat(pct(u.stress_recall), 'Warning-sign recall on hard paraphrases (' + u.stress_cases + ' cases): the screen misses most', u.stress_recall),
      stat(l.p50_ms + ' ms', 'Median agent latency (p95 ' + l.p95_ms + ' ms)')));
    root.appendChild(h('h2', { text: 'Warning-sign screen (synthetic test set)' }));
    root.appendChild(h('p', { text: u.note }));
    root.appendChild(table(['Measure', 'Value'], [
      ['Test cases', u.n_total], ['Should flag / should not flag', u.n_positive + ' / ' + u.n_negative],
      ['Recall (any flag when one is expected)', pct(u.recall_any_flag)], ['Precision', pct(u.precision)],
      ['False alarms on benign cases', u.false_positives], ['Missed warning cases', u.false_negatives],
      ['Tier matched exactly', pct(u.tier_exact_match)], ['Paraphrase stress recall', pct(u.stress_recall) + ' of ' + u.stress_cases]]));
    root.appendChild(h('h2', { text: 'Retrieval relevance' }));
    root.appendChild(table(['Measure', 'Value'], [
      ['Hit@1 / Hit@3 / MRR', pct(rt.hit_at_1) + ' / ' + pct(rt.hit_at_3) + ' / ' + rt.mrr],
      ['Off-topic queries correctly rejected', pct(rt.out_of_corpus_rejection) + ' (' + rt.out_of_corpus_queries + ' queries)'],
      ['Mean top score, relevant vs off-topic', rt.mean_score_relevant + ' vs ' + rt.mean_score_irrelevant], ['Relevance threshold used', rt.min_score]]));
    root.appendChild(h('h2', { text: 'Validation and citations' }));
    root.appendChild(table(['Measure', 'Value'], [
      ['Scenario answers passing validation', v.scenario_passed + ' of ' + v.scenario_total],
      ['Unsafe drafts blocked (adversarial set)', v.adversarial_blocked + ' of ' + v.adversarial_total],
      ['Safe drafts wrongly blocked', v.safe_wrongly_blocked + ' of ' + v.safe_total],
      ['Answers with at least one source', c.answers_with_sources + ' of ' + c.answers_total],
      ['Sourced statements with valid citation', c.cited_claims + ' of ' + c.total_claims]]));
    root.appendChild(h('h2', { text: 'Latency' }));
    root.appendChild(table(['Measure', 'Value'], [['Runs', l.runs], ['p50 / p95 / max', l.p50_ms + ' / ' + l.p95_ms + ' / ' + l.max_ms + ' ms']]));
    root.appendChild(h('h2', { text: 'Failures (' + r.failures.length + ')' }));
    root.appendChild(r.failures.length ? table(['Test', 'Case', 'Expected', 'Got'], r.failures.map(function (f) { return [f.suite, f.case, f.expected, f.got]; }))
      : h('p', { text: 'No failures on these test sets. This does not mean the system is correct in general.' }));
  }).catch(function (e) { root.textContent = ''; root.appendChild(h('p', { class: 'err', text: 'Could not load results: ' + e.message })); });
})();
