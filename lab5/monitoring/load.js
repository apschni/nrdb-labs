import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    baseline: { executor: 'constant-arrival-rate', rate: 10, timeUnit: '1s', duration: '30s', preAllocatedVUs: 10 },
    busy: { executor: 'constant-arrival-rate', rate: 100, timeUnit: '1s', startTime: '40s', duration: '1m', preAllocatedVUs: 80 },
    recovery: { executor: 'constant-arrival-rate', rate: 10, timeUnit: '1s', startTime: '1m50s', duration: '30s', preAllocatedVUs: 10 },
  },
  thresholds: {
    checks: ['rate==1'],
    http_req_failed: ['rate==0'],
    http_req_duration: ['p(95)<1000'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const user = 1 + Math.floor(Math.random() * 200);
  if (Math.random() < 0.2) {
    const movie = 1 + Math.floor(Math.random() * 80);
    const response = http.put(`http://app:8000/users/${user}/likes/${movie}`, null, { tags: { name: 'like' } });
    check(response, { 'like saved': r => r.status === 200 && r.json('movie_id') === movie });
  } else {
    const response = http.get(`http://app:8000/users/${user}/recommendations`, { tags: { name: 'recommendations' } });
    check(response, { 'recommendations returned': r => r.status === 200 && r.json('user_id') === user && Array.isArray(r.json('recommendations')) });
  }
}
