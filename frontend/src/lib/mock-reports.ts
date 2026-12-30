/**
 * Illustrative MOCK data for the Citizen Reports module.
 * All reports, timestamps, attachments, and review notes are synthetic local data.
 * No backend API endpoints are called or invented here.
 */

export type ReportCategory =
  | "waterlogging"
  | "pothole"
  | "obstruction"
  | "muddy"
  | "damage"
  | "narrow";

export type ReportSeverity = "low" | "medium" | "high" | "critical";

export type ReportStatus = "pending" | "verified" | "rejected";

export interface ReportCoordinates {
  lat: number;
  lng: number;
  source: "gps" | "manual";
}

export interface ReportAttachment {
  id: string;
  name: string;
  previewUrl: string;
  sizeLabel: string;
}

export interface ReportTimelineStep {
  id: string;
  label: string;
  timestamp: string;
  detail: string;
  state: "completed" | "current" | "rejected" | "upcoming";
}

export interface CitizenReport {
  id: string;
  villageId: string;
  villageName: string;
  roadCode: string;
  roadName: string;
  landmark: string;
  category: ReportCategory;
  severity: ReportSeverity;
  status: ReportStatus;
  description: string;
  submittedAt: string;
  updatedAt: string;
  submittedBy: string;
  coordinates: ReportCoordinates | null;
  attachments: ReportAttachment[];
  reviewNote?: string;
  timeline: ReportTimelineStep[];
  isMine: boolean;
  isMock: true;
}

export const REPORT_CATEGORY_META: Record<
  ReportCategory,
  { label: string; description: string }
> = {
  waterlogging: {
    label: "Waterlogging",
    description: "Standing water or flooded stretch affecting passage.",
  },
  pothole: {
    label: "Potholes",
    description: "Deep potholes or uneven road depressions.",
  },
  obstruction: {
    label: "Obstruction",
    description: "Fallen tree, debris, construction, or blocked lane.",
  },
  muddy: {
    label: "Muddy Surface",
    description: "Slippery unpaved track after rain or seepage.",
  },
  damage: {
    label: "Road Damage",
    description: "Broken concrete edge, culvert crack, or subsidence.",
  },
  narrow: {
    label: "Narrow Clearance",
    description: "Encroachment or turn too tight for emergency vehicles.",
  },
};

export const REPORT_SEVERITY_META: Record<
  ReportSeverity,
  { label: string; rank: number; badgeVariant: "muted" | "info" | "warning" | "danger" }
> = {
  low: { label: "Low", rank: 1, badgeVariant: "muted" },
  medium: { label: "Medium", rank: 2, badgeVariant: "info" },
  high: { label: "High", rank: 3, badgeVariant: "warning" },
  critical: { label: "Critical", rank: 4, badgeVariant: "danger" },
};

export const REPORT_STATUS_META: Record<
  ReportStatus,
  { label: string; badgeVariant: "warning" | "emerald" | "danger" }
> = {
  pending: { label: "Pending Review", badgeVariant: "warning" },
  verified: { label: "Verified", badgeVariant: "emerald" },
  rejected: { label: "Rejected", badgeVariant: "danger" },
};

export const INITIAL_MOCK_REPORTS: CitizenReport[] = [
  {
    id: "GR-RPT-1042",
    villageId: "V-001",
    villageName: "Anandapur Demo Village",
    roadCode: "R-027",
    roadName: "Pond-Side Road",
    landmark: "Near Village Pond (L-002)",
    category: "waterlogging",
    severity: "critical",
    status: "verified",
    description:
      "Heavy overnight rain caused ankle-to-knee waterlogging across Pond-Side Road. Four-wheelers and ambulances are unable to pass safely.",
    submittedAt: "2026-12-28T07:45:00Z",
    updatedAt: "2026-12-28T11:20:00Z",
    submittedBy: "You (Demo Citizen)",
    coordinates: { lat: 20.2913, lng: 85.8255, source: "gps" },
    attachments: [],
    reviewNote: "Confirmed via local field check (demo note). Flagged as critical for ambulance access.",
    timeline: [
      {
        id: "t-1",
        label: "Report Submitted",
        timestamp: "2026-12-28T07:45:00Z",
        detail: "Location, category, and description captured locally.",
        state: "completed",
      },
      {
        id: "t-2",
        label: "Triage & Freshness Check",
        timestamp: "2026-12-28T08:05:00Z",
        detail: "Queued for verification (mock workflow).",
        state: "completed",
      },
      {
        id: "t-3",
        label: "Panchayat Review",
        timestamp: "2026-12-28T10:30:00Z",
        detail: "Reviewed against nearby road observations.",
        state: "completed",
      },
      {
        id: "t-4",
        label: "Verified",
        timestamp: "2026-12-28T11:20:00Z",
        detail: "Marked verified in demo dataset.",
        state: "completed",
      },
    ],
    isMine: true,
    isMock: true,
  },
  {
    id: "GR-RPT-1043",
    villageId: "V-001",
    villageName: "Anandapur Demo Village",
    roadCode: "R-018",
    roadName: "North Cluster Dirt Road",
    landmark: "Near Government School (F-002)",
    category: "muddy",
    severity: "high",
    status: "pending",
    description:
      "Unpaved dirt surface in North Cluster has turned slippery after morning drizzle. Two-wheelers can pass slowly, but vans risk getting stuck.",
    submittedAt: "2026-12-29T09:15:00Z",
    updatedAt: "2026-12-29T09:15:00Z",
    submittedBy: "You (Demo Citizen)",
    coordinates: { lat: 20.2974, lng: 85.8271, source: "gps" },
    attachments: [],
    timeline: [
      {
        id: "t-1",
        label: "Report Submitted",
        timestamp: "2026-12-29T09:15:00Z",
        detail: "Submitted by resident reporter (demo).",
        state: "completed",
      },
      {
        id: "t-2",
        label: "Awaiting Review",
        timestamp: "2026-12-29T09:15:00Z",
        detail: "Pending Panchayat administrator verification.",
        state: "current",
      },
      {
        id: "t-3",
        label: "Final Verification",
        timestamp: "",
        detail: "Status updates appear here after review.",
        state: "upcoming",
      },
    ],
    isMine: true,
    isMock: true,
  },
  {
    id: "GR-RPT-1044",
    villageId: "V-001",
    villageName: "Anandapur Demo Village",
    roadCode: "R-035",
    roadName: "South Restricted Final Lane",
    landmark: "Near Banyan Tree Junction (L-001)",
    category: "narrow",
    severity: "high",
    status: "verified",
    description:
      "Damaged earthen edges narrowed clearance to roughly 1.9 meters, below standard ambulance clearance.",
    submittedAt: "2026-12-27T14:20:00Z",
    updatedAt: "2026-12-27T18:00:00Z",
    submittedBy: "S. Verma (Demo)",
    coordinates: { lat: 20.2902, lng: 85.8224, source: "manual" },
    attachments: [],
    reviewNote: "Verified width bottleneck; maintenance reminder logged (demo).",
    timeline: [
      {
        id: "t-1",
        label: "Report Submitted",
        timestamp: "2026-12-27T14:20:00Z",
        detail: "Manual coordinates attached.",
        state: "completed",
      },
      {
        id: "t-2",
        label: "Verified",
        timestamp: "2026-12-27T18:00:00Z",
        detail: "Confirmed bottleneck in demo dataset.",
        state: "completed",
      },
    ],
    isMine: false,
    isMock: true,
  },
  {
    id: "GR-RPT-1045",
    villageId: "devpur-demo",
    villageName: "Devpur Valley Cluster",
    roadCode: "DVP-03",
    roadName: "Stream Causeway",
    landmark: "Lower Stream Crossing",
    category: "damage",
    severity: "critical",
    status: "pending",
    description:
      "Edge barrier stone cracked along the causeway drop-off after overflow. Urgent caution advised for night travel.",
    submittedAt: "2026-12-29T16:10:00Z",
    updatedAt: "2026-12-29T16:10:00Z",
    submittedBy: "R. Yadav (Demo)",
    coordinates: { lat: 21.182, lng: 79.031, source: "gps" },
    attachments: [],
    timeline: [
      {
        id: "t-1",
        label: "Report Submitted",
        timestamp: "2026-12-29T16:10:00Z",
        detail: "Submitted with GPS location (demo).",
        state: "completed",
      },
      {
        id: "t-2",
        label: "Awaiting Review",
        timestamp: "2026-12-29T16:10:00Z",
        detail: "Queued for verification (mock workflow).",
        state: "current",
      },
      {
        id: "t-3",
        label: "Final Verification",
        timestamp: "",
        detail: "Pending reviewer action.",
        state: "upcoming",
      },
    ],
    isMine: false,
    isMock: true,
  },
  {
    id: "GR-RPT-1046",
    villageId: "V-001",
    villageName: "Anandapur Demo Village",
    roadCode: "R-044",
    roadName: "East Cluster Loop South",
    landmark: "Near East Canal Approach",
    category: "obstruction",
    severity: "medium",
    status: "rejected",
    description:
      "Temporary tractor parking reported blocking the eastern loop turn.",
    submittedAt: "2026-12-25T11:05:00Z",
    updatedAt: "2026-12-25T15:40:00Z",
    submittedBy: "You (Demo Citizen)",
    coordinates: { lat: 20.2932, lng: 85.8304, source: "manual" },
    attachments: [],
    reviewNote: "Duplicate / cleared shortly after report (demo review note).",
    timeline: [
      {
        id: "t-1",
        label: "Report Submitted",
        timestamp: "2026-12-25T11:05:00Z",
        detail: "Submitted by resident reporter (demo).",
        state: "completed",
      },
      {
        id: "t-2",
        label: "Panchayat Review",
        timestamp: "2026-12-25T14:15:00Z",
        detail: "Checked for active obstruction.",
        state: "completed",
      },
      {
        id: "t-3",
        label: "Rejected",
        timestamp: "2026-12-25T15:40:00Z",
        detail: "Marked cleared / duplicate in demo dataset.",
        state: "rejected",
      },
    ],
    isMine: true,
    isMock: true,
  },
  {
    id: "GR-RPT-1047",
    villageId: "devpur-demo",
    villageName: "Devpur Valley Cluster",
    roadCode: "DVP-02",
    roadName: "School Slope Track",
    landmark: "Mid-Hill Bend",
    category: "pothole",
    severity: "medium",
    status: "verified",
    description:
      "Multiple shallow potholes along the loose gravel bend slowing light cars during ascent.",
    submittedAt: "2026-12-26T08:30:00Z",
    updatedAt: "2026-12-26T13:10:00Z",
    submittedBy: "A. Kumari (Demo)",
    coordinates: { lat: 21.189, lng: 79.024, source: "gps" },
    attachments: [],
    reviewNote: "Logged for routine gravel patching (demo note).",
    timeline: [
      {
        id: "t-1",
        label: "Report Submitted",
        timestamp: "2026-12-26T08:30:00Z",
        detail: "GPS coordinates recorded.",
        state: "completed",
      },
      {
        id: "t-2",
        label: "Verified",
        timestamp: "2026-12-26T13:10:00Z",
        detail: "Confirmed surface wear in demo dataset.",
        state: "completed",
      },
    ],
    isMine: false,
    isMock: true,
  },
  {
    id: "GR-RPT-1048",
    villageId: "V-001",
    villageName: "Anandapur Demo Village",
    roadCode: "R-003",
    roadName: "Market Main Road",
    landmark: "Near Village Market (F-005)",
    category: "pothole",
    severity: "low",
    status: "pending",
    description:
      "Minor potholes along the paved market approach shoulder. Still passable with care.",
    submittedAt: "2026-12-30T06:50:00Z",
    updatedAt: "2026-12-30T06:50:00Z",
    submittedBy: "You (Demo Citizen)",
    coordinates: null,
    attachments: [],
    timeline: [
      {
        id: "t-1",
        label: "Report Submitted",
        timestamp: "2026-12-30T06:50:00Z",
        detail: "Submitted without GPS coordinates (demo).",
        state: "completed",
      },
      {
        id: "t-2",
        label: "Awaiting Review",
        timestamp: "2026-12-30T06:50:00Z",
        detail: "Queued for verification (mock workflow).",
        state: "current",
      },
      {
        id: "t-3",
        label: "Final Verification",
        timestamp: "",
        detail: "Pending reviewer action.",
        state: "upcoming",
      },
    ],
    isMine: true,
    isMock: true,
  },
];

export function summarizeReports(reports: CitizenReport[]) {
  return reports.reduce(
    (acc, report) => {
      acc.total += 1;
      acc[report.status] += 1;
      return acc;
    },
    { total: 0, pending: 0, verified: 0, rejected: 0 },
  );
}
