// Cole no console de uma página do Flow (flow.google.com/project/...).
// Registra chamadas batchexecute em window.__cap2, mascarando dados sensíveis.
// Veja com:  window.__cap2.map(r => ({rpc: (r.u.match(/rpcids=([^&]+)/)||[])[1], body: r.body, resp: r.resp}))
(() => {
  if (window.__hooked) return 'already';
  window.__hooked = true;
  window.__cap2 = [];
  const red = s => (s || '')
    .replace(/(f\.sid=)[^&]+/, '$1X')
    .replace(/(^|&)(at=)[^&]+/, '$1$2X')
    .replace(/0cAFcWeA[\w-]+/g, '<RECAPTCHA_TOKEN>');
  const prev = window.fetch;
  window.fetch = async function (i, o) {
    const url = i instanceof Request ? i.url : String(i);
    if (!/batchexecute/.test(url)) return prev.apply(this, arguments);
    const rec = { t: Date.now(), u: red(url) };
    try { rec.body = red(i instanceof Request ? await i.clone().text() : (o && o.body) || ''); } catch (e) { rec.body = '[binary]'; }
    window.__cap2.push(rec);
    const r = await prev.apply(this, arguments);
    r.clone().text().then(t => { rec.status = r.status; rec.resp = t.slice(0, 8000); }).catch(() => {});
    return r;
  };
  return 'installed';
})();
