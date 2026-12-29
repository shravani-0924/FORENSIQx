import { useEffect, useState } from 'react'
import { ROUTES } from './config/navigation.js'
import { AuthProvider } from './context/AuthContext.jsx'
import { NavigationProvider } from './context/NavigationContext.jsx'
import { useAuth } from './hooks/useAuth.js'
import { useNavigation } from './hooks/useNavigation.js'
import { MainLayout } from './layouts/MainLayout.jsx'
import { CasesPage } from './pages/Cases/CasesPage.jsx'
import { DashboardPage } from './pages/Dashboard/DashboardPage.jsx'
import { EvidenceVerificationPage } from './pages/EvidenceVerification/EvidenceVerificationPage.jsx'
import { AlternativeExplanationPage } from './pages/Features/AlternativeExplanationPage.jsx'
import { BlindSpotDetectorPage } from './pages/Features/BlindSpotDetectorPage.jsx'
import { CaseHandoverPage } from './pages/Features/CaseHandoverPage.jsx'
import { ContradictionDetectivePage } from './pages/Features/ContradictionDetectivePage.jsx'
import { DigitalEvidenceDnaPage } from './pages/Features/DigitalEvidenceDnaPage.jsx'
import { ForensicTimeMachinePage } from './pages/Features/ForensicTimeMachinePage.jsx'
import { MissingEvidencePage } from './pages/Features/MissingEvidencePage.jsx'
import { PrivacyGuardianPage } from './pages/Features/PrivacyGuardianPage.jsx'
import { ReportDiffPage } from './pages/Features/ReportDiffPage.jsx'
import { ReportTranslatorPage } from './pages/Features/ReportTranslatorPage.jsx'
import { ReportTruthCheckerPage } from './pages/Features/ReportTruthCheckerPage.jsx'
import { LoginPage } from './pages/Login/LoginPage.jsx'
import { SecuritySettingsPage } from './pages/SecuritySettings/SecuritySettingsPage.jsx'
import { fetchCases } from './services/casesService.js'
import './App.css'

function AppRouter() {
  const { isAuthenticated } = useAuth()
  const { activePath } = useNavigation()
  const [cases, setCases] = useState([])

  useEffect(() => {
    if (!isAuthenticated) return undefined
    let active = true
    fetchCases()
      .then((res) => {
        if (active && Array.isArray(res.data)) {
          setCases(res.data)
        }
      })
      .catch(() => {
        // Individual pages display their own error banners with retry
      })
    return () => {
      active = false
    }
  }, [isAuthenticated])

  if (!isAuthenticated || activePath === ROUTES.LOGIN) {
    return <LoginPage />
  }

  let pageContent = null
  switch (activePath) {
    case ROUTES.DASHBOARD:
      pageContent = <DashboardPage cases={cases} />
      break
    case ROUTES.CASES:
      pageContent = <CasesPage cases={cases} onCasesChange={setCases} />
      break
    case ROUTES.EVIDENCE_VERIFICATION:
      pageContent = <EvidenceVerificationPage />
      break
    case ROUTES.CONTRADICTION_DETECTIVE:
      pageContent = <ContradictionDetectivePage />
      break
    case ROUTES.MISSING_EVIDENCE:
      pageContent = <MissingEvidencePage />
      break
    case ROUTES.ALTERNATIVE_EXPLANATION:
      pageContent = <AlternativeExplanationPage />
      break
    case ROUTES.DIGITAL_EVIDENCE_DNA:
      pageContent = <DigitalEvidenceDnaPage />
      break
    case ROUTES.FORENSIC_TIME_MACHINE:
      pageContent = <ForensicTimeMachinePage />
      break
    case ROUTES.REPORT_TRUTH_CHECKER:
      pageContent = <ReportTruthCheckerPage />
      break
    case ROUTES.PRIVACY_GUARDIAN:
      pageContent = <PrivacyGuardianPage />
      break
    case ROUTES.BLIND_SPOT_DETECTOR:
      pageContent = <BlindSpotDetectorPage />
      break
    case ROUTES.CASE_HANDOVER:
      pageContent = <CaseHandoverPage />
      break
    case ROUTES.REPORT_DIFF:
      pageContent = <ReportDiffPage />
      break
    case ROUTES.REPORT_TRANSLATOR:
      pageContent = <ReportTranslatorPage />
      break
    case ROUTES.SECURITY_SETTINGS:
      pageContent = <SecuritySettingsPage />
      break
    default:
      pageContent = <DashboardPage cases={cases} />
      break
  }

  return <MainLayout cases={cases}>{pageContent}</MainLayout>
}

export function App() {
  return (
    <AuthProvider>
      <NavigationProvider>
        <AppRouter />
      </NavigationProvider>
    </AuthProvider>
  )
}

export default App
