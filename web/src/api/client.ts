import axios from 'axios';

const api = axios.create({
  baseURL: '/v2',
  timeout: 30_000,
  headers: { 'Content-Type': 'application/json' },
});

// Graph space header interceptor
let currentGraphSpaceId = '';

export function setGraphSpaceId(id: string) {
  currentGraphSpaceId = id;
  api.defaults.headers.common['X-Graph-Space-Id'] = id;
}

export function getGraphSpaceId() {
  return currentGraphSpaceId;
}

// Response interceptor for error handling
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      console.error('Unauthorized');
    }
    return Promise.reject(err);
  },
);

// ── SSE helper ──────────────────────────────────────────────

export interface SSEEvent {
  event: string;
  data: any;
}

export async function* streamDreamCode(
  intent: string,
  graphSpaceId: string,
  conversationId?: string,
): AsyncGenerator<SSEEvent> {
  const resp = await fetch('/v2/dream-code', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Graph-Space-Id': graphSpaceId,
    },
    body: JSON.stringify({ intent, conversation_id: conversationId, context: {} }),
  });

  if (!resp.ok) throw new Error(`dream-code error: ${resp.status}`);
  const reader = resp.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let currentEvent = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (line.startsWith('event: ')) {
        currentEvent = line.slice(7).trim();
      } else if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6));
          yield { event: currentEvent, data };
        } catch { /* skip malformed */ }
        currentEvent = '';
      }
    }
  }
}

export async function* streamJobEvents(jobId: string): AsyncGenerator<SSEEvent> {
  const resp = await fetch(`/v2/jobs/${jobId}/events`, {
    headers: { Accept: 'text/event-stream' },
  });
  if (!resp.ok) throw new Error(`job events error: ${resp.status}`);
  const reader = resp.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let currentEvent = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (line.startsWith('event: ')) currentEvent = line.slice(7).trim();
      else if (line.startsWith('data: ')) {
        try { yield { event: currentEvent, data: JSON.parse(line.slice(6)) }; }
        catch { /* skip */ }
        currentEvent = '';
      }
    }
  }
}

// ── REST endpoints ──────────────────────────────────────────

export const graphSpaces = {
  list: () => api.get('/graph-spaces').then((r) => r.data),
  create: (name: string, description = '') =>
    api.post('/graph-spaces', { name, description }).then((r) => r.data),
  get: (id: string) => api.get(`/graph-spaces/${id}`).then((r) => r.data),
};

export const episodes = {
  ingest: (content: string, source = '', episodeType = 'narrative') =>
    api
      .post('/episodes:ingest', { content, source, episode_type: episodeType })
      .then((r) => r.data),
  list: () => api.get('/episodes').then((r) => r.data),
};

export const search = {
  hybrid: (query: string, topK = 20) =>
    api.post('/search', { query, top_k: topK }).then((r) => r.data),
  subgraph: (centerFamilyId: string, maxDepth = 2) =>
    api
      .post('/subgraph:focus', { center_family_id: centerFamilyId, max_depth: maxDepth })
      .then((r) => r.data),
};

export const concepts = {
  list: () => api.get('/concepts').then((r) => r.data),
  get: (id: string) => api.get(`/concepts/${id}`).then((r) => r.data),
  versions: (id: string) => api.get(`/concepts/${id}/versions`).then((r) => r.data),
};

export const patches = {
  list: (status?: string) =>
    api.get('/patches', { params: { status } }).then((r) => r.data),
  get: (id: string) => api.get(`/patches/${id}`).then((r) => r.data),
  approve: (id: string) => api.post(`/patches/${id}:approve`).then((r) => r.data),
  reject: (id: string) => api.post(`/patches/${id}:reject`).then((r) => r.data),
};

export const dream = {
  start: (strategies?: string[], maxCycles = 5) =>
    api
      .post('/dream-sessions:start', { strategies, max_cycles: maxCycles })
      .then((r) => r.data),
  get: (id: string) => api.get(`/dream-sessions/${id}`).then((r) => r.data),
  proposals: (id: string) => api.get(`/dream-sessions/${id}/proposals`).then((r) => r.data),
};

export const jobs = {
  list: (status?: string) => api.get('/jobs', { params: { status } }).then((r) => r.data),
  get: (id: string) => api.get(`/jobs/${id}`).then((r) => r.data),
};

export default api;
