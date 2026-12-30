"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Crosshair,
  Info,
  Loader2,
  MapPin,
  Trash2,
  Upload,
} from "lucide-react";
import { DEMO_VILLAGES } from "@/lib/demo-roads";
import {
  REPORT_CATEGORY_META,
  REPORT_SEVERITY_META,
  type CitizenReport,
  type ReportAttachment,
  type ReportCategory,
  type ReportCoordinates,
  type ReportSeverity,
} from "@/lib/mock-reports";
import { createClientId } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface SubmitReportFormProps {
  onSubmitReport: (report: CitizenReport, files?: File[]) => void | Promise<void>;
  onViewReport: (reportId: string) => void;
}

const MAX_PHOTOS = 3;
const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
const CATEGORIES = Object.keys(REPORT_CATEGORY_META) as ReportCategory[];
const SEVERITIES: ReportSeverity[] = ["low", "medium", "high", "critical"];

type FormErrors = Partial<
  Record<"roadCode" | "description" | "coordinates" | "photos", string>
>;

export function SubmitReportForm({
  onSubmitReport,
  onViewReport,
}: SubmitReportFormProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const objectUrlsRef = useRef<string[]>([]);

  const [category, setCategory] = useState<ReportCategory>("waterlogging");
  const [severity, setSeverity] = useState<ReportSeverity>("high");
  const [villageId, setVillageId] = useState<string>(DEMO_VILLAGES[0].id);
  const [roadCode, setRoadCode] = useState<string>(DEMO_VILLAGES[0].roads[0]?.code ?? "");
  const [landmark, setLandmark] = useState<string>("");
  const [description, setDescription] = useState<string>("");

  // GPS / manual location state
  const [gpsStatus, setGpsStatus] = useState<"idle" | "loading" | "acquired" | "error">("idle");
  const [gpsMessage, setGpsMessage] = useState<string>("");
  const [manualMode, setManualMode] = useState<boolean>(false);
  const [latInput, setLatInput] = useState<string>("");
  const [lngInput, setLngInput] = useState<string>("");
  const [coordSource, setCoordSource] = useState<"gps" | "manual">("manual");

  // Attachments & form state
  const [attachments, setAttachments] = useState<ReportAttachment[]>([]);
  const [rawFilesById, setRawFilesById] = useState<Record<string, File>>({});
  const [errors, setErrors] = useState<FormErrors>({});
  const [submittedReport, setSubmittedReport] = useState<CitizenReport | null>(null);

  const selectedVillage = useMemo(
    () => DEMO_VILLAGES.find((v) => v.id === villageId) ?? DEMO_VILLAGES[0],
    [villageId],
  );

  // Revoke any unsubmitted object URLs on unmount to avoid memory leaks
  useEffect(() => {
    const urls = objectUrlsRef.current;
    return () => {
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, []);

  const handleVillageChange = (nextId: string) => {
    const next = DEMO_VILLAGES.find((v) => v.id === nextId);
    if (!next) return;
    setVillageId(next.id);
    setRoadCode(next.roads[0]?.code ?? "");
    setErrors((prev) => ({ ...prev, roadCode: undefined }));
  };

  const handleCaptureGps = () => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGpsStatus("error");
      setGpsMessage("Browser GPS is unavailable. Enter latitude and longitude manually below.");
      setManualMode(true);
      return;
    }

    setGpsStatus("loading");
    setGpsMessage("Requesting device location (local browser API only)...");

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLatInput(position.coords.latitude.toFixed(5));
        setLngInput(position.coords.longitude.toFixed(5));
        setCoordSource("gps");
        setGpsStatus("acquired");
        setGpsMessage(
          `Captured locally (±${Math.round(position.coords.accuracy)} m). Not sent to any server.`,
        );
        setErrors((prev) => ({ ...prev, coordinates: undefined }));
      },
      (err) => {
        setGpsStatus("error");
        setGpsMessage(
          err.code === err.PERMISSION_DENIED
            ? "Location permission denied. Use manual coordinates or leave blank."
            : "Could not acquire GPS signal. Use manual coordinates instead.",
        );
        setManualMode(true);
      },
      { enableHighAccuracy: false, timeout: 8000 },
    );
  };

  const handleFilesSelected = (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files ?? []);
    if (files.length === 0) return;

    if (attachments.length + files.length > MAX_PHOTOS) {
      setErrors((prev) => ({
        ...prev,
        photos: `You can attach up to ${MAX_PHOTOS} photos per report.`,
      }));
      event.target.value = "";
      return;
    }

    const nextItems: ReportAttachment[] = [];
    const nextFileMap: Record<string, File> = {};
    for (const file of files) {
      if (!file.type.startsWith("image/")) {
        setErrors((prev) => ({
          ...prev,
          photos: "Only image files (JPG, PNG, WebP) are supported.",
        }));
        event.target.value = "";
        return;
      }
      if (file.size > MAX_PHOTO_BYTES) {
        setErrors((prev) => ({
          ...prev,
          photos: `"${file.name}" exceeds the 5 MB demo limit.`,
        }));
        event.target.value = "";
        return;
      }
      const id = createClientId("img");
      const previewUrl = URL.createObjectURL(file);
      objectUrlsRef.current.push(previewUrl);
      nextFileMap[id] = file;
      nextItems.push({
        id,
        name: file.name,
        previewUrl,
        sizeLabel: `${Math.max(1, Math.round(file.size / 1024))} KB`,
      });
    }

    setAttachments((prev) => [...prev, ...nextItems]);
    setRawFilesById((prev) => ({ ...prev, ...nextFileMap }));
    setErrors((prev) => ({ ...prev, photos: undefined }));
    event.target.value = "";
  };

  const handleRemoveAttachment = (id: string) => {
    setAttachments((prev) => prev.filter((item) => item.id !== id));
    setRawFilesById((prev) => {
      const next = { ...prev };
      delete next[id];
      return next;
    });
  };

  const validate = (): { ok: boolean; coords: ReportCoordinates | null } => {
    const nextErrors: FormErrors = {};

    if (!roadCode) {
      nextErrors.roadCode = "Please select an affected road segment.";
    }

    const trimmedDesc = description.trim();
    if (trimmedDesc.length < 15) {
      nextErrors.description = "Please provide at least 15 characters describing the road issue.";
    }

    let coords: ReportCoordinates | null = null;
    const hasLat = latInput.trim() !== "";
    const hasLng = lngInput.trim() !== "";

    if (hasLat || hasLng) {
      const lat = Number(latInput);
      const lng = Number(lngInput);
      if (
        !hasLat ||
        !hasLng ||
        Number.isNaN(lat) ||
        Number.isNaN(lng) ||
        lat < -90 ||
        lat > 90 ||
        lng < -180 ||
        lng > 180
      ) {
        nextErrors.coordinates = "Enter valid latitude (-90 to 90) and longitude (-180 to 180).";
      } else {
        coords = { lat, lng, source: coordSource };
      }
    }

    setErrors(nextErrors);
    return { ok: Object.keys(nextErrors).length === 0, coords };
  };

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    const { ok, coords } = validate();
    if (!ok) return;

    const road = selectedVillage.roads.find((r) => r.code === roadCode);
    const nowIso = new Date().toISOString();
    const numericSuffix = Math.floor(1050 + Math.random() * 8900);

    const newReport: CitizenReport = {
      id: `GR-RPT-${numericSuffix}`,
      villageId: selectedVillage.id,
      villageName: selectedVillage.name,
      roadCode,
      roadName: road?.name ?? roadCode,
      landmark: landmark.trim(),
      category,
      severity,
      status: "pending",
      description: description.trim(),
      submittedAt: nowIso,
      updatedAt: nowIso,
      submittedBy: "You (Demo Citizen)",
      coordinates: coords,
      attachments: [...attachments],
      timeline: [
        {
          id: createClientId("tl"),
          label: "Report Submitted (Local Mock)",
          timestamp: nowIso,
          detail: coords
            ? `Stored locally with ${coords.source.toUpperCase()} coordinates.`
            : "Stored locally without GPS coordinates.",
          state: "completed",
        },
        {
          id: createClientId("tl"),
          label: "Awaiting Review",
          timestamp: nowIso,
          detail: "Queued for verification once backend services are connected.",
          state: "current",
        },
        {
          id: createClientId("tl"),
          label: "Final Verification",
          timestamp: "",
          detail: "Status updates will appear after Panchayat review.",
          state: "upcoming",
        },
      ],
      isMine: true,
      isMock: true,
    };

    const filesToUpload = attachments
      .map((a) => rawFilesById[a.id])
      .filter((f): f is File => Boolean(f));
    onSubmitReport(newReport, filesToUpload);
    setSubmittedReport(newReport);
  };

  const handleResetForm = () => {
    setCategory("waterlogging");
    setSeverity("high");
    setLandmark("");
    setDescription("");
    setLatInput("");
    setLngInput("");
    setGpsStatus("idle");
    setGpsMessage("");
    setAttachments([]);
    setRawFilesById({});
    setErrors({});
    setSubmittedReport(null);
  };

  if (submittedReport) {
    return (
      <Card className="mx-auto max-w-2xl border-emerald-200 bg-[var(--gr-surface)] shadow-[var(--gr-shadow-xs)]">
        <CardContent className="flex flex-col items-center px-6 py-10 text-center">
          <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-[var(--gr-emerald-50)] text-[var(--gr-emerald-600)]">
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <h2 className="font-display text-xl font-bold text-[var(--gr-navy-900)]">
            Report Recorded Locally (Mock)
          </h2>
          <p className="mt-1.5 max-w-md text-sm text-[var(--gr-text-secondary)]">
            Your demo observation has been added to your local session list. No backend API or remote storage was called.
          </p>
          <div className="mt-4 rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)] px-4 py-2 font-mono text-sm font-semibold text-[var(--gr-forest-800)]">
            {submittedReport.id}
          </div>
          <p className="mt-2 text-xs text-[var(--gr-text-muted)]">
            {submittedReport.villageName} · {submittedReport.roadName} ({submittedReport.roadCode})
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-2.5">
            <Button
              variant="emerald"
              size="sm"
              onClick={() => onViewReport(submittedReport.id)}
            >
              View Report Details
            </Button>
            <Button variant="outline" size="sm" onClick={handleResetForm}>
              Submit Another Report
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="mx-auto max-w-4xl space-y-5">
      <div className="flex items-start gap-2.5 rounded-xl border border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)]/75 px-4 py-3 text-xs leading-relaxed text-[var(--gr-warning-fg)]">
        <Info className="mt-0.5 h-4 w-4 shrink-0" />
        <span>
          <strong>Frontend Prototype Notice:</strong> Submissions, GPS captures, and photo previews remain strictly in your local browser session (mock state). Backend integration will follow Member 2&apos;s shared API contracts.
        </span>
      </div>

      <Card className="border-[var(--gr-border)] shadow-[var(--gr-shadow-xs)]">
        <CardHeader className="border-b border-[var(--gr-border)]/80 pb-4">
          <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
            1. Issue Category &amp; Severity
          </CardTitle>
          <CardDescription className="text-xs">
            Classify the observed road condition to support future passability analysis.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5 pt-5">
          {/* Category selector */}
          <div className="space-y-2">
            <span className="text-xs font-semibold text-[var(--gr-navy-900)]">
              Road Issue Category
            </span>
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {CATEGORIES.map((cat) => {
                const active = category === cat;
                const meta = REPORT_CATEGORY_META[cat];
                return (
                  <button
                    key={cat}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setCategory(cat)}
                    className={cn(
                      "rounded-lg border p-3 text-left transition-colors cursor-pointer",
                      active
                        ? "border-[var(--gr-emerald-500)] bg-[var(--gr-emerald-50)]/80 ring-1 ring-inset ring-[var(--gr-emerald-500)]/30"
                        : "border-[var(--gr-border)] bg-[var(--gr-bg)]/45 hover:border-[var(--gr-border-strong)] hover:bg-[var(--gr-surface-hover)]",
                    )}
                  >
                    <p className="text-xs font-semibold text-[var(--gr-navy-900)]">
                      {meta.label}
                    </p>
                    <p className="mt-0.5 text-[11px] leading-snug text-[var(--gr-text-muted)]">
                      {meta.description}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Severity selector */}
          <div className="space-y-2">
            <span className="text-xs font-semibold text-[var(--gr-navy-900)]">
              Observed Severity
            </span>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {SEVERITIES.map((sev) => {
                const active = severity === sev;
                return (
                  <button
                    key={sev}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setSeverity(sev)}
                    className={cn(
                      "h-9 rounded-lg border text-xs font-semibold transition-colors cursor-pointer",
                      active
                        ? sev === "critical"
                          ? "border-[var(--gr-danger-border)] bg-[var(--gr-danger-bg)] text-[var(--gr-danger-fg)]"
                          : sev === "high"
                            ? "border-[var(--gr-warning-border)] bg-[var(--gr-warning-bg)] text-[var(--gr-warning-fg)]"
                            : "border-[var(--gr-emerald-500)] bg-[var(--gr-emerald-50)] text-[var(--gr-forest-800)]"
                        : "border-[var(--gr-border)] bg-white text-[var(--gr-text-secondary)] hover:bg-[var(--gr-surface-hover)]",
                    )}
                  >
                    {REPORT_SEVERITY_META[sev].label}
                  </button>
                );
              })}
            </div>
          </div>
        </CardContent>
      </Card>

      <Card className="border-[var(--gr-border)] shadow-[var(--gr-shadow-xs)]">
        <CardHeader className="border-b border-[var(--gr-border)]/80 pb-4">
          <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
            2. Location &amp; GPS Coordinates
          </CardTitle>
          <CardDescription className="text-xs">
            Select the village and affected road segment. Capture device GPS or enter coordinates manually.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 pt-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="space-y-1.5">
              <span className="text-xs font-semibold text-[var(--gr-navy-900)]">Village</span>
              <select
                value={villageId}
                onChange={(e) => handleVillageChange(e.target.value)}
                className="h-9.5 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs font-medium text-[var(--gr-navy-900)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70"
              >
                {DEMO_VILLAGES.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1.5">
              <span className="text-xs font-semibold text-[var(--gr-navy-900)]">
                Road Segment
              </span>
              <select
                value={roadCode}
                onChange={(e) => {
                  setRoadCode(e.target.value);
                  setErrors((prev) => ({ ...prev, roadCode: undefined }));
                }}
                className="h-9.5 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs font-medium text-[var(--gr-navy-900)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70"
              >
                {selectedVillage.roads.map((road) => (
                  <option key={road.id} value={road.code}>
                    {road.code} — {road.name}
                  </option>
                ))}
              </select>
              {errors.roadCode ? (
                <p className="text-[11px] font-medium text-[var(--gr-danger-fg)]">
                  {errors.roadCode}
                </p>
              ) : null}
            </label>
          </div>

          <label className="block space-y-1.5">
            <span className="text-xs font-semibold text-[var(--gr-navy-900)]">
              Nearby Landmark <span className="font-normal text-[var(--gr-text-muted)]">(optional)</span>
            </span>
            <input
              type="text"
              value={landmark}
              onChange={(e) => setLandmark(e.target.value)}
              placeholder="e.g., Near Primary School gate or old culvert"
              className="h-9.5 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 text-xs text-[var(--gr-navy-900)] placeholder:text-[var(--gr-text-muted)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70"
            />
          </label>

          {/* GPS / manual fallback panel */}
          <div className="space-y-3 rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]/60 p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex items-center gap-2 text-xs font-semibold text-[var(--gr-navy-900)]">
                <MapPin className="h-4 w-4 text-[var(--gr-emerald-600)]" />
                GPS Location (Optional)
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleCaptureGps}
                  disabled={gpsStatus === "loading"}
                >
                  {gpsStatus === "loading" ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Crosshair className="h-3.5 w-3.5" />
                  )}
                  Use Device GPS
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setManualMode((m) => !m);
                    setCoordSource("manual");
                  }}
                >
                  {manualMode ? "Hide manual inputs" : "Enter manually"}
                </Button>
              </div>
            </div>

            {gpsMessage ? (
              <p
                className={cn(
                  "text-[11px]",
                  gpsStatus === "acquired"
                    ? "text-[var(--gr-emerald-600)]"
                    : gpsStatus === "error"
                      ? "text-[var(--gr-warning-fg)]"
                      : "text-[var(--gr-text-muted)]",
                )}
              >
                {gpsMessage}
              </p>
            ) : null}

            {manualMode || gpsStatus === "acquired" ? (
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="space-y-1">
                  <span className="text-[11px] font-medium text-[var(--gr-text-secondary)]">
                    Latitude
                  </span>
                  <input
                    type="text"
                    inputMode="decimal"
                    value={latInput}
                    onChange={(e) => {
                      setLatInput(e.target.value);
                      setCoordSource("manual");
                      setErrors((prev) => ({ ...prev, coordinates: undefined }));
                    }}
                    placeholder="21.14800"
                    className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 font-mono text-xs text-[var(--gr-navy-900)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70"
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-[11px] font-medium text-[var(--gr-text-secondary)]">
                    Longitude
                  </span>
                  <input
                    type="text"
                    inputMode="decimal"
                    value={lngInput}
                    onChange={(e) => {
                      setLngInput(e.target.value);
                      setCoordSource("manual");
                      setErrors((prev) => ({ ...prev, coordinates: undefined }));
                    }}
                    placeholder="78.96200"
                    className="h-9 w-full rounded-lg border border-[var(--gr-border-strong)] bg-white px-3 font-mono text-xs text-[var(--gr-navy-900)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70"
                  />
                </label>
              </div>
            ) : null}

            {errors.coordinates ? (
              <p className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[var(--gr-danger-fg)]">
                <AlertCircle className="h-3.5 w-3.5" />
                {errors.coordinates}
              </p>
            ) : null}
          </div>
        </CardContent>
      </Card>

      <Card className="border-[var(--gr-border)] shadow-[var(--gr-shadow-xs)]">
        <CardHeader className="border-b border-[var(--gr-border)]/80 pb-4">
          <CardTitle className="text-[16px] text-[var(--gr-navy-900)]">
            3. Description &amp; Photos
          </CardTitle>
          <CardDescription className="text-xs">
            Describe the obstruction or surface condition clearly. Photos are previewed locally only.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 pt-5">
          <label className="block space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-[var(--gr-navy-900)]">
                Condition Description
              </span>
              <span className="font-mono text-[11px] text-[var(--gr-text-muted)]">
                {description.trim().length} / 15 min
              </span>
            </div>
            <textarea
              rows={4}
              value={description}
              onChange={(e) => {
                setDescription(e.target.value);
                if (errors.description && e.target.value.trim().length >= 15) {
                  setErrors((prev) => ({ ...prev, description: undefined }));
                }
              }}
              placeholder="Example: Standing water roughly 1 ft deep near the culvert turn; ambulance cannot pass safely."
              className="w-full rounded-lg border border-[var(--gr-border-strong)] bg-white p-3 text-xs leading-relaxed text-[var(--gr-navy-900)] placeholder:text-[var(--gr-text-muted)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--gr-focus-ring)]/70"
            />
            {errors.description ? (
              <p className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[var(--gr-danger-fg)]">
                <AlertCircle className="h-3.5 w-3.5" />
                {errors.description}
              </p>
            ) : null}
          </label>

          {/* Photo upload */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-[var(--gr-navy-900)]">
                Road Photographs <span className="font-normal text-[var(--gr-text-muted)]">(optional, max {MAX_PHOTOS})</span>
              </span>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                multiple
                className="sr-only"
                onChange={handleFilesSelected}
              />
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={attachments.length >= MAX_PHOTOS}
                onClick={() => fileInputRef.current?.click()}
              >
                <Upload className="h-3.5 w-3.5" />
                Add Photo
              </Button>
            </div>

            {errors.photos ? (
              <p className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[var(--gr-danger-fg)]">
                <AlertCircle className="h-3.5 w-3.5" />
                {errors.photos}
              </p>
            ) : null}

            {attachments.length > 0 ? (
              <div className="grid gap-3 sm:grid-cols-3">
                {attachments.map((file) => (
                  <div
                    key={file.id}
                    className="group relative overflow-hidden rounded-lg border border-[var(--gr-border)] bg-[var(--gr-bg)]"
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={file.previewUrl}
                      alt={file.name}
                      className="h-28 w-full object-cover"
                    />
                    <div className="flex items-center justify-between gap-2 px-2.5 py-2">
                      <div className="min-w-0">
                        <p className="truncate text-[11px] font-medium text-[var(--gr-navy-900)]">
                          {file.name}
                        </p>
                        <p className="font-mono text-[10px] text-[var(--gr-text-muted)]">
                          {file.sizeLabel}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleRemoveAttachment(file.id)}
                        aria-label={`Remove ${file.name}`}
                        className="rounded-md p-1.5 text-[var(--gr-text-muted)] transition-colors hover:bg-[var(--gr-danger-bg)] hover:text-[var(--gr-danger-fg)] cursor-pointer"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="flex w-full flex-col items-center justify-center rounded-lg border border-dashed border-[var(--gr-border-strong)] bg-[var(--gr-bg)]/45 px-4 py-6 text-center transition-colors hover:bg-[var(--gr-surface-hover)] cursor-pointer"
              >
                <Upload className="mb-2 h-5 w-5 text-[var(--gr-forest-700)]" />
                <p className="text-xs font-semibold text-[var(--gr-navy-900)]">
                  Click to select road photos
                </p>
                <p className="mt-0.5 text-[11px] text-[var(--gr-text-muted)]">
                  JPG, PNG, or WebP up to 5 MB each (local preview only)
                </p>
              </button>
            )}
          </div>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-end gap-2.5">
        <Button type="button" variant="outline" size="md" onClick={handleResetForm}>
          Clear Form
        </Button>
        <Button type="submit" variant="emerald" size="md">
          Submit Demo Report
        </Button>
      </div>
    </form>
  );
}
