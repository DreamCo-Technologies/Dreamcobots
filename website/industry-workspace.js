(() => {
  const root = document.querySelector('[data-industry]');
  if (!root) return;
  const id = root.dataset.industry;
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const evalExpr = (expr, values) => {
    if (!/^[0-9+\-*/().\sA-Za-z_]+$/.test(expr)) throw new Error('bad expression');
    const names = Object.keys(values);
    const fn = new Function(...names, `return (${expr});`);
    return fn(...names.map((name) => values[name]));
  };
  Promise.all([
    fetch(`data/industries/${id}.json`, { cache: 'no-store' }).then((r) => r.json()),
    fetch('data/industries/funding.json', { cache: 'no-store' }).then((r) => r.json()),
    fetch('data/bot-fleet-catalog.json', { cache: 'no-store' }).then((r) => r.json()).catch(() => ({ bots: [] })),
  ]).then(([pack, fundingIndex, fleet]) => {
    const form = document.getElementById('iw-calc');
    form.innerHTML = pack.calculator.inputs.map((field) => `<label>${esc(field.label)}<input name="${esc(field.id)}" type="number" step="any" value="${esc(field.default)}" /></label>`).join('') + '<button class="btn btn-primary" type="submit">Calculate</button>';
    const run = () => {
      const values = {};
      pack.calculator.inputs.forEach((field) => { values[field.id] = Number(form.elements[field.id].value); });
      document.getElementById('iw-calc-result').innerHTML = pack.calculator.outputs.map((item) => {
        const value = evalExpr(item.expr, values);
        return `<p><strong>${esc(item.label)}:</strong> ${Number.isFinite(value) ? value.toFixed(2) : 'n/a'} ${esc(item.unit || '')}</p>`;
      }).join('') + '<p>Planning arithmetic only. Not a forecast, award, or offer.</p>';
    };
    form.addEventListener('submit', (event) => { event.preventDefault(); run(); });
    run();
    const bots = (fleet.bots || []).filter((bot) => bot.identity && bot.identity.division === pack.name);
    document.getElementById('iw-roster').innerHTML = bots.length
      ? bots.map((bot) => `<p><a href="bots.html?prospectus=${encodeURIComponent(bot.identity.slug || bot.slug || '')}">${esc(bot.identity.displayName || bot.identity.slug)}</a></p>`).join('')
      : '<p>No fleet roster is registered for this industry yet.</p>';
    document.getElementById('iw-lifecycle').innerHTML = pack.lifecycle.map((step) => `<li>${esc(step)}</li>`).join('');
    const funding = fundingIndex.industries[id];
    const sourceByUrl = Object.fromEntries(Object.values(fundingIndex.sources).map((source) => [source.url, source]));
    const links = (idsOrUrls) => (idsOrUrls || []).map((key) => {
      const source = fundingIndex.sources[key] || sourceByUrl[key];
      return source ? `<p class="iw-source"><a href="${esc(source.url)}">${esc(source.title)}</a></p>` : '';
    }).join('') || '<p>No copied opportunity list.</p>';
    const block = (title, status, idsOrUrls, note) => `<h3>${esc(title)} <span class="iw-status">${esc(status)}</span></h3>${links(idsOrUrls)}${note ? `<p>${esc(note)}</p>` : ''}`;
    document.getElementById('iw-funding-body').innerHTML =
      block('Federal grants', 'source_linked', [...fundingIndex.shared.federal, ...(funding.industry_grant_urls || [])]) +
      block('State grants', 'source_linked', fundingIndex.shared.state, funding.state_note) +
      block('Foundation grants', funding.foundation_status, fundingIndex.shared.foundation, funding.foundation_note) +
      block('SBA loans', 'source_linked', fundingIndex.shared.sba) +
      block('Industry loans', funding.industry_loan_status, funding.industry_loan_urls, funding.industry_loan_note) +
      block('SAM.gov contracts', 'source_linked', fundingIndex.shared.sam, funding.sam_note) +
      block('Private RFPs', funding.private_rfp_status, [], funding.private_rfp_note);
  }).catch((error) => {
    document.getElementById('iw-calc-result').textContent = `Workspace data unavailable: ${error.message}`;
  });
})();
