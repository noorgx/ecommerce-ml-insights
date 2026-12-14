// k6 run loadtest/k6.js   (API on http://localhost:8000, or BASE_URL=...)
import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://localhost:8000';
const RATE = Number(__ENV.RATE || 50);

export const options = {
  scenarios: {
    churn: { executor: 'constant-arrival-rate', rate: RATE, timeUnit: '1s', duration: '60s', preAllocatedVUs: 40, exec: 'churn' },
    sentiment: { executor: 'constant-arrival-rate', rate: RATE, timeUnit: '1s', duration: '60s', preAllocatedVUs: 40, exec: 'sentiment' },
    forecast: { executor: 'constant-arrival-rate', rate: RATE * 2, timeUnit: '1s', duration: '60s', preAllocatedVUs: 20, exec: 'forecast' },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    'http_req_duration{scenario:churn}': ['p(95)<300'],
    'http_req_duration{scenario:sentiment}': ['p(95)<300'],
    'http_req_duration{scenario:forecast}': ['p(95)<100'],
  },
};

function customer(i) {
  return {
    customer_id: `c${i}`, recency_days: 5 + (i % 120), tenure_days: 200 + (i % 300), invoices_365: 1 + (i % 12),
    amount_365: 100 + 37 * (i % 50), invoices_90: i % 4, amount_90: 20 * (i % 7), avg_basket: 80 + (i % 90),
    products_365: 5 + (i % 60), avg_gap_days: 10 + (i % 80), trend_90: (i % 10) / 5, is_uk: i % 2, snapshot_month: 1 + (i % 12),
  };
}

const REVIEWS = ['Produto chegou antes do prazo, muito bom', 'Não recebi o produto até agora', 'Veio quebrado e a loja não responde',
  'Ok, nada demais', 'Excelente qualidade, recomendo', 'Atrasou duas semanas'];
const headers = { 'content-type': 'application/json' };

export function churn() {
  const body = JSON.stringify({ customers: Array.from({ length: 10 }, (_, k) => customer(__ITER * 10 + k)) });
  const r = http.post(`${BASE}/v1/churn/score`, body, { headers });
  check(r, { '200': (x) => x.status === 200, '10 scores': (x) => x.json('scores').length === 10 });
}

export function sentiment() {
  const texts = Array.from({ length: 20 }, (_, k) => REVIEWS[(__ITER + k) % REVIEWS.length]);
  const r = http.post(`${BASE}/v1/sentiment`, JSON.stringify({ texts }), { headers });
  check(r, { '200': (x) => x.status === 200 });
}

export function forecast() {
  const r = http.get(`${BASE}/v1/forecast`);
  check(r, { '200': (x) => x.status === 200 });
}
