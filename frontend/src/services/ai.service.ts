import type { ApiSuccessEnvelope } from "@/lib/contracts/types";
import { API_CONFIG, apiClient, isMockMode, unwrapEnvelope } from "@/services/api-client";

export interface VisionAnalyzePayload {
  village_id: string;
  segment_id?: string | null;
  report_id?: string | null;
  media_id?: string | null;
}

export interface VisionAnalysisResponseData {
  analysis_id: string;
  detected_condition: string;
  severity: string;
  description: string;
  confidence: number | null;
  provenance: "ai_inferred";
  verification_status: "unverified" | "pending_review";
  requires_human_verification: true;
  limitations: string[];
  analyzed_at: string;
}

export interface VoiceAnalyzePayload {
  village_id: string;
  report_id?: string | null;
  media_id?: string | null;
  language_hint?: string | null;
}

export interface VoiceAnalysisResponseData {
  analysis_id: string;
  transcript: string | null;
  language: string;
  extracted_landmark: string | null;
  extracted_landmark_id: string | null;
  extracted_issue: string;
  reported_vehicle_restriction: string | null;
  time_reference: string | null;
  confidence: number | null;
  provenance: "ai_inferred";
  requires_human_verification: true;
  extraction_limitations: string[];
  analyzed_at: string;
}

export interface PassabilityEstimatePayload {
  village_id: string;
  segment_id: string;
  vehicle: "ambulance" | "car" | "two_wheeler" | "fire_truck";
}

export interface LiveVisionUploadResult {
  status: string;
  detected_conditions: string[];
  severity: string;
  confidence: number | null;
  explanation: string | null;
  warnings: string[];
  uncertainty_level: string;
  model_name: string | null;
  errors: string[];
  photo_filename?: string;
  photo_url?: string;
  photo_mime?: string;
  photo_size_bytes?: number;
}

export interface LiveSpeechUploadResult {
  status: string;
  transcript: string;
  language: string;
  confidence: number | null;
  extracted_conditions: string[];
  landmark: string | null;
  severity: string;
  warnings: string[];
  errors: string[];
}

/**
 * Unified live multipart upload for road photograph analysis (POST /api/v1/live-ai/analyze-image).
 */
export async function analyzeUploadedRoadPhoto(file: File): Promise<LiveVisionUploadResult> {
  const baseUrl = API_CONFIG.baseURL.replace(/\/$/, "");
  const fd = new FormData();
  fd.append("file", file);
  const resp = await fetch(`${baseUrl}/live-ai/analyze-image`, {
    method: "POST",
    body: fd,
  });
  if (!resp.ok) {
    const txt = await resp.text();
    throw new Error(`Vision API failed (HTTP ${resp.status}): ${txt}`);
  }
  const json = await resp.json();
  return json.data as LiveVisionUploadResult;
}

/**
 * Unified live multipart upload for voice report transcription & extraction (POST /api/v1/live-ai/transcribe-audio).
 */
export async function transcribeUploadedVoiceReport(file: File): Promise<LiveSpeechUploadResult> {
  const baseUrl = API_CONFIG.baseURL.replace(/\/$/, "");
  const fd = new FormData();
  fd.append("file", file);
  const resp = await fetch(`${baseUrl}/live-ai/transcribe-audio`, {
    method: "POST",
    body: fd,
  });
  if (!resp.ok) {
    const txt = await resp.text();
    throw new Error(`Speech API failed (HTTP ${resp.status}): ${txt}`);
  }
  const json = await resp.json();
  return json.data as LiveSpeechUploadResult;
}

/**
 * Calls POST /api/v1/ai/vision using an authorized report_id or media_id.
 */
export async function analyzeRoadImage(
  payload: VisionAnalyzePayload,
): Promise<VisionAnalysisResponseData> {
  if (isMockMode()) {
    return {
      analysis_id: `mock-vision-${Date.now()}`,
      detected_condition: "waterlogging",
      severity: "moderate",
      description: "Mock mode placeholder — disable NEXT_PUBLIC_USE_MOCK_DATA for live AI.",
      confidence: null,
      provenance: "ai_inferred",
      verification_status: "pending_review",
      requires_human_verification: true,
      limitations: ["Mock mode active; no real image analysis was performed."],
      analyzed_at: new Date().toISOString(),
    };
  }

  const resp = await apiClient.post<ApiSuccessEnvelope<VisionAnalysisResponseData>>(
    "/ai/vision",
    payload,
  );
  return unwrapEnvelope(resp);
}

/**
 * Calls POST /api/v1/ai/voice using an authorized report_id or media_id.
 */
export async function analyzeVoiceReport(
  payload: VoiceAnalyzePayload,
): Promise<VoiceAnalysisResponseData> {
  if (isMockMode()) {
    return {
      analysis_id: `mock-voice-${Date.now()}`,
      transcript: null,
      language: payload.language_hint ?? "unknown",
      extracted_landmark: null,
      extracted_landmark_id: null,
      extracted_issue: "unknown",
      reported_vehicle_restriction: null,
      time_reference: null,
      confidence: null,
      provenance: "ai_inferred",
      requires_human_verification: true,
      extraction_limitations: ["Mock mode active; no real audio transcription was performed."],
      analyzed_at: new Date().toISOString(),
    };
  }

  const resp = await apiClient.post<ApiSuccessEnvelope<VoiceAnalysisResponseData>>(
    "/ai/voice",
    payload,
  );
  return unwrapEnvelope(resp);
}

/**
 * Calls POST /api/v1/ai/passability for a single segment and vehicle type.
 */
export async function estimateSegmentPassability(
  payload: PassabilityEstimatePayload,
): Promise<Record<string, unknown>> {
  if (isMockMode()) {
    return {
      segment_id: payload.segment_id,
      vehicle: payload.vehicle,
      suitability: "unknown",
      provenance: "ai_inferred",
      disclaimer: "Mock mode active; live passability requires backend API.",
    };
  }

  const resp = await apiClient.post<ApiSuccessEnvelope<Record<string, unknown>>>(
    "/ai/passability",
    payload,
  );
  return unwrapEnvelope(resp);
}
