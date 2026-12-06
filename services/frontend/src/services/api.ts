import axios from 'axios';
import type { InternalAxiosRequestConfig, AxiosError } from 'axios';
import { fieldViewport, loginPath, passwordPath } from '../config/fieldView';

// Criar instância do axios com configuração base
const api = axios.create({
  // Default to same-origin to avoid hardcoding host ports and to work behind Nginx/Vite proxies.
  baseURL: import.meta.env.VITE_API_URL || '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Interceptor de Request - Adicionar token JWT
api.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = localStorage.getItem('@Saira:token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error: AxiosError) => {
    return Promise.reject(error);
  }
);

// Interceptor de Response - Tratar erro 401
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401 && !error.config?.url?.includes('/auth/login')) {
      // Limpar token e redirecionar para login
      localStorage.removeItem('@Saira:token');
      localStorage.removeItem('@Saira:user');
      const { pathname, search } = window.location;
      const resumeInField = fieldViewport() && (pathname === '/detections' || pathname === '/cameras');
      window.location.href = resumeInField ? loginPath(pathname + search) : '/login';
    }
    // Senha provisória: o backend só libera /auth/me e a troca de senha.
    const detail = (error.response?.data as any)?.detail;
    if (
      error.response?.status === 403 &&
      detail === 'password_change_required' &&
      window.location.pathname !== '/trocar-senha'
    ) {
      const { pathname, search } = window.location;
      window.location.href = fieldViewport() ? passwordPath(pathname + search) : '/trocar-senha';
    }
    return Promise.reject(error);
  }
);

export default api;
