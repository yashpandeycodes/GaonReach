import axios, { AxiosError, type AxiosInstance, type AxiosResponse } from "axios";
import type { ApiErrorShape } from "@/lib/types";

const DEFAULT_BASE_URL = "http://localhost:8000/api/v1";
const DEFAULT_TIMEOUT_MS = 15000;

const parsedTimeout = Number(process.env.NEXT_PUBLIC_API_TIMEOUT_MS);

export const API_CONFIG = {
  baseURL: process.env.NEXT_PUBLIC_API_BASE_URL || DEFAULT_BASE_URL,
  timeout: Number.isFinite(parsedTimeout) && parsedTimeout > 0 ? parsedTimeout : DEFAULT_TIMEOUT_MS,
  environment: process.env.NEXT_PUBLIC_APP_ENV || "development",
  useMockData: process.env.NEXT_PUBLIC_USE_MOCK_DATA !== "false",
} as const;

/**
 * Checks whether the frontend should operate against mock data.
 */
export function isMockMode(): boolean {
  return API_CONFIG.useMockData;
}

/**
 * Normalizes Axios and unknown runtime errors into a consistent frontend shape.
 */
export function normalizeApiError(error: unknown): ApiErrorShape {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ detail?: string; message?: string }>;
    const responseMessage =
      axiosError.response?.data?.detail || axiosError.response?.data?.message;

    return {
      message: responseMessage || axiosError.message || "Network request failed.",
      status: axiosError.response?.status,
      code: axiosError.code,
      details: axiosError.response?.data,
    };
  }

  if (error instanceof Error) {
    return {
      message: error.message,
    };
  }

  return {
    message: "An unexpected error occurred.",
  };
}

/**
 * Central Axios client for GaonReach.
 * Endpoint definitions will be added once shared API contracts are finalized by Member 2.
 */
export const apiClient: AxiosInstance = axios.create({
  baseURL: API_CONFIG.baseURL,
  timeout: API_CONFIG.timeout,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

apiClient.interceptors.request.use(
  (config) => {
    // Future integration point for auth token injection (e.g., Supabase session)
    return config;
  },
  (error: unknown) => Promise.reject(normalizeApiError(error)),
);

apiClient.interceptors.response.use(
  (response: AxiosResponse) => response,
  (error: unknown) => Promise.reject(normalizeApiError(error)),
);
