// Intermediário (Cloudflare Worker) entre o Transcritor e a Groq.
// A chave da Groq fica guardada como SEGREDO na Cloudflare (GROQ_API_KEY)
// e nunca aparece no site nem no navegador de quem usa.
//
// Segredos/variáveis a cadastrar no painel da Cloudflare (Settings > Variables and Secrets):
//   GROQ_API_KEY   (Secret)  -> sua chave gsk_...
//   TEAM_PASSWORD  (Secret, opcional) -> senha simples da equipe; se vazio, não pede senha
//
// Só aceita pedidos vindos do site abaixo.
const ALLOWED_ORIGIN = 'https://jackson499.github.io';
const GROQ_URL = 'https://api.groq.com/openai/v1/audio/transcriptions';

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

    if (req.method === 'OPTIONS') return new Response(null, { headers: cors });
    if (req.headers.get('Origin') !== ALLOWED_ORIGIN) return reply(403, 'Origem não permitida.');
    if (req.method !== 'POST') return reply(405, 'Use POST.');
    if (!env.GROQ_API_KEY) return reply(500, 'Chave da Groq não configurada no intermediário.');
    if (env.TEAM_PASSWORD && req.headers.get('X-Team-Password') !== env.TEAM_PASSWORD) {
      return reply(401, 'Senha da equipe incorreta.');
    }

    // Repassa só os campos esperados; o modelo é fixo.
    const incoming = await req.formData();
    const out = new FormData();
    for (const field of ['file', 'language', 'response_format', 'temperature']) {
      const value = incoming.get(field);
      if (value !== null) out.append(field, value);
    }
    out.set('model', 'whisper-large-v3-turbo');

    const groq = await fetch(GROQ_URL, {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + env.GROQ_API_KEY },
      body: out
    });

    const headers = new Headers(cors);
    headers.set('Content-Type', groq.headers.get('Content-Type') || 'application/json');
    const retry = groq.headers.get('retry-after');
    if (retry) headers.set('Retry-After', retry);
    return new Response(groq.body, { status: groq.status, headers });
  }
};
