// api/client.ts — Axios API client
// API key is sent in header to backend — never the Anthropic key

import axios, { AxiosError } from 'axios';
import type { GroundingInput, PipelineRequest, PipelineResponse, ModelConfig } from '../types';

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const APP_API_KEY = import.meta.env.VITE_APP_API_KEY || 'dev-api-key';

const api = axios.create({
  baseURL: BASE_URL,
  headers: {
    'Content-Type': 'application/json',
    'X-API-Key': APP_API_KEY,
  },
  timeout: 180_000, // 3 min for full pipeline
});

// Response interceptor for unified error handling
api.interceptors.response.use(
  (res) => res,
  (error: AxiosError) => {
    const detail = (error.response?.data as Record<string, string>)?.detail;
    const message = detail || error.message || 'Unknown error';
    return Promise.reject(new Error(message));
  }
);

export const apiClient = {
  health: () =>
    api.get<{ status: string; version: string }>('/api/health'),

  listModels: () =>
    api.get<{ models: ModelConfig[] }>('/api/models'),

  validateGrounding: (grounding: GroundingInput, model: string) =>
    api.post('/api/grounding/validate', { grounding, model }),

  runPipeline: (request: PipelineRequest) =>
    api.post<PipelineResponse>('/api/pipeline/run', request),
};
