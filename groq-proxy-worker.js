// Intermediário (Cloudflare Worker) entre o Transcritor e as APIs de IA.
// As chaves ficam guardadas como SEGREDOS na Cloudflare e nunca aparecem
// no site nem no navegador de quem usa.
//
// Segredos a cadastrar no painel da Cloudflare (Settings > Variables and Secrets):
//   GROQ_API_KEY    -> chave da Groq (gsk_...)
//   GEMINI_API_KEY  -> chave do Google AI Studio (AIza...)
//   TEAM_PASSWORD   -> opcional: senha simples da equipe; se vazio, não pede senha
//
// Rotas:
//   POST /groq    -> transcrição na Groq (multipart, Whisper Large v3 Turbo)
//   POST /gemini  -> transcrição no Gemini (JSON generateContent)
//
// Só aceita pedidos vindos do site abaixo.
const ALLOWED_ORIGIN = 'https://jackson499.github.io';
const GROQ_URL = 'https://api.groq.com/openai/v1/audio/transcriptions';
const GEMINI_MODEL = 'gemini-3.5-flash-lite';
const GEMINI_URL = 'https://generativelanguage.googleapis.com/v1beta/models/' + GEMINI_MODEL + ':generateContent';

export default {
  async fetch(req, env) {
    const cors = {
      'Access-Control-Allow-Origin': ALLOWED_ORIGIN,
      'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type, X-Team-Password',
      'Access-Control-Expose-Headers': 'Retry-After'
    };
    const reply = (status, message) =>
      new Response(JSON.stringify({ error: { message } }), {
        status, headers: { ...cors, 'Content-Type': 'application/json' }
      });
    const relay = (upstream) => {
      const headers = new Headers(cors);
      headers.set('Content-Type', upstream.headers.get('Content-Type') || 'application/json');
      const retry = upstream.headers.get('retry-after');
      if (retry) headers.set('Retry-After', retry);
      return new Response(upstream.body, { status: upstream.status, headers });
    };

    if (req.method === 'OPTIONS') return new Response(null, { headers: cors });
    if (req.headers.get('Origin') !== ALLOWED_ORIGIN) return reply(403, 'Origem não permitida.');
    if (req.method !== 'POST') return reply(405, 'Use POST.');
    if (env.TEAM_PASSWORD && req.headers.get('X-Team-Password') !== env.TEAM_PASSWORD) {
      return reply(401, 'Senha da equipe incorreta.');
    }

    const path = new URL(req.url).pathname.replace(/\/+$/, '');

    if (path === '/gemini') {
      if (!env.GEMINI_API_KEY) return reply(500, 'Chave do Gemini não configurada no intermediário.');
      const body = await req.text();
      const upstream = await fetch(GEMINI_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'x-goog-api-key': env.GEMINI_API_KEY },
        body
      });
      return relay(upstream);
    }

    if (path === '/groq' || path === '') {
      if (!env.GROQ_API_KEY) return reply(500, 'Chave da Groq não configurada no intermediário.');
      // Repassa só os campos esperados; o modelo é fixo.
      const incoming = await req.formData();
      const out = new FormData();
      for (const field of ['file', 'language', 'response_format', 'temperature']) {
        const value = incoming.get(field);
        if (value !== null) out.append(field, value);
      }
      out.set('model', 'whisper-large-v3-turbo');
      const upstream = await fetch(GROQ_URL, {
        method: 'POST',
        headers: { Authorization: 'Bearer ' + env.GROQ_API_KEY },
        body: out
      });
      return relay(upstream);
    }

    return reply(404, 'Rota não encontrada.');
  }
};
