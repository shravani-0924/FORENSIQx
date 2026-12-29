/**
 * Clearly marked simulated demo datasets used only when VITE_API_BASE_URL is not configured.
 * Replace seamlessly with PC1 live API responses via src/services/*.js.
 */

export const MOCK_CASES = [
  {
    id: 'INV-1389',
    name: 'Credential Access & Unauthorized USB Activity',
    type: 'Security Investigation',
    status: 'Active',
    priority: 'High',
    riskScore: 9.2,
    assignee: 'Lead Investigator',
    creator: 'R. Nair',
    client: 'Northgate Logistics',
    relation: 'Case Lead',
    openedDate: '2026-12-12',
    updatedDate: '2026-12-28',
    archived: false,
    evidenceCount: 14,
    summary:
      'Investigation into anomalous workstation logon events followed by removable USB mass-storage access and staged archive creation.',
    linkedEvidence: ['#4', '#3', '#2'],
  },
  {
    id: 'INV-1378',
    name: 'Suspicious Lateral Movement Across Finance VLAN',
    type: 'Incident Response',
    status: 'Active',
    priority: 'Critical',
    riskScore: 9.6,
    assignee: 'S. Iyer',
    creator: 'M. Verma',
    client: 'Meridian Financial',
    relation: 'Case Lead',
    openedDate: '2026-12-08',
    updatedDate: '2026-12-27',
    archived: false,
    evidenceCount: 22,
    summary:
      'East-west SMB traffic spike detected between jump host and accounting server outside approved maintenance window.',
    linkedEvidence: ['#4', '#1'],
  },
  {
    id: 'INV-1372',
    name: 'Tampered Invoice Metadata & Email Spoofing Review',
    type: 'Digital Forensics',
    status: 'Awaiting Action',
    priority: 'High',
    riskScore: 8.7,
    assignee: 'Lead Investigator',
    creator: 'A. Kulkarni',
    client: 'Apex Retail Group',
    relation: 'Reviewer',
    openedDate: '2026-12-03',
    updatedDate: '2026-12-26',
    archived: false,
    evidenceCount: 9,
    summary:
      'Forensic authentication of PDF invoice headers and SMTP relay traces after suspected payment redirection.',
    linkedEvidence: ['#2', '#1'],
  },
  {
    id: 'INV-1361',
    name: 'Cloud Storage Bucket Exposure Audit',
    type: 'Cloud Forensics',
    status: 'Awaiting Action',
    priority: 'Medium',
    riskScore: 6.4,
    assignee: 'D. Rao',
    creator: 'S. Iyer',
    client: 'Harbor Health',
    relation: 'Analyst',
    openedDate: '2026-11-28',
    updatedDate: '2026-12-22',
    archived: false,
    evidenceCount: 11,
    summary:
      'Review of object-level access logs and IAM policy history following a temporary public ACL change.',
    linkedEvidence: ['#3'],
  },
  {
    id: 'INV-1354',
    name: 'Endpoint Integrity Check – Executive Laptop',
    type: 'IP Theft',
    status: 'Open',
    priority: 'Low',
    riskScore: 3.1,
    assignee: 'P. Menon',
    creator: 'R. Nair',
    client: 'Helios Biotech',
    relation: 'Reviewer',
    openedDate: '2026-11-21',
    updatedDate: '2026-12-19',
    archived: false,
    evidenceCount: 6,
    summary:
      'Baseline disk image capture and browser download history inspection prior to employee offboarding.',
    linkedEvidence: ['#1'],
  },
  {
    id: 'INV-1340',
    name: 'Legacy Mail Server Archive Verification',
    type: 'Compliance Review',
    status: 'Suspended',
    priority: 'Medium',
    riskScore: 4.8,
    assignee: 'Lead Investigator',
    creator: 'M. Verma',
    client: 'Civic Utilities',
    relation: 'Case Lead',
    openedDate: '2026-11-10',
    updatedDate: '2026-12-05',
    archived: false,
    evidenceCount: 5,
    summary:
      'Awaiting legal hold extension before continuing PST extraction and hash chain sealing.',
    linkedEvidence: [],
  },
]

export const MOCK_DASHBOARD = {
  caseLoad: [
    { label: 'Active Cases', value: 42, color: '#6d5dfc' },
    { label: 'Awaiting Action', value: 28, color: '#38bdf8' },
    { label: 'Open Intake', value: 18, color: '#5da3a3' },
    { label: 'Suspended', value: 12, color: '#f59e0b' },
  ],
  monthlyTrend: {
    labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
    series: [
      { name: 'Cases', color: '#38bdf8', values: [8, 12, 11, 16, 14, 19, 17, 22, 20, 24, 21, 26] },
      { name: 'Evidence', color: '#22c55e', values: [14, 19, 24, 22, 31, 29, 36, 33, 41, 38, 45, 48] },
      { name: 'Reports', color: '#f59e0b', values: [5, 7, 6, 10, 9, 13, 12, 15, 16, 18, 17, 21] },
    ],
  },
  upcomingTasks: [
    {
      id: 'TSK-1',
      title: 'Extract USBSTOR registry hive from workstation image',
      caseId: 'INV-1389',
      dueLabel: 'Due in 2 days',
      badgeColor: 'info',
    },
    {
      id: 'TSK-2',
      title: 'Verify SHA-256 chain links for email header captures',
      caseId: 'INV-1372',
      dueLabel: 'Due in 3 days',
      badgeColor: 'indigo',
    },
    {
      id: 'TSK-3',
      title: 'Run Privacy Guardian PII pass before handover export',
      caseId: 'INV-1378',
      dueLabel: 'Due in 5 days',
      badgeColor: 'warning',
    },
    {
      id: 'TSK-4',
      title: 'Compare Revised v2 report against signed Draft v1',
      caseId: 'INV-1361',
      dueLabel: 'Due next week',
      badgeColor: 'teal',
    },
  ],
  newInquiries: [
    {
      id: 'INQ-1',
      source: 'Northgate Security Ops',
      detail: 'Submitted 2 supplemental firewall CSV logs',
      time: '2 hours ago',
    },
    {
      id: 'INQ-2',
      source: 'Meridian Legal Desk',
      detail: 'Requested translated executive summary (Hindi)',
      time: '5 hours ago',
    },
    {
      id: 'INQ-3',
      source: 'Digital Forensics Intake',
      detail: 'New acquisition request pending chain assignment',
      time: '1 day ago',
    },
  ],
}

export const MOCK_EVIDENCE_RECORDS = [
  {
    id: '#4',
    caseId: 'INV-1389',
    filename: 'workstation_usb_snapshot.jpg',
    mimeType: 'image/jpeg',
    sizeBytes: 2481920,
    uploadedAt: '2026-12-27 12:09 PM',
    officer: 'gmay',
    role: 'investigator',
    officerId: 1,
    status: 'Verified',
    sha256: 'a7f1b3c2d891e4f05c83e91a20b4c6f7e12d9a8b34c1e0f2d4a6b8c9e0f1a2b3',
  },
  {
    id: '#3',
    caseId: 'INV-1389',
    filename: 'vlan_pcap_summary.pdf',
    mimeType: 'application/pdf',
    sizeBytes: 842110,
    uploadedAt: '2026-12-27 08:30 AM',
    officer: 'lily',
    role: 'investigator',
    officerId: 4,
    status: 'Pending',
    sha256: 'e3d9f8a19c204b77d56a12e8f903c1b2a7d8e9f0123456789abcdef012345678',
  },
  {
    id: '#2',
    caseId: 'INV-1372',
    filename: 'invoice_smtp_trace.txt',
    mimeType: 'text/plain',
    sizeBytes: 58340,
    uploadedAt: '2026-12-26 08:43 PM',
    officer: 'lily',
    role: 'investigator',
    officerId: 4,
    status: 'Verified',
    sha256: 'b2c4d6e8f0a1b3c5d7e9f1a3b5c7d9e1f3a5b7c9d1e3f5a7b9c1d3e5f7a9b1c3',
  },
  {
    id: '#1',
    caseId: 'INV-1378',
    filename: 'auth_log_excerpt.jpg',
    mimeType: 'image/jpeg',
    sizeBytes: 1320480,
    uploadedAt: '2026-12-26 08:17 PM',
    officer: 'gmay',
    role: 'investigator',
    officerId: 1,
    status: 'Pending',
    sha256: 'f9c2d4e6a8b0c2d4e6f8a0b2c4d6e8f0a2b4c6d8e0f2a4b6c8d0e2f4a6b8c0d2',
  },
]

export const MOCK_CONTRADICTIONS = {
  qualityScore: 84,
  summary: {
    documentsScanned: 18,
    entitiesMatched: 241,
    openCount: 3,
    resolvedCount: 2,
    processingTime: '1.6s',
  },
  items: [
    {
      id: 'C-01',
      severity: 'CRITICAL',
      category: 'Timeline',
      status: 'OPEN',
      title: 'USB Connection Time vs. Witness Badge Exit Log',
      description:
        'Device acquisition records show a removable drive attached at 18:42 UTC, while the signed witness statement reports the subject exited the floor at 18:20 UTC.',
      sourceA: {
        label: 'SOURCE A · [EV-04]',
        excerpt:
          'USBSTOR kernel timestamp records Kingston DataTraveler mount event at 18:42:11 UTC on WORKSTATION-14.',
      },
      sourceB: {
        label: 'SOURCE B · [STMT-02]',
        excerpt:
          'Building badge reader exit entry logged at 18:20:04 UTC; witness recalls shutting down desk before leaving.',
      },
      parties: ['WORKSTATION-14', 'Access Control Log'],
      proposedResolution:
        'Verify workstation NTP clock drift against domain controller logs and cross-check remote desktop session tokens between 18:15–18:50 UTC.',
    },
    {
      id: 'C-02',
      severity: 'HIGH',
      category: 'Metadata',
      status: 'OPEN',
      title: 'Invoice PDF Creation Date Precedes Email Request',
      description:
        'PDF XMP metadata indicates creation 14 hours before the referenced approval email was received.',
      sourceA: {
        label: 'SOURCE A · [EV-02]',
        excerpt: 'PDF Creator timestamp: 2026-12-02 03:11 UTC (Producer: Modified Export Tool).',
      },
      sourceB: {
        label: 'SOURCE B · [MAIL-07]',
        excerpt: 'Approval thread initiated on 2026-12-02 17:04 UTC from finance-ops@client.local.',
      },
      parties: ['Invoice_8842.pdf', 'SMTP Header'],
      proposedResolution:
        'Inspect incremental PDF revision objects and validate DKIM/SPF headers on the inbound approval thread.',
    },
    {
      id: 'C-03',
      severity: 'MEDIUM',
      category: 'Attribution',
      status: 'OPEN',
      title: 'Conflicting IP Subnets Cited in Draft Report',
      description:
        'Section 2 cites internal subnet 10.42.8.0/24 whereas Appendix B lists NAT egress address 10.42.19.14.',
      sourceA: {
        label: 'SOURCE A · [RPT-v1]',
        excerpt: 'Originating host attributed to workstation range 10.42.8.0/24.',
      },
      sourceB: {
        label: 'SOURCE B · [APPX-B]',
        excerpt: 'Proxy egress log mapped session token to 10.42.19.14.',
      },
      parties: ['Draft Report v1', 'Proxy Appendix B'],
      proposedResolution:
        'Clarify NAT translation mapping between DHCP lease records and outbound firewall session table.',
    },
  ],
}

export const MOCK_MISSING_EVIDENCE = {
  caseId: 'INV-1389',
  totalEvidenceSlots: 15,
  filledEvidenceSlots: 9,
  sections: [
    {
      id: 'sec-1',
      code: '01',
      title: 'Acquisition & Chain Seal',
      status: 'COMPLETE',
      filled: 3,
      required: 3,
      prompt: 'Verify acquisition hash manifests, write-blocker serial numbers, and signed custody entries.',
      missingItems: [],
      options: ['Verified Write-Blocker Log', 'Signed Custody Receipt', 'Initial SHA-256 Manifest'],
    },
    {
      id: 'sec-2',
      code: '02',
      title: 'Identity & Access Logs',
      status: 'MISSING',
      filled: 2,
      required: 3,
      prompt: 'Attach authenticating identity logs covering the full 48-hour incident window.',
      missingItems: ['Domain Controller Kerberos TGT export (18:00–20:00 UTC)'],
      options: ['Windows Security Event 4624/4625', 'VPN Auth Log', 'Kerberos TGT Export'],
    },
    {
      id: 'sec-3',
      code: '03',
      title: 'Endpoint Artifacts',
      status: 'COMPLETE',
      filled: 2,
      required: 2,
      prompt: 'Registry hives, prefetch entries, and removable device mount logs.',
      missingItems: [],
      options: ['USBSTOR Registry Hive', 'Shellbags & LNK Files'],
    },
    {
      id: 'sec-4',
      code: '04',
      title: 'Network Captures',
      status: 'MISSING',
      filled: 1,
      required: 3,
      prompt: 'Firewall session exports and packet summaries correlated with endpoint timestamps.',
      missingItems: ['East-West SMB PCAP slice', 'DNS Resolver query log'],
      options: ['Firewall Flow CSV', 'East-West SMB PCAP', 'DNS Query Log'],
    },
    {
      id: 'sec-5',
      code: '05',
      title: 'Witness & Custody Statements',
      status: 'MISSING',
      filled: 1,
      required: 2,
      prompt: 'Signed statements corroborating physical workstation access.',
      missingItems: ['Floor supervisor secondary confirmation'],
      options: ['Primary Witness Statement', 'Supervisor Confirmation'],
    },
    {
      id: 'sec-6',
      code: '06',
      title: 'Timeline Synchronization Proof',
      status: 'MISSING',
      filled: 0,
      required: 2,
      prompt: 'NTP drift measurements reconciling endpoint, badge system, and firewall clocks.',
      missingItems: ['BIOS clock offset screenshot', 'NTP server sync status log'],
      options: ['BIOS Clock Offset', 'NTP Sync Log'],
    },
  ],
}

export const MOCK_ALTERNATIVE_EXPLANATIONS = {
  scenario: 'Anomalous off-hours archive creation and USB mount on WORKSTATION-14',
  hypotheses: [
    {
      id: 'H-1',
      title: 'Intentional Data Exfiltration',
      statusLabel: 'High Risk',
      tone: 'danger',
      score: 64,
      summary:
        'Compressed archive staged immediately prior to removable device mount suggests possible unauthorized transfer.',
      breakdown:
        'Consistent with USBSTOR timestamp and archive size spike; lacks outbound network confirmation.',
      supportingEvidence: ['USBSTOR mount event', 'ZIP creation in temp directory'],
    },
    {
      id: 'H-2',
      title: 'Unscheduled IT Backup / Maintenance',
      statusLabel: 'Needs Verification',
      tone: 'warning',
      score: 52,
      summary:
        'Could reflect manual local backup performed during troubleshooting without a filed change ticket.',
      breakdown:
        'Explains compressed folder naming pattern, though no helpdesk ticket or admin credential escalation was recorded.',
      supportingEvidence: ['Archive follows standard backup naming', 'No external C2 indicators'],
    },
    {
      id: 'H-3',
      title: 'Clock Skew & Shared-Account Access',
      statusLabel: 'Plausible Alternative',
      tone: 'success',
      score: 74,
      summary:
        'Workstation clock drift combined with another operator logging into the kiosk explains the badge mismatch.',
      breakdown:
        'Accounts for the 22-minute gap between badge exit and USB mount. Requires NTP drift and RDP verification.',
      supportingEvidence: ['Known NTP offset on subnet', 'Shared shift workstation configuration'],
    },
  ],
}

export const MOCK_EVIDENCE_DNA = {
  totalEntries: 147,
  validationSuccess: '100%',
  tamperingEvents: 0,
  checks: [
    { id: 'c1', label: 'Sequence Check', detail: 'Verify sequential numbering across custody entries', status: 'PASS' },
    { id: 'c2', label: 'Hash Validation', detail: 'Verify content SHA-256 digests against manifest', status: 'PASS' },
    { id: 'c3', label: 'Link Verification', detail: 'Confirm previous_hash linkage continuity', status: 'PASS' },
    { id: 'c4', label: 'Signature Check', detail: 'Validate officer HMAC signatures', status: 'PASS' },
    { id: 'c5', label: 'Tamper Detection', detail: 'Check for unauthorized post-intake changes', status: 'PASS' },
  ],
  blocks: [
    {
      seq: '#145',
      valid: true,
      timestamp: '2026-12-26 20:17 UTC',
      hash: 'sha256:b2c4d6e8f0a1b3c5d7e9f1a3',
      previous: 'sha256:00000000f9c2d4e6a8b0c2d4',
      actor: 'gmay',
    },
    {
      seq: '#146',
      valid: true,
      timestamp: '2026-12-27 08:30 UTC',
      hash: 'sha256:e3d9f8a19c204b77d56a12e8',
      previous: 'sha256:b2c4d6e8f0a1b3c5d7e9f1a3',
      actor: 'lily',
    },
    {
      seq: '#147',
      valid: true,
      timestamp: '2026-12-27 12:09 UTC',
      hash: 'sha256:a7f1b3c2d891e4f05c83e91a',
      previous: 'sha256:e3d9f8a19c204b77d56a12e8',
      actor: 'gmay',
    },
  ],
}

export const MOCK_TIME_MACHINE = {
  lanes: [
    { id: 'web', label: 'Web Activity', color: '#38bdf8' },
    { id: 'captures', label: 'Captures', color: '#a855f7' },
    { id: 'recordings', label: 'Recordings', color: '#ef4444' },
    { id: 'attachments', label: 'Attachments', color: '#f59e0b' },
    { id: 'notes', label: 'Notes', color: '#22c55e' },
    { id: 'actions', label: 'OSINT / System', color: '#5da3a3' },
  ],
  events: [
    {
      id: 'EVT-1',
      lane: 'web',
      position: 14,
      time: '18:10:04',
      date: '2026-12-26',
      title: 'Intranet Portal Session Opened',
      detail: 'Authenticated GET request to /cases/export endpoint',
      hash: 'sha256:41f8c2a1b092...',
      tags: ['auth', 'portal'],
      notes: 'Matched SSO session token.',
    },
    {
      id: 'EVT-2',
      lane: 'attachments',
      position: 31,
      time: '18:19:45',
      date: '2026-12-26',
      title: 'Archive Created (backup_q4.zip)',
      detail: 'Compressed 48.2 MB directory inside local staging path',
      hash: 'sha256:88a1d7c4e291...',
      tags: ['archive', 'staging'],
      notes: 'Requires checksum comparison against USB volume.',
    },
    {
      id: 'EVT-3',
      lane: 'captures',
      position: 48,
      time: '18:20:04',
      date: '2026-12-26',
      title: 'Badge Reader Exit Snapshot',
      detail: 'Door B-3 turnstile logged exit badge event',
      hash: 'sha256:8176f4cb92ee...',
      tags: ['physical', 'badge'],
      notes: 'Creates 22-minute delta with USB mount.',
    },
    {
      id: 'EVT-4',
      lane: 'recordings',
      position: 64,
      time: '18:36:12',
      date: '2026-12-26',
      title: 'RDP Keep-Alive Packet Burst',
      detail: 'Short remote session keep-alive detected on VLAN-4',
      hash: 'sha256:c04d9e17b512...',
      tags: ['network', 'rdp'],
      notes: 'Investigate originating jump host.',
    },
    {
      id: 'EVT-5',
      lane: 'actions',
      position: 78,
      time: '18:42:11',
      date: '2026-12-26',
      title: 'USB Mass Storage Mounted',
      detail: 'Kingston DataTraveler connected to WORKSTATION-14',
      hash: 'sha256:d912f0ab83ce...',
      tags: ['usb', 'critical'],
      notes: 'Primary event referenced in Contradiction C-01.',
    },
    {
      id: 'EVT-6',
      lane: 'notes',
      position: 89,
      time: '19:05:00',
      date: '2026-12-26',
      title: 'Investigator Note Added',
      detail: 'Flagged clock drift check on subnet 10.42.8.0/24',
      hash: 'sha256:7aa31f22e901...',
      tags: ['note', 'ntp'],
      notes: 'Assigned to Lead Investigator.',
    },
  ],
  comparisonDates: {
    leftDate: '2026-12-26',
    rightDate: '2026-12-27',
    leftEvents: [
      { time: '18:10:04', type: 'Browser', detail: 'https://intranet.local/export', meta: 'Session 441' },
      { time: '18:19:45', type: 'File Modified', detail: 'backup_q4.zip created (48.2 MB)', meta: 'Staging' },
      { time: '18:42:11', type: 'Connected USB', detail: 'Kingston DataTraveler', meta: '22 mins' },
    ],
    rightEvents: [
      { time: '08:30:10', type: 'Evidence Intake', detail: 'vlan_pcap_summary.pdf sealed', meta: 'ID #3' },
      { time: '11:14:22', type: 'CMD Audit', detail: 'sha256sum verification run', meta: 'Matched' },
      { time: '12:09:05', type: 'Capture Uploaded', detail: 'workstation_usb_snapshot.jpg', meta: 'ID #4' },
    ],
  },
}

export const MOCK_TRUTH_CHECKER = {
  query: 'Does the evidence confirm the USB drive was mounted after the badge exit event?',
  answer:
    'Based on the currently indexed artifacts, kernel USBSTOR logs record a mount event at 18:42:11 UTC [Source 1], which is 22 minutes after the building badge exit recorded at 18:20:04 UTC [Source 2]. However, the attribution remains unverified until workstation NTP clock offset logs are reconciled [Source 3].',
  averageConfidence: 68,
  sources: [
    {
      id: 'SRC-1',
      document: 'USBSTOR_Registry_Extract.md',
      confidence: 82,
      status: 'Verified',
      excerpt: 'Device arrival timestamp recorded by host kernel at 18:42:11 UTC (local clock offset pending audit).',
    },
    {
      id: 'SRC-2',
      document: 'AccessControl_Badge_Log.csv',
      confidence: 74,
      status: 'Verified',
      excerpt: 'Turnstile B-3 logged cardholder exit at 18:20:04 UTC synchronized to facility NTP server.',
    },
    {
      id: 'SRC-3',
      document: 'NTP_Clock_Audit_Memo.md',
      confidence: 48,
      status: 'Unverified',
      excerpt: 'Subnet 10.42.8.0/24 previously exhibited drift up to ±25 minutes following power failover.',
    },
  ],
}

export const MOCK_PRIVACY_GUARDIAN = {
  complianceBadges: ['100% Local Processing', 'GDPR-Aware Redaction'],
  categories: [
    { key: 'NAME', label: 'Names', count: 4, color: '#f59e0b', enabled: true },
    { key: 'EMAIL', label: 'Emails', count: 2, color: '#38bdf8', enabled: true },
    { key: 'PHONE', label: 'Phone Numbers', count: 2, color: '#2dd4bf', enabled: true },
    { key: 'SSN', label: 'Government IDs', count: 1, color: '#a855f7', enabled: true },
    { key: 'ADDRESS', label: 'Addresses', count: 1, color: '#ef4444', enabled: false },
  ],
  segments: [
    { text: 'From: ' },
    { text: 'Rohan Mehta', category: 'NAME', token: '[NAME_1]' },
    { text: ' <' },
    { text: 'r.mehta@northgate.example', category: 'EMAIL', token: '[EMAIL_1]' },
    { text: '>\nTo: ' },
    { text: 'Priya Nair', category: 'NAME', token: '[NAME_2]' },
    { text: ' <' },
    { text: 'p.nair@forensiq.local', category: 'EMAIL', token: '[EMAIL_2]' },
    { text: '>\n\nStatement Summary:\nWitness ' },
    { text: 'Rohan Mehta', category: 'NAME', token: '[NAME_1]' },
    { text: ' confirmed exit via Gate B-3 and provided callback number ' },
    { text: '+91-98200-11420', category: 'PHONE', token: '[PHONE_1]' },
    { text: '. Secondary contact ' },
    { text: 'Anil Kapoor', category: 'NAME', token: '[NAME_3]' },
    { text: ' can be reached at ' },
    { text: '+91-98200-77891', category: 'PHONE', token: '[PHONE_2]' },
    { text: '.\nReference ID: ' },
    { text: 'ID-994-821-004', category: 'SSN', token: '[GOV_ID_1]' },
    { text: '\nRegistered Office: ' },
    { text: '42 Harbor Park Road, Sector 7', category: 'ADDRESS', token: '[ADDRESS_1]' },
  ],
}

export const MOCK_BLIND_SPOTS = {
  scenarios: ['All Active Reviews', 'High-Risk Cases Only', 'Q4 Closed Reports'],
  resultsTable: [
    { metric: 'Confirmation Bias Check', status: 'Pass', sample: 762, flagged: 18, score: '94.2%', variance: '1.12' },
    { metric: 'Source Diversity Ratio', status: 'Pass', sample: 418, flagged: 24, score: '88.7%', variance: '2.05' },
    { metric: 'Timeline Gap Blind Spot', status: 'Review', sample: 294, flagged: 51, score: '71.4%', variance: '4.60' },
    { metric: 'Single-Witness Reliance', status: 'Fail', sample: 146, flagged: 43, score: '62.8%', variance: '6.14' },
    { metric: 'Counter-Hypothesis Coverage', status: 'Pass', sample: 512, flagged: 14, score: '91.0%', variance: '1.88' },
  ],
  parityBars: [
    { label: 'Grp A', value: 68 },
    { label: 'Grp B', value: 82 },
    { label: 'Grp C', value: 74 },
    { label: 'Grp D', value: 91 },
  ],
  biasBars: [
    { label: 'Anchor', value: 58, delta: '+6%' },
    { label: 'Recency', value: 72, delta: '+3%' },
    { label: 'Confirm', value: 86, delta: '+11%' },
  ],
  equalizedBars: [
    { label: 'Intake', value: 79 },
    { label: 'Review', value: 88 },
    { label: 'Final', value: 93 },
  ],
  riskScore: 13.4,
}

export const MOCK_HANDOVER = {
  caseId: 'INV-1389',
  summary:
    'Prepared handover bundle containing sealed evidence index, contradiction review items, timeline extract, and draft report readiness checklist.',
  stakeholders: [
    { name: 'S. Iyer', role: 'Incoming Case Lead', channel: 's.iyer@forensiq.local' },
    { name: 'R. Nair', role: 'Evidence Custodian', channel: 'r.nair@forensiq.local' },
    { name: 'M. Verma', role: 'Legal Reviewer', channel: 'm.verma@forensiq.local' },
    { name: 'A. Kulkarni', role: 'QA Sign-off', channel: 'a.kulkarni@forensiq.local' },
  ],
  pipeline: [
    { stage: 'Pending', count: 1, title: 'NTP Clock Drift Check', owner: 'Lead Investigator', tag: 'Timeline' },
    { stage: 'Intake', count: 1, title: 'Supplemental Firewall CSV', owner: 'R. Nair', tag: 'Evidence' },
    { stage: 'Assigned', count: 1, title: 'Privacy Redaction Pass', owner: 'S. Iyer', tag: 'Privacy' },
    { stage: 'Follow Up', count: 1, title: 'Executive Translation Review', owner: 'M. Verma', tag: 'Report' },
  ],
  completionPercent: 80,
  checklist: [
    'Case metadata & stakeholder roster attached',
    'Evidence inventory hashed & indexed (14 items)',
    '3 open contradictions linked for incoming reviewer',
    'Draft report v2 included with diff summary',
  ],
}

export const MOCK_REPORT_DIFF = {
  originalTitle: 'Forensic Draft Report v1',
  originalMeta: 'Last modified: Dec 24, 2026 · 10:23 AM',
  revisedTitle: 'Forensic Revised Report v2',
  revisedMeta: 'Last modified: Dec 28, 2026 · 02:47 PM',
  lines: [
    {
      num: 1,
      type: 'unchanged',
      left: '1. EXECUTIVE SUMMARY',
      right: '1. EXECUTIVE SUMMARY',
    },
    {
      num: 2,
      type: 'modified',
      left: 'Analysis confirmed unauthorized USB data copy on WORKSTATION-14.',
      right: 'Analysis confirmed a USB mount event on WORKSTATION-14; attribution remains pending NTP audit.',
    },
    {
      num: 3,
      type: 'unchanged',
      left: '2. EVIDENCE INTEGRITY',
      right: '2. EVIDENCE INTEGRITY',
    },
    {
      num: 4,
      type: 'added',
      left: '',
      right: 'All 147 custody chain links passed SHA-256 verification without tampering alerts.',
    },
    {
      num: 5,
      type: 'deleted',
      left: 'Originating host attributed exclusively to 10.42.8.0/24.',
      right: '',
    },
    {
      num: 6,
      type: 'modified',
      left: 'Recommended action: close incident ticket within 48 hours.',
      right: 'Recommended action: reconcile NTP clock drift and complete peer handover review.',
    },
  ],
}

export const MOCK_TRANSLATOR = {
  reportTitle: 'INV-1389_Executive_Forensic_Report',
  status: 'Draft',
  owner: 'Lead Investigator',
  languages: [
    { code: 'en', label: 'English' },
    { code: 'hi', label: 'Hindi (हिन्दी)' },
    { code: 'es', label: 'Spanish (Español)' },
    { code: 'fr', label: 'French (Français)' },
  ],
  sections: [
    { id: 'exec', title: 'Executive Summary' },
    { id: 'findings', title: 'Key Findings' },
    { id: 'integrity', title: 'Evidence Integrity' },
    { id: 'next', title: 'Recommended Actions' },
  ],
  translations: {
    en: {
      exec: 'This forensic report summarizes digital evidence collected for Case INV-1389. Workstation logs confirm a removable USB mount event at 18:42:11 UTC.',
      findings: 'Three cross-source contradictions were identified for investigator follow-up prior to final submission. Clock drift verification remains pending.',
      integrity: 'All 147 chain-of-custody entries passed sequential hash validation using SHA-256 with zero tampering events detected.',
      next: 'Complete Kerberos log extraction, apply Privacy Guardian redactions, and execute One-Click Case Handover.',
    },
    hi: {
      exec: 'यह फोरेंसिक रिपोर्ट केस INV-1389 के लिए एकत्र डिजिटल साक्ष्यों का सारांश प्रस्तुत करती है। वर्कस्टेशन लॉग 18:42:11 UTC पर USB माउंट घटना की पुष्टि करते हैं।',
      findings: 'अंतिम प्रस्तुति से पहले जांचकर्ता समीक्षा हेतु तीन अंतर-स्रोत विरोधाभास पाए गए हैं। क्लॉक ड्रिफ्ट सत्यापन लंबित है।',
      integrity: 'सभी 147 चेन-ऑफ़-कस्टडी प्रविष्टियां SHA-256 हैश सत्यापन में उत्तीर्ण हुईं और कोई छेड़छाड़ नहीं मिली।',
      next: 'करबेरोस लॉग निष्कर्षण पूरा करें, प्राइवेसी गार्जियन रेडैक्शन लागू करें और वन-क्लिक केस हैंडओवर करें।',
    },
    es: {
      exec: 'Este informe forense resume la evidencia digital recopilada para el Caso INV-1389. Los registros confirman el montaje de un USB a las 18:42:11 UTC.',
      findings: 'Se identificaron tres contradicciones entre fuentes para revisión del investigador. La verificación de desfase de reloj sigue pendiente.',
      integrity: 'Las 147 entradas de la cadena de custodia aprobaron la validación SHA-256 sin eventos de manipulación detectados.',
      next: 'Completar la extracción de registros Kerberos, aplicar Privacy Guardian y ejecutar la transferencia de caso en un clic.',
    },
    fr: {
      exec: 'Ce rapport forensique résume les preuves numériques collectées pour le dossier INV-1389. Les journaux confirment un montage USB à 18:42:11 UTC.',
      findings: 'Trois contradictions inter-sources ont été relevées avant la soumission finale. La vérification de dérive NTP reste en attente.',
      integrity: 'Les 147 entrées de la chaîne de traçabilité ont réussi la validation SHA-256 sans aucune altération détectée.',
      next: 'Finaliser l’extraction Kerberos, appliquer Privacy Guardian et effectuer le transfert de dossier en un clic.',
    },
  },
}
