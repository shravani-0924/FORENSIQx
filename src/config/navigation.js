import {
  CheckCheck,
  EyeOff,
  FileDiff,
  Fingerprint,
  FolderOpen,
  GitCompareArrows,
  History,
  Languages,
  LayoutDashboard,
  Lightbulb,
  Lock,
  SearchX,
  Share2,
  Shield,
  ShieldCheck,
} from 'lucide-react'

/**
 * Single source of truth for FORENSIQ routes & sidebar navigation.
 * Preserves all 4 main pages and all 14 finalized feature names verbatim.
 */

export const ROUTES = {
  LOGIN: '/login',
  DASHBOARD: '/dashboard',
  CASES: '/cases',
  EVIDENCE_VERIFICATION: '/evidence-verification',
  CONTRADICTION_DETECTIVE: '/features/contradiction-detective',
  MISSING_EVIDENCE: '/features/missing-evidence',
  ALTERNATIVE_EXPLANATION: '/features/alternative-explanations',
  DIGITAL_EVIDENCE_DNA: '/features/evidence-dna',
  FORENSIC_TIME_MACHINE: '/features/time-machine',
  REPORT_TRUTH_CHECKER: '/features/truth-checker',
  PRIVACY_GUARDIAN: '/features/privacy-guardian',
  BLIND_SPOT_DETECTOR: '/features/blind-spot-detector',
  CASE_HANDOVER: '/features/case-handover',
  REPORT_DIFF: '/features/report-diff',
  REPORT_TRANSLATOR: '/features/report-translator',
  SECURITY_SETTINGS: '/settings/security',
}

export const SIDEBAR_SECTIONS = [
  {
    id: 'overview',
    label: 'OVERVIEW',
    items: [
      {
        path: ROUTES.DASHBOARD,
        label: 'Dashboard',
        subtitle: 'Overview of active cases, evidence activity, and upcoming tasks',
        icon: LayoutDashboard,
      },
      {
        path: ROUTES.CASES,
        label: 'Cases',
        subtitle: 'Case & Evidence Information Management',
        icon: FolderOpen,
        featureNumber: 14,
      },
      {
        path: ROUTES.EVIDENCE_VERIFICATION,
        label: 'Evidence Verification Portal',
        subtitle: 'Multi-format Evidence Upload and Preview',
        icon: ShieldCheck,
        featureNumber: 13,
      },
    ],
  },
  {
    id: 'ai-analysis',
    label: 'AI ANALYSIS',
    items: [
      {
        path: ROUTES.CONTRADICTION_DETECTIVE,
        label: 'AI Contradiction Detective',
        subtitle: 'Cross-source conflict and inconsistency detection',
        icon: GitCompareArrows,
        featureNumber: 1,
      },
      {
        path: ROUTES.MISSING_EVIDENCE,
        label: 'Missing Evidence Detector',
        subtitle: 'Identify missing evidence slots and report readiness gaps',
        icon: SearchX,
        featureNumber: 2,
      },
      {
        path: ROUTES.ALTERNATIVE_EXPLANATION,
        label: 'Alternative Explanation Generator',
        subtitle: 'Compare competing forensic hypotheses side by side',
        icon: Lightbulb,
        featureNumber: 3,
      },
      {
        path: ROUTES.REPORT_TRUTH_CHECKER,
        label: 'AI Report Truth Checker',
        subtitle: 'Source-grounded claim verification with citations',
        icon: CheckCheck,
        featureNumber: 6,
      },
      {
        path: ROUTES.BLIND_SPOT_DETECTOR,
        label: 'Investigator Blind Spot Detector',
        subtitle: 'Bias, fairness, and oversight checks across case reviews',
        icon: EyeOff,
        featureNumber: 8,
      },
    ],
  },
  {
    id: 'forensic-evidence',
    label: 'FORENSIC EVIDENCE',
    items: [
      {
        path: ROUTES.DIGITAL_EVIDENCE_DNA,
        label: 'Digital Evidence DNA',
        subtitle: 'Cryptographic chain integrity and hash-linked provenance',
        icon: Fingerprint,
        featureNumber: 4,
      },
      {
        path: ROUTES.FORENSIC_TIME_MACHINE,
        label: 'Forensic Time Machine',
        subtitle: 'Chronological swimlane timeline and dual-date comparison',
        icon: History,
        featureNumber: 5,
      },
      {
        path: ROUTES.REPORT_DIFF,
        label: 'Forensic Report Diff',
        subtitle: 'Side-by-side, unified, and summary report comparison',
        icon: FileDiff,
        featureNumber: 10,
      },
    ],
  },
  {
    id: 'privacy-report-handover',
    label: 'PRIVACY, REPORT & HANDOVER',
    items: [
      {
        path: ROUTES.PRIVACY_GUARDIAN,
        label: 'Privacy Guardian',
        subtitle: 'Sensitive entity detection and reversible redaction controls',
        icon: Shield,
        featureNumber: 7,
      },
      {
        path: ROUTES.REPORT_TRANSLATOR,
        label: 'Multilingual Report Translator',
        subtitle: 'Structured report editing and live multilingual preview',
        icon: Languages,
        featureNumber: 11,
      },
      {
        path: ROUTES.CASE_HANDOVER,
        label: 'One-Click Case Handover',
        subtitle: 'Structured handover summary, stakeholders, and transfer package',
        icon: Share2,
        featureNumber: 9,
      },
    ],
  },
]

export const ACCOUNT_NAV_ITEMS = [
  {
    path: ROUTES.SECURITY_SETTINGS,
    label: 'Security & Auth',
    subtitle: 'Security and Authentication Interface',
    icon: Lock,
    featureNumber: 12,
  },
]

export const ALL_NAV_ITEMS = [
  ...SIDEBAR_SECTIONS.flatMap((section) => section.items),
  ...ACCOUNT_NAV_ITEMS,
]

export const ROUTE_META_MAP = ALL_NAV_ITEMS.reduce(
  (acc, item) => {
    acc[item.path] = item
    return acc
  },
  {
    [ROUTES.LOGIN]: {
      path: ROUTES.LOGIN,
      label: 'Sign In',
      subtitle: 'Security and Authentication Interface',
      featureNumber: 12,
    },
  },
)

export function getRouteMeta(path) {
  return ROUTE_META_MAP[path] ?? ROUTE_META_MAP[ROUTES.DASHBOARD]
}
