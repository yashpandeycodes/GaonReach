import axios, { AxiosError, type AxiosInstance, type AxiosResponse } from "axios";
import type { ApiErrorEnvelope, ApiSuccessEnvelope } from "@/lib/contracts/types";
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

function isCanonicalErrorEnvelope(data: unknown): data is ApiErrorEnvelope {
  if (!data || typeof data !== "object") return false;
  const candidate = data as Partial<ApiErrorEnvelope>;
  return Boolean(
    candidate.error &&
      typeof candidate.error === "object" &&
      typeof candidate.error.message === "string",
  );
}

/**
 * Unwraps the canonical `{ data, meta }` success envelope from backend responses.
 */
export function unwrapEnvelope<T>(
  response: AxiosResponse<ApiSuccessEnvelope<T>>,
): T {
  const payload = response.data;
  if (payload && typeof payload === "object" && "data" in payload) {
    return payload.data;
  }
  throw {
    message: "Malformed API response: missing canonical data envelope.",
    status: response.status,
    code: "MALFORMED_ENVELOPE",
    details: payload,
  } satisfies ApiErrorShape;
}

/**
 * Normalizes canonical `{ error: { code, message, details }, meta }`,
 * legacy FastAPI `{ detail }`, Axios, and unknown runtime errors.
 */
export function normalizeApiError(error: unknown): ApiErrorShape {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<unknown>;
    const rawData = axiosError.response?.data;

    if (isCanonicalErrorEnvelope(rawData)) {
      return {
        message: rawData.error.message,
        code: rawData.error.code,
        status: axiosError.response?.status,
        details: rawData.error.details ?? rawData.meta,
      };
    }

    const legacy = rawData as { detail?: string; message?: string } | undefined;
    const responseMessage = legacy?.detail || legacy?.message;

    return {
      message: responseMessage || axiosError.message || "Network request failed.",
      status: axiosError.response?.status,
      code: axiosError.code,
      details: rawData,
    };
  }

  if (
    error &&
    typeof error === "object" &&
    "message" in error &&
    typeof (error as { message: unknown }).message === "string"
  ) {
    const shaped = error as ApiErrorShape;
    return {
      message: shaped.message,
      status: shaped.status,
      code: shaped.code,
      details: shaped.details,
    };
  }

  return {
    message: "An unexpected error occurred.",
  };
}

/**
 * Central Axios client for GaonReach.
 */
export const apiClient: AxiosInstance = axios.create({
  baseURL: API_CONFIG.baseURL,
  timeout: API_CONFIG.timeout,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

export type AuthTokenProvider = () => string | null | Promise<string | null>;

let authTokenProvider: AuthTokenProvider | null = null;

/**
 * Registers an async or sync provider returning the active Supabase access token.
 * Passing `null` clears the provider (e.g., on sign-out).
 */
export function setAuthTokenProvider(provider: AuthTokenProvider | null): void {
  authTokenProvider = provider;
}

apiClient.interceptors.request.use(
  async (config) => {
    if (authTokenProvider) {
      const token = await authTokenProvider();
      if (token) {
        config.headers = config.headers ?? {};
        config.headers.Authorization = `Bearer ${token}`;
      }
    }
    return config;
  },
  (error: unknown) => Promise.reject(normalizeApiError(error)),
);

apiClient.interceptors.response.use(
  (response: AxiosResponse) => response,
  (error: unknown) => Promise.reject(normalizeApiError(error)),
);
