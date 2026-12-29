import { useEffect, useState } from 'react'
import { useIsAuthenticated, useMsal } from '@azure/msal-react'
import { BrowserRouter, NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import {
  Avatar,
  Body1,
  Button,
  Card,
  CardHeader,
  Input,
  Spinner,
  Text,
  Toolbar,
  ToolbarButton,
  makeStyles,
  shorthands,
} from '@fluentui/react-components'
import {
  AccessibilityCheckmark24Regular,
  Add24Regular,
  Apps24Regular,
  ArrowDownload24Regular,
  DocumentTable24Regular,
  Home24Regular,
  Person24Regular,
  Search24Regular,
  ShieldTask24Regular,
  Table24Regular,
  Warning24Regular,
} from '@fluentui/react-icons'
import { apiFetch, entraMode, signIn, signOut } from './auth.ts'

type Case = {
  case_number: string
  customer: string
  business_unit: string
  owner: string
  stage: string
  status: string
  requested_regulations: string[]
  finished_goods: string[]
  opened_at: string
  updated_at: string
}

type BomItem = {
  part: string
  revision: string
  description: string
  level: number
  quantity: number
  supplier: string
  status: string
}

type Assessment = {
  part: string
  regulation: string
  status: string
  coverage: string
  review: string
}

type Declaration = {
  declaration_number: string
  type: string
  supplier: string
  part: string
  revision: string
  status: string
  valid_through: string
  coverage: string
}

const useStyles = makeStyles({
  skipLink: {
    position: 'fixed',
    left: '12px',
    top: '-100px',
    zIndex: 1000,
    backgroundColor: 'white',
    color: '#123a5a',
    padding: '10px 14px',
    borderRadius: '6px',
    fontWeight: '700',
    ':focus': { top: '12px' },
  },
  root: {
    height: '100vh',
    display: 'grid',
    gridTemplateColumns: '220px 1fr',
    backgroundColor: '#f5f6f8',
    color: '#242424',
    '@media (max-width: 768px)': {
      gridTemplateColumns: '1fr',
      gridTemplateRows: 'auto minmax(0, 1fr)',
      height: '100svh',
    },
  },
  nav: {
    backgroundColor: '#123a5a',
    color: 'white',
    padding: '18px 12px',
    display: 'flex',
    flexDirection: 'column',
    gap: '5px',
    '@media (max-width: 768px)': {
      flexDirection: 'row',
      alignItems: 'center',
      overflowX: 'auto',
      padding: '8px',
    },
  },
  brand: { display: 'flex', alignItems: 'center', gap: '10px', padding: '6px 8px 22px', fontWeight: '700', fontSize: '18px' },
  brandText: { '@media (max-width: 768px)': { display: 'none' } },
  navLabel: {},
  navButton: { justifyContent: 'flex-start', color: 'white', ...shorthands.borderRadius('6px'), height: '38px' },
  activeNav: { backgroundColor: '#1d547c' },
  shell: { minWidth: 0, display: 'flex', flexDirection: 'column' },
  topbar: { height: '64px', backgroundColor: 'white', display: 'flex', alignItems: 'center', padding: '0 24px', ...shorthands.borderBottom('1px', 'solid', '#e1e1e1'), '@media (max-width: 560px)': { height: 'auto', minHeight: '64px', padding: '8px 12px', gap: '8px' } },
  search: { width: 'min(480px, 50vw)', '@media (max-width: 560px)': { width: 'calc(100vw - 140px)' } },
  topActions: { marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '12px' },
  content: { padding: '24px', overflowY: 'auto', overflowX: 'auto', '@media (max-width: 768px)': { padding: '16px' } },
  titleRow: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '18px', '@media (max-width: 560px)': { alignItems: 'flex-start', gap: '12px', flexWrap: 'wrap' } },
  title: { fontSize: '26px', fontWeight: '700' },
  metrics: { display: 'grid', gridTemplateColumns: 'repeat(4, minmax(150px, 1fr))', gap: '14px', marginBottom: '18px', '@media (max-width: 1024px)': { gridTemplateColumns: 'repeat(2, minmax(150px, 1fr))' }, '@media (max-width: 560px)': { gridTemplateColumns: '1fr' } },
  metric: { minHeight: '92px' },
  metricValue: { fontSize: '28px', fontWeight: '700', color: '#123a5a' },
  grid: { display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '14px', marginBottom: '18px', '@media (max-width: 1024px)': { gridTemplateColumns: '1fr' } },
  chartGrid: { display: 'grid', gridTemplateColumns: '220px 1fr', alignItems: 'center', gap: '24px', minHeight: '180px' },
  chartLegend: { display: 'flex', flexDirection: 'column', gap: '10px' },
  chartLegendRow: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '16px' },
  chartDot: { width: '10px', height: '10px', borderRadius: '50%', display: 'inline-block', marginRight: '8px' },
  table: { width: '100%', minWidth: '620px', borderCollapse: 'collapse' },
  tableScroll: { width: '100%', overflowX: 'auto' },
  th: { textAlign: 'left', fontSize: '12px', color: '#616161', padding: '10px', ...shorthands.borderBottom('1px', 'solid', '#e1e1e1') },
  td: { padding: '12px 10px', fontSize: '13px', ...shorthands.borderBottom('1px', 'solid', '#f0f0f0') },
  badge: { display: 'inline-block', padding: '3px 8px', borderRadius: '10px', backgroundColor: '#e6f1fb', color: '#0f5a94', fontWeight: '600', fontSize: '11px' },
  warning: { color: '#a4262c', backgroundColor: '#fde7e9' },
  workItem: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '10px 0', ...shorthands.borderBottom('1px', 'solid', '#f0f0f0') },
})

function StewardshipApp() {
  const s = useStyles()
  const location = useLocation()
  const { accounts } = useMsal()
  const isAuthenticated = useIsAuthenticated()
  const activeAccount = accounts[0]
  const [cases, setCases] = useState<Case[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [cocPreview, setCocPreview] = useState<{ eligible: boolean; reason: string; finished_goods: string[]; blocked_items: unknown[] } | null>(null)
  const [supplierRequests, setSupplierRequests] = useState<Array<{ supplier: string; vendor_number: string; mas_loc: string; part: string; status: string; due_at: string; buyer: string }>>([])
  const [tasks, setTasks] = useState<Array<{ id: number; title: string; case_number: string; assignee: string; due_at: string; priority: string; status: string }>>([])
  const [dashboardData, setDashboardData] = useState<{
    completed_cases: number
    parts_listed: number
    declarations: number
    growth: { percent: number; period: string }
  } | null>(null)
  const [bom, setBom] = useState<{ occurrences: number; unique_parts: number; items: BomItem[] } | null>(null)
  const [assessments, setAssessments] = useState<Assessment[]>([])
  const [declarations, setDeclarations] = useState<Declaration[]>([])
  const [searchResults, setSearchResults] = useState<Array<{ type: string; title: string; subtitle: string }>>([])
  const [integrationDocuments, setIntegrationDocuments] = useState<Array<{ id: string; name: string; web_url: string | null; source: string }>>([])
  const [salesforceCases, setSalesforceCases] = useState<Array<{ id: string; case_number: string; customer: string; status: string; source: string }>>([])
  const [dataverseCases, setDataverseCases] = useState<Array<{ id: string; case_number: string; customer: string; status: string; source: string }>>([])
  const [integrationError, setIntegrationError] = useState('')
  const [flowResult, setFlowResult] = useState<{ status: string; source: string; flow_run_id: string | null } | null>(null)

  useEffect(() => {
    document.title = 'Stewardship One'
    apiFetch('/api/v1/cases')
      .then((r) => r.json())
      .then((d) => setCases(d.items))
      .finally(() => setLoading(false))
    apiFetch('/api/v1/cases/20961/coc/preview', { method: 'POST' })
      .then((r) => r.ok ? r.json() : null)
      .then((preview) => setCocPreview(preview ? {
        ...preview,
        finished_goods: Array.isArray(preview.finished_goods) ? preview.finished_goods : [],
        blocked_items: Array.isArray(preview.blocked_items) ? preview.blocked_items : [],
      } : null))
    apiFetch('/api/v1/cases/000245/supplier-requests')
      .then((r) => r.ok ? r.json() : null)
      .then((data) => setSupplierRequests(data?.items ?? []))
    apiFetch('/api/v1/tasks?status=Open')
      .then((r) => r.ok ? r.json() : null)
      .then((data) => setTasks(data?.items ?? []))
    apiFetch('/api/v1/dashboard')
      .then((r) => r.ok ? r.json() : null)
      .then((data) => data && setDashboardData({
        completed_cases: data.completed_cases ?? 0,
        parts_listed: data.parts_listed ?? 0,
        declarations: data.declarations ?? 0,
        growth: data.growth ?? { percent: 0, period: 'Overall portfolio growth' },
      }))
    apiFetch('/api/v1/cases/20961/bom')
      .then((r) => r.ok ? r.json() : null)
      .then((data) => setBom(data))
    apiFetch('/api/v1/cases/20961/assessments')
      .then((r) => r.ok ? r.json() : null)
      .then((data) => setAssessments(data?.items ?? []))
    apiFetch('/api/v1/declarations')
      .then((r) => r.ok ? r.json() : null)
      .then((data) => setDeclarations(data?.items ?? []))
    Promise.all([
      apiFetch('/api/v1/sharepoint/documents').then((r) => r.ok ? r.json() : null),
      apiFetch('/api/v1/salesforce/cases').then((r) => r.ok ? r.json() : null),
      apiFetch('/api/v1/dataverse/cases').then((r) => r.ok ? r.json() : null),
    ]).then(([documents, salesforce, dataverse]) => {
      setIntegrationDocuments(documents?.items ?? [])
      setSalesforceCases(salesforce?.items ?? [])
      setDataverseCases(dataverse?.items ?? [])
      if (!documents || !salesforce || !dataverse) {
        setIntegrationError('One or more integration providers were unavailable.')
      }
    }).catch(() => setIntegrationError('Integration providers could not be reached.'))
  }, [isAuthenticated])

  const navItems = [
    [Home24Regular, 'Dashboard', '/dashboard'],
    [Apps24Regular, 'Cases', '/cases'],
    [Table24Regular, 'BOM', '/bom'],
    [DocumentTable24Regular, 'Declarations', '/declarations'],
    [ShieldTask24Regular, 'Evidence Review', '/evidence'],
    [Person24Regular, 'Suppliers', '/suppliers'],
    [Apps24Regular, 'Integrations', '/integrations'],
  ] as const

  const triggerPowerAutomate = async () => {
    setIntegrationError('')
    setFlowResult(null)
    try {
      const response = await apiFetch('/api/v1/power-automate/trigger', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          case_number: '20961',
          action: 'supplier-followup',
          idempotency_key: `SYN-FRONTEND-${Date.now()}`,
        }),
      })
      if (!response.ok) {
        setIntegrationError(`Power Automate trigger failed (${response.status}).`)
        return
      }
      const data = await response.json()
      setFlowResult({
        status: data.status,
        source: data.source,
        flow_run_id: data.flow_run_id ?? null,
      })
    } catch {
      setIntegrationError('Power Automate trigger could not be reached.')
    }
  }

  return (
    <div className={s.root}>
      <a className={s.skipLink} href="#main-content">Skip to main content</a>
      <nav className={s.nav} aria-label="Primary navigation">
        <div className={s.brand}><AccessibilityCheckmark24Regular /><span className={s.brandText}>Stewardship One</span></div>
        {navItems.map(([Icon, label, path]) => (
          <NavLink key={label} to={path} style={{ textDecoration: 'none' }}>
            {({ isActive }) => (
              <Button appearance="transparent" className={`${s.navButton} ${isActive ? s.activeNav : ''}`} icon={<Icon />}>
                <span className={s.navLabel}>{label}</span>
              </Button>
            )}
          </NavLink>
        ))}
      </nav>
      <div className={s.shell}>
        <header className={s.topbar}>
          <Input
            className={s.search}
            aria-label="Search stewardship data"
            contentBefore={<Search24Regular />}
            placeholder="Search case, FG, part or supplier"
            value={search}
            onChange={(_, d) => {
              setSearch(d.value)
              if (d.value.trim().length < 2) {
                setSearchResults([])
                return
              }
              apiFetch(`/api/v1/search?q=${encodeURIComponent(d.value.trim())}`)
                .then((r) => r.ok ? r.json() : null)
                .then((data) => setSearchResults(data?.items ?? []))
            }}
          />
          <div className={s.topActions}>
            <Toolbar><ToolbarButton aria-label="Export" icon={<ArrowDownload24Regular />} disabled /></Toolbar>
            {entraMode ? (
              isAuthenticated ? (
                <>
                  <Avatar name={activeAccount?.name ?? activeAccount?.username ?? 'Microsoft user'} size={32} />
                  <Button size="small" onClick={() => void signOut()}>Sign out</Button>
                </>
              ) : (
                <Button appearance="primary" size="small" onClick={() => void signIn()}>Sign in</Button>
              )
            ) : (
              <Avatar name="Alex Morgan" size={32} />
            )}
          </div>
        </header>
        <main className={s.content} id="main-content" tabIndex={-1} aria-busy={loading}>
          <div className={s.titleRow}>
            <div>
              <Text className={s.title}>{location.pathname === '/dashboard' ? 'Compliance Dashboard' : location.pathname.slice(1).replace(/(^|\/)([a-z])/g, (_match, _prefix, c: string) => c.toUpperCase())}</Text>
              <Body1>Product Stewardship workspace · Fully synthetic data</Body1>
            </div>
            <Button appearance="primary" icon={<Add24Regular />} disabled>New case</Button>
          </div>

          {searchResults.length > 0 && (
            <Card>
              <CardHeader header={<Text weight="semibold">Global search</Text>} />
              <table className={s.table}>
                <tbody>{searchResults.map((result) => (
                  <tr key={`${result.type}-${result.title}`}>
                    <td className={s.td}><span className={s.badge}>{result.type}</span></td>
                    <td className={s.td}><strong>{result.title}</strong></td>
                    <td className={s.td}>{result.subtitle}</td>
                  </tr>
                ))}</tbody>
              </table>
            </Card>
          )}

          {location.pathname === '/dashboard' ? (
          <>
          <section className={s.metrics}>
            {[
              ['Open cases', '2', 'All active cases'],
              ['In process', '2', 'Needs action'],
              ['Overdue', '1', 'Past follow-up date'],
              ['Pending reviews', '3', 'Evidence and decisions'],
            ].map(([label, value, detail]) => (
              <Card key={label} className={s.metric}>
                <Text>{label}</Text>
                <div className={s.metricValue}>{value}</div>
                <Text size={200}>{detail}</Text>
              </Card>
            ))}
          </section>

          <section className={s.grid}>
            <Card>
              <CardHeader header={<Text weight="semibold">Portfolio distribution</Text>} />
              {dashboardData ? (
                <div className={s.chartGrid}>
                  <div
                    aria-label={`Completed cases ${dashboardData.completed_cases}, parts listed ${dashboardData.parts_listed}, declarations ${dashboardData.declarations}`}
                    style={{
                      width: '180px',
                      height: '180px',
                      borderRadius: '50%',
                      background: (() => {
                        const total = dashboardData.completed_cases + dashboardData.parts_listed + dashboardData.declarations
                        if (total === 0) return '#e1e1e1'
                        const completedEnd = (dashboardData.completed_cases / total) * 100
                        const partsEnd = completedEnd + (dashboardData.parts_listed / total) * 100
                        return `conic-gradient(#256a9f 0 ${completedEnd}%, #55a868 ${completedEnd}% ${partsEnd}%, #d59b2d ${partsEnd}% 100%)`
                      })(),
                      position: 'relative',
                    }}
                  >
                    <div style={{ position: 'absolute', inset: '42px', borderRadius: '50%', background: 'white', display: 'grid', placeItems: 'center', textAlign: 'center' }}>
                      <div>
                        <div className={s.metricValue}>{dashboardData.completed_cases + dashboardData.parts_listed + dashboardData.declarations}</div>
                        <Text size={200}>Total records</Text>
                      </div>
                    </div>
                  </div>
                  <div className={s.chartLegend}>
                    <div className={s.chartLegendRow}>
                      <Text><span className={s.chartDot} style={{ background: '#256a9f' }} />Completed cases</Text>
                      <strong>{dashboardData.completed_cases}</strong>
                    </div>
                    <div className={s.chartLegendRow}>
                      <Text><span className={s.chartDot} style={{ background: '#55a868' }} />Parts listed</Text>
                      <strong>{dashboardData.parts_listed}</strong>
                    </div>
                    <div className={s.chartLegendRow}>
                      <Text><span className={s.chartDot} style={{ background: '#d59b2d' }} />Declarations</Text>
                      <strong>{dashboardData.declarations}</strong>
                    </div>
                  </div>
                </div>
              ) : <Spinner />}
            </Card>
            <Card>
              <CardHeader header={<Text weight="semibold">Overall Growth</Text>} />
              <div style={{ minHeight: '180px', display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
                <Text size={400} weight="semibold" style={{ fontSize: '36px', color: '#228b22' }}>
                  +{dashboardData?.growth.percent ?? 0}%
                </Text>
                <Text>{dashboardData?.growth.period ?? 'Overall portfolio growth'}</Text>
                <Text size={200}>Synthetic portfolio trend</Text>
              </div>
            </Card>
          </section>

          <section className={s.grid}>
            <Card>
              <CardHeader header={<Text weight="semibold">Active cases</Text>} action={<Button size="small">View all</Button>} />
              {loading ? <Spinner /> : (
                <table className={s.table}>
                  <thead><tr><th className={s.th}>Case</th><th className={s.th}>Customer</th><th className={s.th}>Stage</th><th className={s.th}>Owner</th><th className={s.th}>Updated</th></tr></thead>
                  <tbody>
                    {cases.filter((c) => !search || `${c.case_number} ${c.customer} ${c.finished_goods.join(' ')}`.toLowerCase().includes(search.toLowerCase())).map((c) => (
                      <tr key={c.case_number}>
                        <td className={s.td}><strong>{c.case_number}</strong></td>
                        <td className={s.td}>{c.customer}</td>
                        <td className={s.td}><span className={s.badge}>{c.stage}</span></td>
                        <td className={s.td}>{c.owner}</td>
                        <td className={s.td}>{c.updated_at}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Card>
            <Card>
              <CardHeader header={<Text weight="semibold">Action queue</Text>} />
              <div className={s.workItem}><div><Warning24Regular /> <strong>Review unresolved evidence</strong><br /><Text size={200}>Case 20961 · 3 items</Text></div><span className={s.badge} style={{ color: '#a4262c', backgroundColor: '#fde7e9' }}>Today</span></div>
              <div className={s.workItem}><div><Person24Regular /> <strong>Supplier follow-up</strong><br /><Text size={200}>Case 000245 · 1 request</Text></div><span className={s.badge}>Dec 30</span></div>
              <div className={s.workItem}><div><DocumentTable24Regular /> <strong>Tracker reconciliation</strong><br /><Text size={200}>Case 20961 · 4 changes</Text></div><span className={s.badge}>Draft</span></div>
            </Card>
          </section>

          <Card>
            <CardHeader header={<Text weight="semibold">Case 20961 · Regulation matrix</Text>} />
            <table className={s.table}>
              <thead><tr><th className={s.th}>Part</th><th className={s.th}>Regulation</th><th className={s.th}>Coverage</th><th className={s.th}>Conclusion</th><th className={s.th}>Review</th></tr></thead>
              <tbody>
                <MatrixRow part="SYN-COMP-100" regulation="RoHS" coverage="Exact-part declaration" conclusion="Compliant" review="Approved" />
                <MatrixRow part="SYN-COMP-100" regulation="REACH SVHC" coverage="Exact-part declaration" conclusion="Compliant" review="Approved" />
                <MatrixRow part="SYN-COMP-205" regulation="RoHS" coverage="Missing declaration" conclusion="Pending Review" review="Required" />
                <MatrixRow part="SYN-COMP-311" regulation="PFAS" coverage="Material-level evidence" conclusion="Pending Review" review="Required" />
              </tbody>
            </table>
          </Card>
          <Card>
            <CardHeader
              header={<Text weight="semibold">Certificate of Conformance</Text>}
              action={<Button size="small" disabled={!cocPreview?.eligible}>Issue certificate</Button>}
            />
            {cocPreview ? (
              <div style={{ padding: '12px 0' }}>
                <span className={cocPreview.eligible ? s.badge : s.badge}>
                  {cocPreview.eligible ? 'Eligible' : 'Blocked'}
                </span>
                <div style={{ marginTop: '10px' }}>
                  <Text>{cocPreview.reason}</Text>
                </div>
                {cocPreview.finished_goods.length > 0 && (
                  <Text size={200}>Finished goods: {cocPreview.finished_goods.join(', ')}</Text>
                )}
                {cocPreview.blocked_items.length > 0 && (
                  <Text size={200}>Unresolved evidence items: {cocPreview.blocked_items.length}</Text>
                )}
              </div>
            ) : <Spinner />}
          </Card>
          <Card>
            <CardHeader header={<Text weight="semibold">Supplier requests · Case 000245</Text>} />
            {supplierRequests.length ? (
              <table className={s.table}>
                <thead><tr><th className={s.th}>Supplier</th><th className={s.th}>Vendor</th><th className={s.th}>Part</th><th className={s.th}>Buyer</th><th className={s.th}>Due</th><th className={s.th}>Status</th></tr></thead>
                <tbody>
                  {supplierRequests.map((request) => (
                    <tr key={`${request.supplier}-${request.vendor_number}`}>
                      <td className={s.td}>{request.supplier}</td>
                      <td className={s.td}>{request.vendor_number}</td>
                      <td className={s.td}>{request.part}</td>
                      <td className={s.td}>{request.buyer}</td>
                      <td className={s.td}>{request.due_at}</td>
                      <td className={s.td}><span className={s.badge}>{request.status}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : <Text size={200}>No synthetic supplier requests.</Text>}
          </Card>
          <Card>
            <CardHeader header={<Text weight="semibold">Assigned tasks</Text>} />
            {tasks.length ? (
              <table className={s.table}>
                <thead><tr><th className={s.th}>Task</th><th className={s.th}>Case</th><th className={s.th}>Assignee</th><th className={s.th}>Due</th><th className={s.th}>Priority</th></tr></thead>
                <tbody>
                  {tasks.map((task) => (
                    <tr key={task.id}>
                      <td className={s.td}>{task.title}</td>
                      <td className={s.td}>{task.case_number}</td>
                      <td className={s.td}>{task.assignee}</td>
                      <td className={s.td}>{task.due_at}</td>
                      <td className={s.td}><span className={task.priority === 'High' ? s.badge : s.badge} style={task.priority === 'High' ? { color: '#a4262c', backgroundColor: '#fde7e9' } : undefined}>{task.priority}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : <Text size={200}>No open tasks.</Text>}
          </Card>
          </>
          ) : (
          <>
            {location.pathname === '/cases' && (
              <Card>
                <CardHeader header={<Text weight="semibold">Case register</Text>} />
                {loading ? <Spinner /> : (
                  <table className={s.table}>
                    <thead><tr><th className={s.th}>Case</th><th className={s.th}>Customer</th><th className={s.th}>Stage</th><th className={s.th}>Owner</th><th className={s.th}>Status</th></tr></thead>
                    <tbody>{cases.map((item) => (
                      <tr key={item.case_number}>
                        <td className={s.td}><strong>{item.case_number}</strong></td>
                        <td className={s.td}>{item.customer}</td>
                        <td className={s.td}>{item.stage}</td>
                        <td className={s.td}>{item.owner}</td>
                        <td className={s.td}><span className={s.badge}>{item.status}</span></td>
                      </tr>
                    ))}</tbody>
                  </table>
                )}
              </Card>
            )}
            {location.pathname === '/bom' && (
              <Card>
                <CardHeader header={<Text weight="semibold">BOM Explorer · Case 20961</Text>} />
                {bom ? (
                  <>
                    <Text size={200}>{bom.occurrences} occurrences · {bom.unique_parts} unique parts</Text>
                    <table className={s.table}>
                      <thead><tr><th className={s.th}>Level</th><th className={s.th}>Part</th><th className={s.th}>Revision</th><th className={s.th}>Quantity</th><th className={s.th}>Supplier</th><th className={s.th}>Status</th></tr></thead>
                      <tbody>{bom.items.map((item, index) => (
                        <tr key={`${item.part}-${item.level}-${index}`}>
                          <td className={s.td}>{item.level}</td>
                          <td className={s.td}><strong>{item.part}</strong><br /><Text size={200}>{item.description}</Text></td>
                          <td className={s.td}>{item.revision}</td>
                          <td className={s.td}>{item.quantity}</td>
                          <td className={s.td}>{item.supplier}</td>
                          <td className={s.td}><span className={s.badge}>{item.status}</span></td>
                        </tr>
                      ))}</tbody>
                    </table>
                  </>
                ) : <Spinner />}
              </Card>
            )}
            {location.pathname === '/declarations' && (
              <Card>
                <CardHeader header={<Text weight="semibold">Declaration library</Text>} />
                {declarations.length ? (
                  <table className={s.table}>
                    <thead><tr><th className={s.th}>Declaration</th><th className={s.th}>Type</th><th className={s.th}>Part</th><th className={s.th}>Supplier</th><th className={s.th}>Valid through</th><th className={s.th}>Status</th></tr></thead>
                    <tbody>{declarations.map((item) => (
                      <tr key={item.declaration_number}>
                        <td className={s.td}><strong>{item.declaration_number}</strong></td>
                        <td className={s.td}>{item.type}</td>
                        <td className={s.td}>{item.part} / {item.revision}</td>
                        <td className={s.td}>{item.supplier}</td>
                        <td className={s.td}>{item.valid_through}</td>
                        <td className={s.td}><span className={s.badge}>{item.status}</span></td>
                      </tr>
                    ))}</tbody>
                  </table>
                ) : <Spinner />}
              </Card>
            )}
            {location.pathname === '/evidence' && (
              <Card>
                <CardHeader header={<Text weight="semibold">Evidence review · Case 20961</Text>} />
                {assessments.length ? (
                  <table className={s.table}>
                    <thead><tr><th className={s.th}>Part</th><th className={s.th}>Regulation</th><th className={s.th}>Coverage</th><th className={s.th}>Conclusion</th><th className={s.th}>Review</th></tr></thead>
                    <tbody>{assessments.map((item) => (
                      <tr key={`${item.part}-${item.regulation}`}>
                        <td className={s.td}>{item.part}</td>
                        <td className={s.td}>{item.regulation}</td>
                        <td className={s.td}>{item.coverage}</td>
                        <td className={s.td}><span className={s.badge}>{item.status}</span></td>
                        <td className={s.td}>{item.review}</td>
                      </tr>
                    ))}</tbody>
                  </table>
                ) : <Spinner />}
              </Card>
            )}
            {location.pathname === '/suppliers' && (
              <Card>
                <CardHeader header={<Text weight="semibold">Supplier requests</Text>} />
                {supplierRequests.length ? (
                  <table className={s.table}>
                    <thead><tr><th className={s.th}>Supplier</th><th className={s.th}>Vendor</th><th className={s.th}>MAS LOC</th><th className={s.th}>Buyer</th><th className={s.th}>Part</th><th className={s.th}>Due</th><th className={s.th}>Status</th></tr></thead>
                    <tbody>{supplierRequests.map((request) => (
                      <tr key={`${request.supplier}-${request.vendor_number}`}>
                        <td className={s.td}>{request.supplier}</td>
                        <td className={s.td}>{request.vendor_number}</td>
                        <td className={s.td}>{request.mas_loc}</td>
                        <td className={s.td}>{request.buyer}</td>
                        <td className={s.td}>{request.part}</td>
                        <td className={s.td}>{request.due_at}</td>
                        <td className={s.td}><span className={s.badge}>{request.status}</span></td>
                      </tr>
                    ))}</tbody>
                  </table>
                ) : <Text size={200}>No synthetic supplier requests.</Text>}
              </Card>
            )}
            {location.pathname === '/integrations' && (
              <>
                {integrationError && (
                  <Card>
                    <CardHeader header={<Text weight="semibold">Integration status</Text>} />
                    <Text size={200} role="alert">{integrationError}</Text>
                  </Card>
                )}
                <Card>
                  <CardHeader header={<Text weight="semibold">SharePoint / Microsoft Graph documents</Text>} />
                  {integrationDocuments.length ? (
                    <table className={s.table}>
                      <thead><tr><th className={s.th}>Document</th><th className={s.th}>Source</th><th className={s.th}>ID</th></tr></thead>
                      <tbody>{integrationDocuments.map((document) => (
                        <tr key={document.id}>
                          <td className={s.td}><strong>{document.name}</strong></td>
                          <td className={s.td}><span className={s.badge}>{document.source}</span></td>
                          <td className={s.td}>{document.id}</td>
                        </tr>
                      ))}</tbody>
                    </table>
                  ) : <Spinner />}
                </Card>
                <Card>
                  <CardHeader header={<Text weight="semibold">Salesforce cases</Text>} />
                  {salesforceCases.length ? (
                    <table className={s.table}>
                      <thead><tr><th className={s.th}>Case</th><th className={s.th}>Customer</th><th className={s.th}>Status</th><th className={s.th}>Source</th></tr></thead>
                      <tbody>{salesforceCases.map((item) => (
                        <tr key={item.id}>
                          <td className={s.td}><strong>{item.case_number}</strong></td>
                          <td className={s.td}>{item.customer}</td>
                          <td className={s.td}><span className={s.badge}>{item.status}</span></td>
                          <td className={s.td}>{item.source}</td>
                        </tr>
                      ))}</tbody>
                    </table>
                  ) : <Spinner />}
                </Card>
                <Card>
                  <CardHeader header={<Text weight="semibold">Dataverse cases</Text>} />
                  {dataverseCases.length ? (
                    <table className={s.table}>
                      <thead><tr><th className={s.th}>Case</th><th className={s.th}>Customer</th><th className={s.th}>Status</th><th className={s.th}>Source</th></tr></thead>
                      <tbody>{dataverseCases.map((item) => (
                        <tr key={item.id}>
                          <td className={s.td}><strong>{item.case_number}</strong></td>
                          <td className={s.td}>{item.customer}</td>
                          <td className={s.td}><span className={s.badge}>{item.status}</span></td>
                          <td className={s.td}>{item.source}</td>
                        </tr>
                      ))}</tbody>
                    </table>
                  ) : <Spinner />}
                </Card>
                <Card>
                  <CardHeader
                    header={<Text weight="semibold">Power Automate</Text>}
                    action={<Button size="small" onClick={triggerPowerAutomate}>Trigger demo flow</Button>}
                  />
                  {flowResult ? (
                    <Text size={200} role="status" aria-live="polite">
                      {flowResult.status} · {flowResult.source}
                      {flowResult.flow_run_id ? ` · ${flowResult.flow_run_id}` : ''}
                    </Text>
                  ) : <Text size={200}>No flow triggered in this session.</Text>}
                </Card>
              </>
            )}
          </>
          )}
        </main>
      </div>
    </div>
  )
}

function MatrixRow({ part, regulation, coverage, conclusion, review }: { part: string; regulation: string; coverage: string; conclusion: string; review: string }) {
  const s = useStyles()
  return (
    <tr>
      <td className={s.td}>{part}</td>
      <td className={s.td}>{regulation}</td>
      <td className={s.td}>{coverage}</td>
      <td className={s.td}><span className={s.badge} style={conclusion === 'Pending Review' ? { color: '#a4262c', backgroundColor: '#fde7e9' } : undefined}>{conclusion}</span></td>
      <td className={s.td}>{review}</td>
    </tr>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<StewardshipApp />} />
        <Route path="/cases" element={<StewardshipApp />} />
        <Route path="/bom" element={<StewardshipApp />} />
        <Route path="/declarations" element={<StewardshipApp />} />
        <Route path="/evidence" element={<StewardshipApp />} />
        <Route path="/suppliers" element={<StewardshipApp />} />
        <Route path="/integrations" element={<StewardshipApp />} />
      </Routes>
    </BrowserRouter>
  )
}
