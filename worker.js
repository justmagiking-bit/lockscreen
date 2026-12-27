// Cloudflare Worker: a private page reader for this app.
const APP = 'https://YOUR-NAME.github.io';   // your app's address, no path or slash at the end
const SITES = ['example.com'];               // hosts of the pages you want to read

export default {
  async fetch(req) {
    if (req.headers.get('Origin') !== APP) return new Response('Forbidden', { status: 403 });
    const cors = { 'Access-Control-Allow-Origin': APP };
    try {
      let target = new URL(new URL(req.url).searchParams.get('url'));
      for (let hop = 0; hop < 4; hop++) {
        if (target.protocol !== 'https:' || !SITES.includes(target.hostname))
          return new Response('Site not allowed', { status: 403, headers: cors });
        const r = await fetch(target, { redirect: 'manual' });
        const next = r.headers.get('Location');
        if (r.status >= 300 && r.status < 400 && next) { target = new URL(next, target); continue; }
        return new Response(r.body, { status: r.status, headers: { ...cors, 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' } });
      }
      return new Response('Too many redirects', { status: 502, headers: cors });
    } catch {
      return new Response('Bad request', { status: 400, headers: cors });
    }
  }
};
