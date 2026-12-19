import { FormEvent, Fragment, useEffect, useRef, useState } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import type { IScannerControls } from '@zxing/browser'
import './trainer.css'

type User = { id: number; email: string; role: string; registered_at: string; full_name: string; avatar_data: string | null }
type AppSection = 'overview' | 'workouts' | 'progress' | 'checkin' | 'clients' | 'dashboard' | 'visits' | 'ml' | 'forecast' | 'account' | 'staff'
type Client = { id: number; full_name: string; goal: string; level: string; days_per_week: number; height_cm: number; weight_kg: number | null }
type MembershipType = { id: number; name: string; duration_days: number; price: number; is_active: boolean }
type Membership = { id: number; membership_type_id: number; start_date: string; end_date: string; status: string; renewed: boolean }
type MembershipTypeForm = { name: string; duration_days: number; price: number; is_active: boolean }
type ProfileForm = { height_cm: string; weight_kg: string; goal: string; level: string; days_per_week: string }
type WorkoutProgram = {
  id: number; name: string; goal: string; fitness_level: string; version: number; is_active: boolean
  workout_days: { id: number; day_of_week: number; title: string; workout_items: { id: number; sets: number; repetitions: number; rest_seconds: number; exercise: { id: number; name: string; muscle_group: string; difficulty: string; description: string } }[] }[]
  meal_plans: { id: number; calories: number; protein_grams: number; fat_grams: number; carbs_grams: number; menu_example: string }[]
}
type WorkoutCompletion = { id: number; client_id: number; program_id: number; workout_day_id: number; completed_on: string; logged_at: string }
type TrainingSchedule = { weekdays: number[]; is_saved: boolean }
type ProgressData = { weight_history: { id: number; measured_at: string; weight_kg: number; body_fat_percent: number | null }[]; completed_tasks: number; total_tasks: number; task_completion_percent: number; visits_count: number; visits_this_week: number }
type WeeklyTask = { id: number; title: string; description: string; is_completed: boolean; completed: boolean; week_start: string }
type PersonalTask = { id: number; title: string; description: string; due_date: string | null; priority: 'low' | 'normal' | 'high'; is_completed: boolean; created_at: string; completed_at: string | null }
type AdminClient = { id: number; full_name: string; email: string; birth_date: string; gender: string; height_cm: number; goal: string; level: string; days_per_week: number; membership: { id: number; name: string; start_date: string; end_date: string; status: string; renewed: boolean } | null; last_visit: { visited_at: string; duration_minutes: number } | null }
type AdminClientForm = { email: string; password: string; full_name: string; birth_date: string; gender: string; height_cm: string; goal: string; level: string; days_per_week: string }
type AdminClientPage = { items: AdminClient[]; total: number; limit: number; offset: number }
type DashboardSummary = { active_clients: number; active_memberships: number; monthly_revenue: number; average_visits: number; new_clients: number; renewals: number }
type AdminVisit = { id: number; client_id: number; visited_at: string; duration_minutes: number; created_by: number | null }
type DailyCheckinCode = { code: string; expires_at: string }
type ChurnRisk = { client_id: number; full_name: string; email: string; churn_probability: number; risk_level: 'low' | 'medium' | 'high'; risk_signals: string[]; recommendation: string }
type ClientSegment = { client_id: number; cluster_id: number; segment: string; visits_per_week: number; average_visit_duration_minutes: number; days_since_last_visit: number; client_tenure_days: number; renewal_count: number }
type ModelMetrics = { churn: { selected_model: string; train_rows: number; test_rows: number; models: Record<string, { accuracy: number; precision: number; recall: number; f1: number; roc_auc: number; confusion_matrix: number[][] }> } | null; segmentation: { clients: number; selected_k: number; selected_silhouette_score: number; candidate_metrics: { k: number; silhouette_score: number | null; inertia: number }[]; cluster_profiles: { cluster_id: number; segment: string; clients: number }[] } | null }
type ForecastData = { generated_at: string; history_start: string; history_end: string; history_days: number; validation_days: number; metrics: Record<'visits' | 'revenue', { mae: number; mape_percent: number | null; mape_nonzero_days: number }>; forecast: { date: string; visits: number; revenue: number }[] }
function extractCheckinCode(value: string): string | null {
  try { return new URL(value).searchParams.get('checkin') }
  catch { return /^\d{4}-\d{2}-\d{2}\.[\w-]+$/.test(value) ? value : null }
}





function readSectionFromHash(): AppSection {
  const section = window.location.hash.slice(1)
  const sections: AppSection[] = ['overview', 'workouts', 'progress', 'checkin', 'clients', 'dashboard', 'visits', 'ml', 'forecast', 'account', 'staff']
  return sections.includes(section as AppSection) ? section as AppSection : 'overview'
}

function localDateKey(value: Date): string {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`




}

async function api<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Authorization', `Bearer ${token}`)
  if (init.body) headers.set('Content-Type', 'application/json')
  const response = await fetch(path, { ...init, headers })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    const detail = typeof body.detail === 'string' ? body.detail : ''
    if (response.status === 401) throw new Error('Сессия завершилась. Войдите снова.')
    if (response.status === 403) {
      if (detail.includes('active membership')) throw new Error('Посещение не отмечено: для отметки нужен действующий абонемент.')
      if (detail === 'Client access required') throw new Error('QR-отметку может выполнить только клиент. Войдите в клиентский аккаунт.')
      if (detail === 'Administrator access required') throw new Error('Для этого действия нужна учётная запись администратора.')
      throw new Error('У вашей учётной записи нет прав для этого действия.')
    }
    if (response.status === 422) {
      if (detail.includes('Add a current body weight before generating a nutrition plan')) {
        throw new Error('Для программы нужен актуальный замер веса. Добавьте его в разделе «Прогресс», затем попробуйте снова.')
      }
      throw new Error('Проверьте введённые значения и допустимые диапазоны.')
    }
    throw new Error(detail || 'Не удалось выполнить запрос к серверу.')
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

const goalNames: Record<string, string> = { weight_loss: 'Снижение веса', muscle_gain: 'Набор мышц', endurance: 'Выносливость', maintenance: 'Поддержание формы' }
const levelNames: Record<string, string> = { beginner: 'Начинающий', intermediate: 'Средний', advanced: 'Продвинутый' }
const exampleMeals = [
  { time: '08:00', title: 'Завтрак', name: 'Овсяная миска с бананом', ingredients: [['Овсяные хлопья', 60], ['Греческий йогурт', 150], ['Банан', 100], ['Миндаль', 10]] },
  { time: '13:00', title: 'Обед', name: 'Курица с гречкой и овощами', ingredients: [['Куриное филе', 150], ['Гречка (сухая)', 70], ['Овощи', 150], ['Оливковое масло', 5]] },
  { time: '16:30', title: 'Перекус', name: 'Творог с ягодами', ingredients: [['Творог 5%', 150], ['Ягоды', 100], ['Мёд', 5]] },
  { time: '19:30', title: 'Ужин', name: 'Лосось с картофелем и салатом', ingredients: [['Филе лосося', 130], ['Картофель', 180], ['Листья салата', 80], ['Огурец', 80]] },
] as const
const emptyForm: MembershipTypeForm = { name: '', duration_days: 30, price: 5000, is_active: true }
const emptyProfileForm: ProfileForm = { height_cm: '', weight_kg: '', goal: 'maintenance', level: 'beginner', days_per_week: '3' }
const emptyAdminClientForm: AdminClientForm = { email: '', password: '', full_name: '', birth_date: '2000-01-01', gender: 'other', height_cm: '170', goal: 'maintenance', level: 'beginner', days_per_week: '3' }

type TrainerClient = { id: number; full_name: string; goal: string; level: string; days_per_week: number }
type TrainerSummary = { id: number; email: string; full_name: string; clients: TrainerClient[] }
type AssignableClient = TrainerClient & { email: string }
type AssistantAdvice = { client: TrainerClient; period_days: number; completed_workouts: number; expected_workouts: number; adherence_percent: number; gym_visits: number; latest_weight_kg: number | null; previous_weight_kg: number | null; signals: string[]; recommendation: string; disclaimer: string }

function TrainerPortal({ token, user, onLogout }: { token: string; user: User; onLogout: () => void }) {
  const [clients, setClients] = useState<TrainerClient[]>([])
  const [selected, setSelected] = useState('')
  const [query, setQuery] = useState('')
  const [advice, setAdvice] = useState<AssistantAdvice | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [clientLoading, setClientLoading] = useState(true)
  async function loadClients() {
    setError(''); setClientLoading(true)
    try {
      const result = await api<TrainerClient[]>('/trainer/clients', token)
      setClients(result)
      setSelected(current => result.some(client => String(client.id) === current) ? current : '')
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : 'Не удалось загрузить список клиентов.'
      setError(message.includes('JSON') || message.includes('Unexpected token')
        ? 'Сервер вернул страницу сайта вместо ответа API. Проверьте, что фронтенд обновлён с прокси /trainer, и перезапустите frontend.'
        : message)
    } finally { setClientLoading(false) }
  }
  useEffect(() => { void loadClients() }, [token])
  async function inspectClient(id: string) {
    setSelected(id); setAdvice(null); setError('')
    if (!id) return
    setLoading(true)
    try { setAdvice(await api<AssistantAdvice>(`/trainer/clients/${id}/assistant`, token)) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось подготовить рекомендации.') }
    finally { setLoading(false) }
  }
  const visibleClients = clients.filter(client => client.full_name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))
  const selectedClient = clients.find(client => String(client.id) === selected)
  return <div className="trainer-workspace"><header className="trainer-header"><div className="trainer-brand"><span className="trainer-brand-mark">G</span><span>GYMAI <span style={{ color: '#9dbb4c' }}>COACH</span></span></div><div className="trainer-header-meta"><span>{user.full_name}</span><button type="button" className="secondary-button" onClick={onLogout}>Выйти</button></div></header><main className="trainer-main"><div className="trainer-heading"><div><span className="eyebrow">РАБОЧЕЕ МЕСТО ТРЕНЕРА</span><h1>Помощник тренера <span className="wave">✳</span></h1><p>Следи за динамикой клиентов и выбирай следующий шаг.</p></div><span className="trainer-period">◷ &nbsp;АНАЛИЗ ЗА 28 ДНЕЙ</span></div>{error && <div className="trainer-notice" role="alert"><span>!</span><div><strong>Не удалось загрузить клиентов</strong>{error}<div><button className="trainer-refresh" onClick={() => void loadClients()}>Повторить запрос ↗</button></div></div></div>}<div className="trainer-layout"><aside className="trainer-client-panel"><div className="trainer-panel-head"><strong>Мои клиенты</strong><span className="trainer-count">{clients.length}</span></div><div className="trainer-search"><span>⌕</span><input aria-label="Поиск клиента" placeholder="Найти клиента" value={query} onChange={event => setQuery(event.target.value)}/></div>{clientLoading ? <div className="trainer-empty-list">Загружаем список клиентов…</div> : visibleClients.length ? <div className="trainer-client-list">{visibleClients.map(client => <button type="button" className={`trainer-client-option ${selected === String(client.id) ? 'selected' : ''}`} key={client.id} onClick={() => void inspectClient(String(client.id))}><span className="trainer-client-avatar">{client.full_name.trim().charAt(0).toUpperCase()}</span><span className="trainer-client-copy"><strong>{client.full_name}</strong><small>{goalNames[client.goal] ?? client.goal} · {levelNames[client.level] ?? client.level}</small></span><span className="trainer-client-chevron">›</span></button>)}</div> : <div className="trainer-empty-list">{query ? 'Совпадений не найдено. Попробуйте изменить запрос.' : 'Клиентов пока нет. Попросите администратора назначить вам клиентов.'}</div>}</aside><section className="trainer-content-panel">{!selectedClient ? <div className="trainer-welcome"><span className="trainer-welcome-icon">✳</span><h2>Выберите клиента</h2><p>Здесь появятся посещаемость, выполнение плана и подсказки, чтобы подготовиться к следующей встрече.</p></div> : <><div className="trainer-content-top"><span className="eyebrow">ПРОФИЛЬ КЛИЕНТА</span><h2>{selectedClient.full_name}</h2><p>{goalNames[selectedClient.goal] ?? selectedClient.goal} · {levelNames[selectedClient.level] ?? selectedClient.level} · план {selectedClient.days_per_week} дн. в неделю</p></div>{loading && <div className="trainer-loading">Готовим сводку клиента…</div>}{advice && <><div className="trainer-metric-grid"><div className="trainer-metric"><span>Тренировки за 28 дней</span><strong>{advice.completed_workouts}<small> / {advice.expected_workouts}</small></strong></div><div className="trainer-metric"><span>Выполнение плана</span><strong>{advice.adherence_percent}<small>%</small></strong></div><div className="trainer-metric"><span>Посещения зала</span><strong>{advice.gym_visits}</strong></div></div><div className="trainer-advice"><div className="trainer-advice-title"><span className="trainer-advice-icon">✳</span><strong>Рекомендация помощника</strong></div><p>{advice.recommendation}</p><div className="trainer-signals">{advice.signals.map((signal, index) => <span className="trainer-signal" key={index}>↗ &nbsp;{signal}</span>)}{advice.latest_weight_kg != null && <span className="trainer-signal">Вес: {advice.latest_weight_kg} кг{advice.previous_weight_kg != null ? ` · ранее ${advice.previous_weight_kg} кг` : ''}</span>}</div></div><p className="trainer-disclaimer">{advice.disclaimer}</p></>}{!loading && !advice && !error && <div className="trainer-loading">Сводка пока недоступна.</div>}</>}</section></div></main></div>
}

function AdminStaffPanel({ token }: { token: string }) {
  const [trainers, setTrainers] = useState<TrainerSummary[]>([])
  const [clients, setClients] = useState<AssignableClient[]>([])
  const [name, setName] = useState(''); const [email, setEmail] = useState(''); const [password, setPassword] = useState('')
  const [trainerId, setTrainerId] = useState(''); const [clientId, setClientId] = useState(''); const [clientSearch, setClientSearch] = useState(''); const [error, setError] = useState('')
  async function refresh() { try { const staff = await api<TrainerSummary[]>('/admin/trainers', token); setTrainers(staff); setTrainerId(current => current || (staff.length ? String(staff[0].id) : '')) } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось загрузить сотрудников.') } }
  useEffect(() => { void refresh() }, [token])
  useEffect(() => {
    let cancelled = false
    const timer = window.setTimeout(() => {
      const params = new URLSearchParams({ search: clientSearch.trim() })
      void api<AssignableClient[]>(`/admin/trainers/assignable-clients?${params}`, token)
        .then(items => { if (!cancelled) setClients(items) })
        .catch(reason => { if (!cancelled) setError(reason instanceof Error ? reason.message : 'Не удалось найти клиентов.') })
    }, 250)
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [token, clientSearch])
  async function create(event: FormEvent) { event.preventDefault(); setError(''); try { await api('/admin/trainers', token, { method: 'POST', body: JSON.stringify({ full_name: name, email, password }) }); setName(''); setEmail(''); setPassword(''); await refresh() } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось создать тренера.') } }
  async function assign(event: FormEvent) { event.preventDefault(); setError(''); try { await api(`/admin/trainers/${trainerId}/clients`, token, { method: 'POST', body: JSON.stringify({ client_id: Number(clientId) }) }); setClientId(''); setClientSearch(''); await refresh() } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось назначить клиента.') } }
  async function remove(tid: number, cid: number) { try { await api(`/admin/trainers/${tid}/clients/${cid}`, token, { method: 'DELETE' }); await refresh() } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось снять назначение.') } }
  return <section className="crm-clients"><div className="section-heading"><div><span className="eyebrow">РОЛИ И ДОСТУПЫ</span><h2>Тренеры и их клиенты.</h2></div></div>{error && <div className="notice" role="alert">{error}</div>}<form className="visit-form" onSubmit={create}><h3>Создать аккаунт тренера</h3><label>Имя</label><input value={name} onChange={e => setName(e.target.value)} required minLength={2}/><label>Электронная почта</label><input type="email" value={email} onChange={e => setEmail(e.target.value)} required/><label>Временный пароль</label><input type="password" minLength={8} value={password} onChange={e => setPassword(e.target.value)} required/><button className="primary-button">Создать аккаунт</button></form><form className="visit-form" onSubmit={assign}><h3>Назначить клиента тренеру</h3><label>Тренер</label><select value={trainerId} onChange={e => setTrainerId(e.target.value)} required><option value="">Выберите тренера</option>{trainers.map(t => <option key={t.id} value={t.id}>{t.full_name} · {t.email}</option>)}</select><label htmlFor="trainer-client-search">Найти клиента по имени или почте</label><input id="trainer-client-search" type="search" value={clientSearch} onChange={e => { setClientSearch(e.target.value); setClientId(''); setClients([]); setError('') }} placeholder="Например, Roma или roma@example.com" autoComplete="off"/><label>Клиент</label><select value={clientId} onChange={e => setClientId(e.target.value)} required><option value="">{clientSearch.trim() ? 'Выберите найденного клиента' : 'Начните вводить имя или почту'}</option>{clients.filter(c => !trainers.find(t => String(t.id) === trainerId)?.clients.some(assigned => assigned.id === c.id)).map(c => <option key={c.id} value={c.id}>{c.full_name} · {c.email}</option>)}</select>{clientSearch.trim() && clients.filter(c => !trainers.find(t => String(t.id) === trainerId)?.clients.some(assigned => assigned.id === c.id)).length === 0 && <small>Клиент не найден или уже назначен этому тренеру.</small>}<button className="primary-button" disabled={!trainerId || !clientId}>Назначить</button></form>{trainers.map(t => <article className="stat-card" key={t.id} style={{ marginTop: 20 }}><h3>{t.full_name}</h3><p>{t.email}</p>{t.clients.map(c => <p key={c.id}>{c.full_name} <button className="danger-button" onClick={() => void remove(t.id, c.id)}>Снять назначение</button></p>)}</article>)}</section>
}

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem('gymai_token') ?? '')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login')
  const [registerForm, setRegisterForm] = useState({ full_name: '', birth_date: '2000-01-01', gender: 'other', height_cm: '170', goal: 'maintenance', level: 'beginner', days_per_week: '3' })
  const [user, setUser] = useState<User | null>(null)
  const [client, setClient] = useState<Client | null>(null)
  const [membershipTypes, setMembershipTypes] = useState<MembershipType[]>([])
  const [myMemberships, setMyMemberships] = useState<Membership[]>([])
  const [purchasingId, setPurchasingId] = useState<number | null>(null)
  const [form, setForm] = useState<MembershipTypeForm>(emptyForm)
  const [profileForm, setProfileForm] = useState<ProfileForm>(emptyProfileForm)
  const [editingProfile, setEditingProfile] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [busy, setBusy] = useState(false)
  const [activeSection, setActiveSection] = useState<AppSection>(() => readSectionFromHash())
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [accountEditorOpen, setAccountEditorOpen] = useState(false)
  const [accountName, setAccountName] = useState('')
  const [accountCurrentPassword, setAccountCurrentPassword] = useState('')
  const [accountNewPassword, setAccountNewPassword] = useState('')
  const [accountAvatar, setAccountAvatar] = useState<string | null>(null)
  const [program, setProgram] = useState<WorkoutProgram | null>(null)
  const [programLoading, setProgramLoading] = useState(false)
  const [programError, setProgramError] = useState('')
  const [workoutCompletions, setWorkoutCompletions] = useState<WorkoutCompletion[]>([])
  const [workoutSavingDayId, setWorkoutSavingDayId] = useState<number | null>(null)
  const [trainingWeekdays, setTrainingWeekdays] = useState<number[]>([])
  const [savedTrainingWeekdays, setSavedTrainingWeekdays] = useState<number[]>([])
  const [trainingScheduleSaved, setTrainingScheduleSaved] = useState(false)
  const [selectedTrainingWeekday, setSelectedTrainingWeekday] = useState<number | null>(null)
  const [trainingScheduleSaving, setTrainingScheduleSaving] = useState(false)
  const [progress, setProgress] = useState<ProgressData | null>(null)
  const [weeklyTasks, setWeeklyTasks] = useState<WeeklyTask[]>([])
  const [personalTasks, setPersonalTasks] = useState<PersonalTask[]>([])
  const [personalTaskTitle, setPersonalTaskTitle] = useState('')
  const [personalTaskDescription, setPersonalTaskDescription] = useState('')
  const [personalTaskDueDate, setPersonalTaskDueDate] = useState('')
  const [personalTaskPriority, setPersonalTaskPriority] = useState<'low' | 'normal' | 'high'>('normal')
  const [editingPersonalTaskId, setEditingPersonalTaskId] = useState<number | null>(null)
  const [progressLoading, setProgressLoading] = useState(false)
  const [progressError, setProgressError] = useState('')
  const [metricWeight, setMetricWeight] = useState('')
  const [metricDate, setMetricDate] = useState(new Date().toISOString().slice(0, 10))
  const [adminClients, setAdminClients] = useState<AdminClientPage | null>(null)
  const [adminClientLoading, setAdminClientLoading] = useState(false)
  const [clientSearch, setClientSearch] = useState('')
  const [membershipFilter, setMembershipFilter] = useState('')
  const [goalFilter, setGoalFilter] = useState('')
  const [adminClientForm, setAdminClientForm] = useState<AdminClientForm>(emptyAdminClientForm)
  const [editingAdminClientId, setEditingAdminClientId] = useState<number | null>(null)
  const [clientFormOpen, setClientFormOpen] = useState(false)
  const [dashboardSummary, setDashboardSummary] = useState<DashboardSummary | null>(null)
  const [dashboardLoading, setDashboardLoading] = useState(false)
  const [dashboardError, setDashboardError] = useState('')
  const [adminVisits, setAdminVisits] = useState<AdminVisit[]>([])
  const [visitClients, setVisitClients] = useState<AdminClient[]>([])
  const [visitsLoading, setVisitsLoading] = useState(false)
  const [visitsError, setVisitsError] = useState('')
  const [dailyCheckinCode, setDailyCheckinCode] = useState<DailyCheckinCode | null>(null)
  const [checkinCodeError, setCheckinCodeError] = useState('')
  const [scannerActive, setScannerActive] = useState(false)
  const [scannerError, setScannerError] = useState('')
  const [scannerStatus, setScannerStatus] = useState('')
  const scannerVideo = useRef<HTMLVideoElement>(null)
  const restoredSectionToken = useRef('')
  const [visitClientId, setVisitClientId] = useState('')
  const [visitFilterClientId, setVisitFilterClientId] = useState('')
  const [visitDuration, setVisitDuration] = useState('60')
  const [visitDateTime, setVisitDateTime] = useState(() => {
    const localTime = new Date(Date.now() - new Date().getTimezoneOffset() * 60000)
    return localTime.toISOString().slice(0, 16)
  })
  const [mlTab, setMlTab] = useState<'churn' | 'segments' | 'metrics'>('churn')
  const [churnRows, setChurnRows] = useState<ChurnRisk[]>([])
  const [expandedChurnClientId, setExpandedChurnClientId] = useState<number | null>(null)
  const [segmentRows, setSegmentRows] = useState<ClientSegment[]>([])
  const [modelMetrics, setModelMetrics] = useState<ModelMetrics | null>(null)
  const [mlLoading, setMlLoading] = useState(false)
  const [churnError, setChurnError] = useState('')
  const [segmentError, setSegmentError] = useState('')
  const [metricsError, setMetricsError] = useState('')
  const [forecast, setForecast] = useState<ForecastData | null>(null)
  const [forecastLoading, setForecastLoading] = useState(false)
  const [forecastError, setForecastError] = useState('')
  const [forecastHorizon, setForecastHorizon] = useState<30 | 90 | 365>(90)
  const [forecastMetric, setForecastMetric] = useState<'visits' | 'revenue'>('visits')

  useEffect(() => {
    function syncSectionFromHash() {
      setActiveSection(readSectionFromHash())
    }
    window.addEventListener('hashchange', syncSectionFromHash)
    return () => window.removeEventListener('hashchange', syncSectionFromHash)
  }, [])

  useEffect(() => {
    const sectionHash = `#${activeSection}`
    if (window.location.hash !== sectionHash) window.location.hash = sectionHash
  }, [activeSection])

  async function loadMembershipTypes(accessToken = token) {
    const types = await api<MembershipType[]>('/membership-types', accessToken)
    setMembershipTypes(types)
  }

  async function submitScannedCheckin(code: string) {
    setScannerError(''); setScannerStatus(''); setError(''); setSuccess('')
    try {
      await api<AdminVisit>('/client/visits/check-in', token, { method: 'POST', body: JSON.stringify({ code }) })
      setScannerStatus('Посещение отмечено. Хорошей тренировки!')
      setSuccess('Посещение отмечено. Хорошей тренировки!')
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : ''
      const localized = message.includes('already been recorded')
        ? 'Сегодня посещение уже отмечено.'
        : message.includes('active membership')
          ? 'Для отметки нужен действующий абонемент.'
          : message.includes('expired or is invalid')
            ? 'QR-код устарел. Попросите администратора обновить его.'
            : message || 'Не удалось отметить посещение.'
      setScannerError(localized); setScannerStatus(localized); setError(localized)
    }
  }

  async function startCheckinScanner() {
    setScannerError(''); setScannerStatus('')
    if (!navigator.mediaDevices?.getUserMedia) {
      setScannerError('Для сканирования прямо здесь нужен HTTPS. Пока откройте стандартную Камеру iPhone и наведите на QR: ссылка откроет GymAI и автоматически отметит визит.')
      return
    }
    setScannerActive(true)
  }

  function stopCheckinScanner() {
    setScannerActive(false)
  }

  useEffect(() => {
    if (!scannerActive || activeSection !== 'checkin') return
    const video = scannerVideo.current
    if (!video) return
    let scanning = true
    let controls: IScannerControls | null = null
    void import('@zxing/browser').then(({ BrowserQRCodeReader }) => {
      if (!scanning) return null
      const reader = new BrowserQRCodeReader()
      return reader.decodeFromConstraints(
        { video: { facingMode: { ideal: 'environment' } }, audio: false },
        video,
        (result, _error, callbackControls) => {
          if (!scanning || !result) return
          const checkinCode = extractCheckinCode(result.getText())
          if (!checkinCode) {
            setScannerError('Это не QR-код GymAI. Наведите камеру на код, показанный администратором.')
            return
          }
          scanning = false
          callbackControls.stop()
          setScannerActive(false)
          void submitScannedCheckin(checkinCode)
        },
      )
    }).then(scannerControls => {
      if (!scannerControls) return
      controls = scannerControls
      if (!scanning) scannerControls.stop()
    }).catch(() => {
      if (scanning) setScannerError('Не удалось открыть камеру. Разрешите доступ в настройках браузера и попробуйте снова.')
    })
    return () => {
      scanning = false
      controls?.stop()
      setScannerActive(false)
    }
  }, [scannerActive, activeSection])

  useEffect(() => {
    if (!token) return
    let cancelled = false
    async function loadDashboard() {
      try {
        const currentUser = await api<User>('/auth/me', token)
        if (cancelled) return
        setUser(currentUser)
        setAccountName(currentUser.full_name)
        setAccountAvatar(currentUser.avatar_data)
        if (currentUser.role === 'admin') {
          const types = await api<MembershipType[]>('/membership-types', token)
          if (!cancelled) setMembershipTypes(types)
        } else if (currentUser.role === 'client') {
          const [profile, types, memberships] = await Promise.all([
            api<Client>('/client/profile', token),
            api<MembershipType[]>('/membership-types', token),
            api<Membership[]>('/memberships/me', token),
          ])
          if (!cancelled) {
            setClient(profile)
            setProfileForm({
              height_cm: String(profile.height_cm),
              weight_kg: profile.weight_kg == null ? '' : String(profile.weight_kg),
              goal: profile.goal,
              level: profile.level,
              days_per_week: String(profile.days_per_week),
            })
            setMembershipTypes(types)
            setMyMemberships(memberships)
          }
        }
      } catch (reason) {
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : 'Не удалось загрузить данные.')
          if (reason instanceof Error && reason.message.includes('Сессия')) signOut()
        }
      }
    }
    void loadDashboard()
    return () => { cancelled = true }
  }, [token])

  useEffect(() => {
    const code = new URLSearchParams(window.location.search).get('checkin')
    if (!token || !code) return
    let cancelled = false
    async function submitCheckin() {
      setError('')
      try {
        await api<AdminVisit>('/client/visits/check-in', token, {
          method: 'POST',
          body: JSON.stringify({ code }),
        })
        if (!cancelled) setSuccess('Посещение отмечено. Хорошей тренировки!')
      } catch (reason) {
        if (!cancelled) {
          const message = reason instanceof Error ? reason.message : ''
          setError(message.includes('already been recorded')
            ? 'Сегодня посещение уже отмечено.'
            : message.includes('active membership')
              ? 'Для отметки нужен действующий абонемент.'
              : message.includes('expired or is invalid')
                ? 'QR-код устарел. Попросите администратора обновить его.'
                : message || 'Не удалось отметить посещение.')
        }
      } finally {
        if (!cancelled) window.history.replaceState({}, '', `${window.location.pathname}${window.location.hash}`)
      }
    }
    void submitCheckin()
    return () => { cancelled = true }
  }, [token])

  useEffect(() => {
    if (activeSection !== 'visits') return
    const timer = window.setInterval(() => { void loadDailyCheckinCode() }, 60_000)
    return () => window.clearInterval(timer)
  }, [activeSection, token])

  async function signIn(event: FormEvent) {
    event.preventDefault(); setError(''); setBusy(true)
    try {
      const response = await fetch('/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) })
      const data = await response.json()
      if (!response.ok) throw new Error('Проверьте почту и пароль.')
      localStorage.setItem('gymai_token', data.access_token)
      setToken(data.access_token)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Ошибка соединения с сервером.') }
    finally { setBusy(false) }
  }

  async function register(event: FormEvent) {
    event.preventDefault(); setError(''); setBusy(true)
    try {
      const response = await fetch('/auth/register', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...registerForm, email, password, height_cm: Number(registerForm.height_cm), days_per_week: Number(registerForm.days_per_week) }),
      })
      const data = await response.json().catch(() => ({}))
      if (!response.ok) {
        if (response.status === 409) throw new Error('Аккаунт с такой почтой уже существует. Войдите или укажите другую почту.')
        if (response.status === 422) throw new Error('Проверьте данные профиля: заполните обязательные поля и выберите допустимые значения.')
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Не удалось создать аккаунт. Попробуйте ещё раз.')
      }
      localStorage.setItem('gymai_token', data.access_token)
      setToken(data.access_token)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Ошибка соединения с сервером.') }
    finally { setBusy(false) }
  }

  function signOut() {
    localStorage.removeItem('gymai_token'); setToken(''); setUser(null); setClient(null)
    restoredSectionToken.current = ''
    setMembershipTypes([]); setEditingId(null); setForm(emptyForm); setProfileForm(emptyProfileForm)
    setProgram(null); setActiveSection('overview'); setProgramError(''); setProgress(null); setWeeklyTasks([]); setPersonalTasks([])
    setMyMemberships([]); setPurchasingId(null); setEditingProfile(false); setError(''); setSuccess('')
  }



  function confirmSignOut() {
    if (window.confirm('Выйти из аккаунта?')) signOut()
  }

  async function saveAccount(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setSuccess('')
    try {
      const updated = await api<User>('/auth/account', token, { method: 'PUT', body: JSON.stringify({
        full_name: accountName.trim(), avatar_data: accountAvatar,
        ...(accountNewPassword ? { current_password: accountCurrentPassword, new_password: accountNewPassword } : {}),
      }) })
      setUser(updated)
      if (client) setClient({ ...client, full_name: updated.full_name })
      setAccountName(updated.full_name); setAccountAvatar(updated.avatar_data)
      setAccountCurrentPassword(''); setAccountNewPassword('')
      setSuccess('Настройки аккаунта сохранены.')
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось сохранить настройки аккаунта.') }
    finally { setBusy(false) }
  }

  async function selectAccountPhoto(file?: File) {
    if (!file) return
    if (!file.type.startsWith('image/')) { setError('Выберите файл изображения.'); return }
    const image = new Image()
    image.onload = () => {
      const canvas = document.createElement('canvas')
      const scale = Math.min(1, 480 / Math.max(image.width, image.height))
      canvas.width = Math.round(image.width * scale); canvas.height = Math.round(image.height * scale)
      canvas.getContext('2d')?.drawImage(image, 0, 0, canvas.width, canvas.height)
      setAccountAvatar(canvas.toDataURL('image/jpeg', 0.82)); setError('')
    }
    image.onerror = () => setError('Не удалось открыть это изображение.')
    image.src = URL.createObjectURL(file)
  }

  function startEdit(item: MembershipType) {
    setEditingId(item.id)
    setForm({ name: item.name, duration_days: item.duration_days, price: item.price, is_active: item.is_active })
    setError(''); setSuccess('')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  async function saveMembershipType(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setSuccess('')
    try {
      const path = editingId === null ? '/admin/membership-types' : `/admin/membership-types/${editingId}`
      const method = editingId === null ? 'POST' : 'PUT'
      await api<MembershipType>(path, token, { method, body: JSON.stringify(form) })
      await loadMembershipTypes()
      setSuccess(editingId === null ? 'Тип абонемента создан.' : 'Изменения сохранены.')
      setEditingId(null); setForm(emptyForm)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось сохранить тип абонемента.') }
    finally { setBusy(false) }
  }

  function startProfileEdit() {
    if (!client) return
    setProfileForm({
      height_cm: String(client.height_cm),
      weight_kg: client.weight_kg == null ? '' : String(client.weight_kg),
      goal: client.goal,
      level: client.level,
      days_per_week: String(client.days_per_week),
    })
    setEditingProfile(true); setError(''); setSuccess('')
  }

  async function saveProfile(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setSuccess('')
    const trainingFrequencyChanged = Number(profileForm.days_per_week) !== client?.days_per_week
    try {
      const updated = await api<Client>('/client/profile', token, {
        method: 'PUT',
        body: JSON.stringify({
          height_cm: Number(profileForm.height_cm),
          weight_kg: profileForm.weight_kg === '' ? null : Number(profileForm.weight_kg),
          goal: profileForm.goal,
          level: profileForm.level,
          days_per_week: Number(profileForm.days_per_week),
        }),
      })
      setClient(updated); setEditingProfile(false); setSuccess('Профиль обновлён.')
      if (trainingFrequencyChanged) setProgram(null)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось обновить профиль.') }
    finally { setBusy(false) }
  }

  async function purchaseMembership(type: MembershipType) {
    setPurchasingId(type.id); setError(''); setSuccess('')
    try {
      const purchased = await api<Membership>(`/memberships/purchase/${type.id}`, token, { method: 'POST' })
      setMyMemberships(current => [purchased, ...current.filter(item => item.id !== purchased.id)])
      setSuccess(`Абонемент «${type.name}» оформлен. Оплата в проекте демонстрационная.`)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось оформить абонемент.') }
    finally { setPurchasingId(null) }
  }

  async function loadProgram() {
    setProgramLoading(true); setProgramError('')
    try {
      const activeProgram = await api<WorkoutProgram>('/client/program', token)
      if (client && activeProgram.workout_days.length !== client.days_per_week) {
        setProgram(activeProgram)
        const recalculated = await api<WorkoutProgram>('/client/program/recalculate', token, { method: 'POST' })
        setProgram(recalculated)
      } else {
        setProgram(activeProgram)
      }
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : ''
      if (message.includes('Active program not found')) setProgram(null)
      else setProgramError(message || 'Не удалось загрузить программу.')
    } finally { setProgramLoading(false) }
  }

  async function openWorkouts() {
    setActiveSection('workouts'); setProgramError('')
    if ((!program || (client && program.workout_days.length !== client.days_per_week)) && !programLoading) await loadProgram()
    await Promise.all([loadWorkoutCompletions(), loadTrainingSchedule()])
    if (!progress && !progressLoading) await loadProgress()
  }

  async function loadTrainingSchedule() {
    try {
      const schedule = await api<TrainingSchedule>('/client/training-schedule', token)
      setTrainingWeekdays(schedule.weekdays)
      setTrainingScheduleSaved(schedule.is_saved)
      setSavedTrainingWeekdays(schedule.is_saved ? schedule.weekdays : [])
      const todayWeekday = ((new Date().getDay() + 6) % 7) + 1
      const suggestedWeekday = schedule.weekdays.find(day => day >= todayWeekday) ?? schedule.weekdays[0] ?? null
      setSelectedTrainingWeekday(current => current !== null && schedule.weekdays.includes(current) ? current : suggestedWeekday)
    } catch (reason) {
      setProgramError(reason instanceof Error ? reason.message : 'Не удалось загрузить расписание тренировок.')
    }
  }

  function toggleScheduledWeekday(weekday: number) {
    if (trainingScheduleSaved && new Date().getDay() !== 0) return
    if (trainingWeekdays.includes(weekday)) {
      const next = trainingWeekdays.filter(day => day !== weekday)
      setTrainingWeekdays(next)
      setSelectedTrainingWeekday(current => current === weekday ? next[0] ?? null : current)
      return
    }
    if (client && trainingWeekdays.length >= client.days_per_week) return
    const next = [...trainingWeekdays, weekday].sort((a, b) => a - b)
    setTrainingWeekdays(next)
    if (selectedTrainingWeekday === null) setSelectedTrainingWeekday(weekday)
  }

  async function saveTrainingSchedule() {
    if (!client || (trainingScheduleSaved && new Date().getDay() !== 0) || trainingWeekdays.length !== client.days_per_week) return
    setTrainingScheduleSaving(true); setProgramError('')
    try {
      const saved = await api<TrainingSchedule>('/client/training-schedule', token, {
        method: 'PUT', body: JSON.stringify({ weekdays: trainingWeekdays }),
      })
      setTrainingWeekdays(saved.weekdays); setSavedTrainingWeekdays(saved.weekdays); setTrainingScheduleSaved(saved.is_saved)
      setSelectedTrainingWeekday(current => current !== null && saved.weekdays.includes(current) ? current : saved.weekdays[0] ?? null)
      setSuccess('Расписание тренировок сохранено.')
    } catch (reason) {
      setProgramError(reason instanceof Error ? reason.message : 'Не удалось сохранить расписание тренировок.')
    } finally { setTrainingScheduleSaving(false) }
  }

  async function loadWorkoutCompletions() {
    try {
      setWorkoutCompletions(await api<WorkoutCompletion[]>('/client/workout-completions', token))
    } catch (reason) {
      setProgramError(reason instanceof Error ? reason.message : 'Не удалось загрузить отметки тренировок.')
    }
  }

  async function toggleWorkoutCompletion(dayId: number, completedOn: string) {
    const completed = workoutCompletions.some(item => item.workout_day_id === dayId && item.completed_on === completedOn)
    if (completed) return
    setWorkoutSavingDayId(dayId); setProgramError('')
    try {
      await api<void>(`/client/workout-days/${dayId}/completion`, token, {
        method: 'PATCH', body: JSON.stringify({ completed: true, completed_on: completedOn }),
      })
      await loadWorkoutCompletions()
      if (!completed) setSuccess('Тренировка отмечена. Отличная работа!')
    } catch (reason) {
      setProgramError(reason instanceof Error ? reason.message : 'Не удалось сохранить отметку тренировки.')
    } finally { setWorkoutSavingDayId(null) }
  }

async function adaptProgram(nextLevel: string) {
    if (!client || !program) return
    const previousLevel = client.level
    setProgramLoading(true); setProgramError(''); setError(''); setSuccess('')
    let profileUpdated = false
    try {
      const updatedClient = await api<Client>('/client/profile', token, {
        method: 'PUT', body: JSON.stringify({ level: nextLevel }),
      })
      profileUpdated = true
      setClient(updatedClient)
      setProfileForm(current => ({ ...current, level: nextLevel }))
      const updatedProgram = await api<WorkoutProgram>('/client/program/recalculate', token, { method: 'POST' })
      setProgram(updatedProgram)
      setSuccess('План адаптирован по результатам этой недели.')
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : 'Не удалось адаптировать программу.'
      if (profileUpdated) {
        try {
          const restoredClient = await api<Client>('/client/profile', token, {
            method: 'PUT', body: JSON.stringify({ level: previousLevel }),
          })
          setClient(restoredClient)
          setProfileForm(current => ({ ...current, level: previousLevel }))
        } catch {
          setProgramError(`${message} Уровень профиля обновлён, но вернуть прежнее значение не удалось.`)
          setProgramLoading(false)
          return
        }
      }
      setProgramError(message)
    } finally { setProgramLoading(false) }
  }

  async function loadProgress() {
    setProgressLoading(true); setProgressError('')
    try {
      const [summary, tasks, personal] = await Promise.all([
        api<ProgressData>('/client/progress', token),
        api<WeeklyTask[]>('/client/tasks', token),
        api<PersonalTask[]>('/client/personal-tasks', token),
      ])
      setProgress(summary); setWeeklyTasks(tasks); setPersonalTasks(personal)
    } catch (reason) { setProgressError(reason instanceof Error ? reason.message : 'Не удалось загрузить прогресс.') }
    finally { setProgressLoading(false) }
  }

  async function openProgress() {
    setActiveSection('progress')
    await loadProgress()
  }

  async function loadAdminClients(offset = 0, search = clientSearch, membershipStatus = membershipFilter, goal = goalFilter) {
    setAdminClientLoading(true); setError('')
    const query = new URLSearchParams({ limit: '20', offset: String(offset) })
    if (search.trim()) query.set('search', search.trim())
    if (membershipStatus) query.set('membership_status', membershipStatus)
    if (goal) query.set('goal', goal)
    try { setAdminClients(await api<AdminClientPage>(`/admin/clients?${query.toString()}`, token)) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось загрузить список клиентов.') }
    finally { setAdminClientLoading(false) }
  }

  async function openAdminClients() {
    setActiveSection('clients')
    await loadAdminClients(0)
  }

  function startCreateClient() {
    setAdminClientForm(emptyAdminClientForm); setEditingAdminClientId(null); setClientFormOpen(true); setError(''); setSuccess('')
  }

  function startEditClient(item: AdminClient) {
    setAdminClientForm({ email: item.email, password: '', full_name: item.full_name, birth_date: item.birth_date, gender: item.gender, height_cm: String(item.height_cm), goal: item.goal, level: item.level, days_per_week: String(item.days_per_week) })
    setEditingAdminClientId(item.id); setClientFormOpen(true); setError(''); setSuccess('')
  }

  async function saveAdminClient(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setSuccess('')
    const payload = { ...adminClientForm, email: adminClientForm.email.trim(), full_name: adminClientForm.full_name.trim(), height_cm: Number(adminClientForm.height_cm), days_per_week: Number(adminClientForm.days_per_week), ...(editingAdminClientId && !adminClientForm.password ? { password: undefined } : {}) }
    try {
      await api<AdminClient>(editingAdminClientId ? `/admin/clients/${editingAdminClientId}` : '/admin/clients', token, { method: editingAdminClientId ? 'PATCH' : 'POST', body: JSON.stringify(payload) })
      setClientFormOpen(false); setAdminClientForm(emptyAdminClientForm); setEditingAdminClientId(null)
      await loadAdminClients(editingAdminClientId ? (adminClients?.offset ?? 0) : 0)
      setSuccess(editingAdminClientId ? 'Данные клиента обновлены.' : 'Клиент добавлен.')
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось сохранить клиента.') }
    finally { setBusy(false) }
  }

  async function deleteAdminClient(item: AdminClient) {
    if (!window.confirm(`Удалить клиента «${item.full_name}»? Его абонементы, посещения и история оплат также будут удалены.`)) return
    setBusy(true); setError(''); setSuccess('')
    try {
      await api<void>(`/admin/clients/${item.id}`, token, { method: 'DELETE' })
      const currentOffset = adminClients?.offset ?? 0
      await loadAdminClients(Math.max(0, currentOffset - (adminClients?.items.length === 1 ? 20 : 0)))
      setSuccess('Клиент и связанные данные удалены.')
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось удалить клиента.') }
    finally { setBusy(false) }
  }

  async function openAdminDashboard() {
    setActiveSection('dashboard'); setDashboardLoading(true); setDashboardError('')
    try { setDashboardSummary(await api<DashboardSummary>('/admin/dashboard/summary', token)) }
    catch (reason) { setDashboardError(reason instanceof Error ? reason.message : 'Не удалось загрузить аналитику.') }
    finally { setDashboardLoading(false) }
  }

  async function loadAdminVisits(clientId = visitFilterClientId) {
    setVisitsLoading(true); setVisitsError('')
    const query = new URLSearchParams({ limit: '100', offset: '0' })
    if (clientId) query.set('client_id', clientId)
    try {
      const [visits, clientsPage] = await Promise.all([
        api<AdminVisit[]>(`/admin/visits?${query.toString()}`, token),
        api<AdminClientPage>('/admin/clients?limit=200&offset=0', token),
      ])
      setAdminVisits(visits); setVisitClients(clientsPage.items)
      if (!visitClientId && clientsPage.items[0]) setVisitClientId(String(clientsPage.items[0].id))
    } catch (reason) { setVisitsError(reason instanceof Error ? reason.message : 'Не удалось загрузить журнал посещений.') }
    finally { setVisitsLoading(false) }
    void loadDailyCheckinCode()
  }

  async function loadDailyCheckinCode() {
    setCheckinCodeError('')
    try { setDailyCheckinCode(await api<DailyCheckinCode>('/admin/visits/checkin-qr', token)) }
    catch (reason) { setCheckinCodeError(reason instanceof Error ? reason.message : 'Не удалось получить QR-код.') }
  }

  async function openAdminVisits() {
    setActiveSection('visits')
    await loadAdminVisits()
  }

  async function loadMlAnalytics() {
    setMlLoading(true); setChurnError(''); setSegmentError(''); setMetricsError('')
    const results = await Promise.allSettled([
      api<ChurnRisk[]>('/admin/analytics/churn-risk?limit=20', token),
      api<ClientSegment[]>('/admin/analytics/segments?limit=100', token),
      api<ModelMetrics>('/admin/analytics/model-metrics', token),
    ])
    if (results[0].status === 'fulfilled') setChurnRows(results[0].value)
    else setChurnError(results[0].reason instanceof Error ? results[0].reason.message : 'Не удалось загрузить риск оттока.')
    if (results[1].status === 'fulfilled') setSegmentRows(results[1].value)
    else setSegmentError(results[1].reason instanceof Error ? results[1].reason.message : 'Не удалось загрузить сегменты клиентов.')
    if (results[2].status === 'fulfilled') setModelMetrics(results[2].value)
    else setMetricsError(results[2].reason instanceof Error ? results[2].reason.message : 'Не удалось загрузить метрики моделей.')
    setMlLoading(false)
  }

  async function openMlAnalytics() {
    setActiveSection('ml')
    await loadMlAnalytics()
  }

  async function openForecast() {
    setActiveSection('forecast'); setForecastLoading(true); setForecastError('')
    try { setForecast(await api<ForecastData>('/admin/analytics/forecast', token)) }
    catch (reason) { setForecastError(reason instanceof Error ? reason.message : 'Не удалось загрузить прогноз.') }
    finally { setForecastLoading(false) }
  }

  useEffect(() => {
    if (!token || !user || restoredSectionToken.current === token) return
    restoredSectionToken.current = token
    if (user.role === 'trainer') {
      setActiveSection('overview')
    } else if (user.role === 'admin') {
      if (['workouts', 'progress', 'checkin'].includes(activeSection)) {
        setActiveSection('overview')
        return
      }
      if (activeSection === 'dashboard') void openAdminDashboard()
      else if (activeSection === 'clients') void openAdminClients()
      else if (activeSection === 'visits') void openAdminVisits()
      else if (activeSection === 'ml') void openMlAnalytics()
      else if (activeSection === 'forecast') void openForecast()
    } else if (['clients', 'dashboard', 'visits', 'ml', 'forecast'].includes(activeSection)) {
      setActiveSection('overview')
    } else if (activeSection === 'workouts') void openWorkouts()
    else if (activeSection === 'progress') void openProgress()
  }, [token, user])

  async function exportChurnRisk() {
    setChurnError('')
    try {
      const response = await fetch('/admin/analytics/churn-risk/export.csv', { headers: { Authorization: `Bearer ${token}` } })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(typeof body.detail === 'string' ? body.detail : 'Не удалось выгрузить список.')
      }
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = url; link.download = 'churn-risk.csv'; link.click()
      URL.revokeObjectURL(url)
    } catch (reason) { setChurnError(reason instanceof Error ? reason.message : 'Не удалось выгрузить список риска.') }
  }

  async function recordAdminVisit(event: FormEvent) {
    event.preventDefault(); setVisitsError('')
    if (!visitClientId) { setVisitsError('Сначала добавьте клиента в систему.'); return }
    setVisitsLoading(true)
    try {
      await api<AdminVisit>('/admin/visits', token, { method: 'POST', body: JSON.stringify({ client_id: Number(visitClientId), duration_minutes: Number(visitDuration), visited_at: new Date(visitDateTime).toISOString() }) })
      setSuccess('Посещение добавлено в журнал.')
      await loadAdminVisits()
    } catch (reason) { setVisitsError(reason instanceof Error ? reason.message : 'Не удалось зарегистрировать посещение.') }
    finally { setVisitsLoading(false) }
  }

  function submitClientFilters(event: FormEvent) {
    event.preventDefault()
    void loadAdminClients(0)
  }

  function changeClientPage(offset: number) {
    void loadAdminClients(offset)
  }

  async function saveBodyMetric(event: FormEvent) {
    event.preventDefault(); setProgressError(''); setBusy(true)
    try {
      await api('/body-metrics/me', token, { method: 'POST', body: JSON.stringify({ measured_at: metricDate, weight_kg: Number(metricWeight) }) })
      setMetricWeight(''); await loadProgress(); setSuccess('Замер веса добавлен.')
    } catch (reason) { setProgressError(reason instanceof Error ? reason.message : 'Не удалось сохранить замер.') }
    finally { setBusy(false) }
  }

  async function completeTask(taskId: number) {
    setProgressError('')
    try {
      await api<WeeklyTask>(`/client/tasks/${taskId}/complete`, token, { method: 'PATCH' })
      await loadProgress()
    } catch (reason) { setProgressError(reason instanceof Error ? reason.message : 'Не удалось обновить задачу.') }
  }

  function resetPersonalTaskForm() {
    setPersonalTaskTitle(''); setPersonalTaskDescription(''); setPersonalTaskDueDate(''); setPersonalTaskPriority('normal'); setEditingPersonalTaskId(null)
  }

  function editPersonalTask(task: PersonalTask) {
    setPersonalTaskTitle(task.title); setPersonalTaskDescription(task.description); setPersonalTaskDueDate(task.due_date ?? ''); setPersonalTaskPriority(task.priority); setEditingPersonalTaskId(task.id)
  }

  async function savePersonalTask(event: FormEvent) {
    event.preventDefault(); setBusy(true); setProgressError('')
    const payload = { title: personalTaskTitle.trim(), description: personalTaskDescription.trim(), due_date: personalTaskDueDate || null, priority: personalTaskPriority }
    try {
      await api<PersonalTask>(editingPersonalTaskId ? `/client/personal-tasks/${editingPersonalTaskId}` : '/client/personal-tasks', token, { method: editingPersonalTaskId ? 'PATCH' : 'POST', body: JSON.stringify(payload) })
      resetPersonalTaskForm(); await loadProgress()
    } catch (reason) { setProgressError(reason instanceof Error ? reason.message : 'Не удалось сохранить задачу.') }
    finally { setBusy(false) }
  }

  async function togglePersonalTask(task: PersonalTask) {
    try {
      await api<PersonalTask>(`/client/personal-tasks/${task.id}`, token, { method: 'PATCH', body: JSON.stringify({ is_completed: !task.is_completed }) })
      await loadProgress()
    } catch (reason) { setProgressError(reason instanceof Error ? reason.message : 'Не удалось обновить задачу.') }
  }

  async function deletePersonalTask(task: PersonalTask) {
    if (!window.confirm(`Удалить задачу «${task.title}»?`)) return
    try {
      await api<void>(`/client/personal-tasks/${task.id}`, token, { method: 'DELETE' })
      if (editingPersonalTaskId === task.id) resetPersonalTaskForm()
      await loadProgress()
    } catch (reason) { setProgressError(reason instanceof Error ? reason.message : 'Не удалось удалить задачу.') }
  }

  async function createProgram(recalculate = false) {
    setProgramLoading(true); setProgramError(''); setError('')
    try {
      const result = await api<WorkoutProgram>(`/client/program/${recalculate ? 'recalculate' : 'generate'}`, token, { method: 'POST' })
      setProgram(result); setSuccess(recalculate ? 'Программа обновлена по вашему профилю.' : 'Персональная программа готова.')
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : ''
      setProgramError(message || 'Не удалось создать программу.')
    } finally { setProgramLoading(false) }
  }

  const activeMembership = myMemberships.find(item => item.status === 'active' && item.end_date >= new Date().toISOString().slice(0, 10))
  const activeMembershipType = activeMembership && membershipTypes.find(item => item.id === activeMembership.membership_type_id)
  const today = new Date()
  const todayKey = localDateKey(today)
  const monday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - ((today.getDay() + 6) % 7))
  const weekStartKey = localDateKey(monday)
  const completionDates = workoutCompletions.map(item => item.completed_on)
  const uniqueCompletionDates = new Set(completionDates)
  const completedThisWeek = [...uniqueCompletionDates].filter(day => day >= weekStartKey && day <= todayKey).length
  const plannedWorkouts = client?.days_per_week ?? program?.workout_days.length ?? 0
  const weeklyGoalPercent = plannedWorkouts > 0 ? Math.min(100, Math.round(completedThisWeek / plannedWorkouts * 100)) : 0
  const workoutStreak = (() => {
    const cursor = new Date(today.getFullYear(), today.getMonth(), today.getDate())
    if (!uniqueCompletionDates.has(localDateKey(cursor))) cursor.setDate(cursor.getDate() - 1)
    let streak = 0
    while (uniqueCompletionDates.has(localDateKey(cursor))) { streak += 1; cursor.setDate(cursor.getDate() - 1) }
    return streak
  })()
  const lastFourWeeks = Array.from({ length: 4 }, (_, index) => {
    const start = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() - (3 - index) * 7)
    const startKey = localDateKey(start)
    const end = new Date(start.getFullYear(), start.getMonth(), start.getDate() + 7)
    const endKey = localDateKey(end)
    return { label: `${start.getDate()}.${String(start.getMonth() + 1).padStart(2, '0')}`, count: [...uniqueCompletionDates].filter(day => day >= startKey && day < endKey).length }
  })
  const maxWeeklyCompletions = Math.max(1, ...lastFourWeeks.map(week => week.count), plannedWorkouts)
  const nutritionPlan = program?.meal_plans[0]
  const mealScale = nutritionPlan ? Math.min(1.5, Math.max(0.7, nutritionPlan.calories / 2000)) : 1
  const weekdayLabels = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
  const orderedWorkoutDays = program?.workout_days.slice().sort((a, b) => a.day_of_week - b.day_of_week) ?? []
  const scheduledWorkouts = trainingWeekdays.map((weekday, index) => {
    const workoutDate = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + weekday - 1)
    return { weekday, date: localDateKey(workoutDate), plan: orderedWorkoutDays[index] }
  })
  const activeTrainingWeekday = selectedTrainingWeekday ?? trainingWeekdays[0] ?? null
  const selectedWorkout = scheduledWorkouts.find(item => item.weekday === activeTrainingWeekday)
  const selectedWorkoutDone = Boolean(selectedWorkout && uniqueCompletionDates.has(selectedWorkout.date))
  const canEditTrainingSchedule = !trainingScheduleSaved || today.getDay() === 0
const levelOrder = ['beginner', 'intermediate', 'advanced']
  const levelIndex = client ? levelOrder.indexOf(client.level) : -1
  const taskCompletion = progress?.task_completion_percent ?? null
  const programAdaptation = progress && progress.total_tasks > 0
    ? taskCompletion !== null && taskCompletion < 70 && levelIndex > 0
      ? { level: levelOrder[levelIndex - 1], title: 'Снизить сложность', detail: `На этой неделе выполнено ${taskCompletion}% заданий. Упростим план на один уровень.` }
      : taskCompletion === 100 && levelIndex >= 0 && levelIndex < levelOrder.length - 1
        ? { level: levelOrder[levelIndex + 1], title: 'Повысить сложность', detail: 'Все задания недели выполнены. Можно перейти к следующему уровню.' }
        : null
    : null

  if (!token) return <main className="login-shell"><section className="login-card"><div className="brand"><span className="brand-mark">G</span><span>GYM<span className="brand-ai">AI</span></span></div><p className="eyebrow">ЛИЧНЫЙ КАБИНЕТ</p><h1>{authMode === 'login' ? <>Сильнее<br />с каждым днём.</> : <>Начни свой<br />путь в GymAI.</>}</h1><p className="login-copy">{authMode === 'login' ? 'Тренировки, цели и прогресс — в одном месте.' : 'Создайте аккаунт, чтобы получить персональный план и отслеживать прогресс.'}</p><form onSubmit={authMode === 'login' ? signIn : register}><label htmlFor="email">Электронная почта</label><input id="email" type="email" autoComplete="email" placeholder="you@example.com" value={email} onChange={e => setEmail(e.target.value)} required />{authMode === 'register' && <><label htmlFor="register-name">Имя и фамилия</label><input id="register-name" autoComplete="name" minLength={2} maxLength={200} value={registerForm.full_name} onChange={e => setRegisterForm({ ...registerForm, full_name: e.target.value })} required /><div className="register-fields"><div><label htmlFor="register-birth-date">Дата рождения</label><input id="register-birth-date" type="date" max={new Date().toISOString().slice(0, 10)} value={registerForm.birth_date} onChange={e => setRegisterForm({ ...registerForm, birth_date: e.target.value })} required /></div><div><label htmlFor="register-gender">Пол</label><select id="register-gender" value={registerForm.gender} onChange={e => setRegisterForm({ ...registerForm, gender: e.target.value })}><option value="other">Не указывать</option><option value="female">Женский</option><option value="male">Мужской</option></select></div><div><label htmlFor="register-height">Рост, см</label><input id="register-height" type="number" min={120} max={230} value={registerForm.height_cm} onChange={e => setRegisterForm({ ...registerForm, height_cm: e.target.value })} required /></div><div><label htmlFor="register-goal">Цель</label><select id="register-goal" value={registerForm.goal} onChange={e => setRegisterForm({ ...registerForm, goal: e.target.value })}><option value="weight_loss">Снижение веса</option><option value="muscle_gain">Набор мышц</option><option value="endurance">Выносливость</option><option value="maintenance">Поддержание формы</option></select></div><div><label htmlFor="register-level">Уровень</label><select id="register-level" value={registerForm.level} onChange={e => setRegisterForm({ ...registerForm, level: e.target.value })}><option value="beginner">Начинающий</option><option value="intermediate">Средний</option><option value="advanced">Продвинутый</option></select></div><div><label htmlFor="register-days">Тренировок в неделю</label><input id="register-days" type="number" min={1} max={7} value={registerForm.days_per_week} onChange={e => setRegisterForm({ ...registerForm, days_per_week: e.target.value })} required /></div></div></>}<label htmlFor="password">Пароль</label><input id="password" type="password" autoComplete={authMode === 'login' ? 'current-password' : 'new-password'} minLength={authMode === 'register' ? 8 : undefined} maxLength={128} placeholder="Введите пароль" value={password} onChange={e => setPassword(e.target.value)} required />{error && <p className="error" role="alert">{error}</p>}<button className="primary-button" disabled={busy}>{busy ? (authMode === 'login' ? 'Входим…' : 'Создаём аккаунт…') : authMode === 'login' ? 'Войти в кабинет' : 'Создать аккаунт'} <span>↗</span></button></form><p className="login-foot">{authMode === 'login' ? 'Войдите с аккаунтом клиента или администратора.' : 'Уже есть аккаунт?'} <button type="button" className="auth-mode-button" onClick={() => { setAuthMode(authMode === 'login' ? 'register' : 'login'); setError('') }}>{authMode === 'login' ? 'Создать аккаунт клиента' : 'Войти'}</button></p></section><aside className="login-art"><div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/><div className="art-caption"><span className="live-dot"/> ТВОЙ ПУТЬ НАЧИНАЕТСЯ ЗДЕСЬ</div><div className="art-stat"><span>01</span><div><strong>Цель задаёт направление</strong><small>Планируй. Тренируйся. Расти.</small></div><span className="art-arrow">↗</span></div><div className="art-figure">G<span>.</span></div></aside></main>

  if (user?.role === 'trainer') return <TrainerPortal token={token} user={user} onLogout={signOut} />
  const isAdmin = user?.role === 'admin'
  return <div className="app-shell"><aside className="sidebar"><div className="brand"><span className="brand-mark">G</span><span>GYM<span className="brand-ai">AI</span></span></div><button type="button" className="mobile-menu-trigger" aria-label="Открыть разделы" aria-expanded={mobileMenuOpen} onClick={() => setMobileMenuOpen(open => !open)}>⋮</button><nav className={`nav-list ${mobileMenuOpen ? 'mobile-open' : ''}`} onClick={() => setMobileMenuOpen(false)}><p className="nav-label">МЕНЮ</p><button className={`nav-item ${activeSection === 'overview' ? 'active' : ''}`} onClick={() => setActiveSection('overview')}><span>▦</span>{isAdmin ? 'Абонементы' : 'Обзор'}</button>{isAdmin && <><button className={`nav-item ${activeSection === 'dashboard' ? 'active' : ''}`} onClick={openAdminDashboard}><span>▤</span> Аналитика</button><button className={`nav-item ${activeSection === 'clients' ? 'active' : ''}`} onClick={openAdminClients}><span>♙</span> Клиенты</button><button className={`nav-item ${activeSection === 'visits' ? 'active' : ''}`} onClick={openAdminVisits}><span>◷</span> Посещения</button><button className={`nav-item ${activeSection === 'ml' ? 'active' : ''}`} onClick={openMlAnalytics}><span>⌁</span> ML-аналитика</button><button className={`nav-item ${activeSection === 'forecast' ? 'active' : ''}`} onClick={openForecast}><span>↗</span> Прогноз</button></>}{isAdmin && <button className={`nav-item ${activeSection === 'staff' ? 'active' : ''}`} onClick={() => setActiveSection('staff')}><span>♙</span> Роли и доступы</button>}{!isAdmin && user?.role === 'client' && <><button className={activeSection === 'checkin' ? 'nav-item active' : 'nav-item'} onClick={() => setActiveSection('checkin')}><span>▣</span>Отметить визит</button><button className={`nav-item ${activeSection === 'workouts' ? 'active' : ''}`} onClick={openWorkouts}><span>◷</span> Тренировки</button><button className={`nav-item ${activeSection === 'progress' ? 'active' : ''}`} onClick={openProgress}><span>⌁</span> Прогресс</button></>} <button type="button" className="nav-item mobile-account-nav" onClick={() => setActiveSection('account')}><span>&#9881;</span>{'\u041b\u0438\u0447\u043d\u044b\u0439 \u043a\u0430\u0431\u0438\u043d\u0435\u0442'}</button></nav><div className="sidebar-bottom"><div className="help-card"><span className="help-icon">✳</span><strong>{isAdmin ? 'Управляйте предложением' : 'Твой темп —'}<br />{isAdmin ? 'зала' : 'твой результат'}</strong><p>{isAdmin ? 'Создавайте и обновляйте абонементы.' : 'Регулярность важнее идеала.'}</p></div><button className="profile-mini" onClick={() => setActiveSection('account')}><span className="avatar">{accountAvatar ? <img src={accountAvatar} alt="Profile" /> : (accountName?.[0] ?? "G")}</span><span><strong>{accountName || (isAdmin ? 'Администратор' : client?.full_name ?? 'Участник GymAI')}</strong><small>Настройки аккаунта</small></span><span className="logout">↗</span></button></div></aside><main className="dashboard"><header className="topbar"><div><span className="breadcrumb">GYMAI <span>/</span> {isAdmin ? 'АДМИНИСТРИРОВАНИЕ' : 'ЛИЧНЫЙ КАБИНЕТ'}</span><h1>{isAdmin ? 'Управление абонементами' : `Добро пожаловать${client ? `, ${client.full_name.split(' ')[0]}` : ''}`} <span className="wave">✳</span></h1></div><div className="top-actions"><span className="today"><span className="live-dot"/> {isAdmin ? 'ПАНЕЛЬ АДМИНИСТРАТОРА' : 'ВАШ ПРОФИЛЬ'}</span><button type="button" className="avatar avatar-top avatar-top-button" aria-label={'\u041e\u0442\u043a\u0440\u044b\u0442\u044c \u043b\u0438\u0447\u043d\u044b\u0439 \u043a\u0430\u0431\u0438\u043d\u0435\u0442'} onClick={() => setActiveSection('account')}>{accountAvatar ? <img src={accountAvatar} alt="Profile" /> : (accountName?.[0] ?? "G")}</button></div></header>
    {error && <div className="notice" role="alert">{error}</div>}{success && <div className="success-notice" role="status">{success}</div>}
    {isAdmin ? <>
      {activeSection === 'overview' && <>
      <section className="admin-intro"><span className="pill"><span className="live-dot"/> ПАНЕЛЬ АДМИНИСТРАТОРА</span><h2>Предложения вашего зала.</h2><p>Создавайте типы абонементов, меняйте условия и управляйте их доступностью для клиентов.</p><div className="admin-count"><strong>{membershipTypes.length}</strong><span>типов абонементов</span></div></section>
      <div className="admin-layout"><section className="admin-form-card"><div className="section-heading compact"><div><span className="eyebrow">{editingId === null ? 'НОВОЕ ПРЕДЛОЖЕНИЕ' : `РЕДАКТИРОВАНИЕ · №${editingId}`}</span><h2>{editingId === null ? 'Создать абонемент' : 'Изменить абонемент'}</h2></div></div><form className="membership-form" onSubmit={saveMembershipType}><label htmlFor="membership-name">Название</label><input id="membership-name" minLength={2} maxLength={80} value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="Например, Стандарт" required /><div className="form-row"><div><label htmlFor="membership-duration">Срок, дней</label><input id="membership-duration" type="number" min={1} max={3650} step={1} value={form.duration_days} onChange={e => setForm({ ...form, duration_days: Number(e.target.value) })} required /></div><div><label htmlFor="membership-price">Цена, сом</label><input id="membership-price" type="number" min={0.01} step="0.01" value={form.price} onChange={e => setForm({ ...form, price: Number(e.target.value) })} required /></div></div><label className="active-toggle"><input type="checkbox" checked={form.is_active} onChange={e => setForm({ ...form, is_active: e.target.checked })} /><span><strong>Показывать клиентам</strong><small>Неактивный тип останется в списке администратора.</small></span></label><div className="form-actions"><button className="primary-button" disabled={busy}>{busy ? 'Сохраняем…' : editingId === null ? 'Создать тип' : 'Сохранить изменения'} <span>↗</span></button>{editingId !== null && <button type="button" className="secondary-button" onClick={() => { setEditingId(null); setForm(emptyForm); setError('') }}>Отмена</button>}</div></form></section>
        <section className="admin-list"><div className="section-heading compact"><div><span className="eyebrow">КАТАЛОГ</span><h2>Типы абонементов</h2></div><span className="section-count">{membershipTypes.length} ВСЕГО</span></div>{membershipTypes.length === 0 ? <div className="empty-state">Типов пока нет. Создайте первый абонемент.</div> : <div className="membership-list">{membershipTypes.map(item => <article className="membership-row" key={item.id}><div className="membership-badge">{item.duration_days}<small>дн.</small></div><div className="membership-info"><strong>{item.name}</strong><span>{item.duration_days} дней · {item.price.toLocaleString('ru-RU')} сом</span></div><span className={`status-chip ${item.is_active ? 'status-active' : 'status-inactive'}`}>{item.is_active ? 'Активен' : 'Скрыт'}</span><button className="edit-button" onClick={() => startEdit(item)} aria-label={`Изменить ${item.name}`}>Изменить <span>↗</span></button></article>)}</div>}</section></div>
      </>}
      {activeSection === 'dashboard' && <section className="admin-dashboard">
        <div className="section-heading"><div><span className="eyebrow">ОБЗОР ЗАЛА</span><h2>Цифры месяца.</h2></div><button className="secondary-button" onClick={openAdminDashboard} disabled={dashboardLoading}>{dashboardLoading ? 'Обновляем…' : 'Обновить данные'}</button></div>
        {dashboardError && <div className="notice" role="alert">{dashboardError}</div>}
        {dashboardLoading || !dashboardSummary ? <div className="empty-state">Загружаем аналитику зала…</div> : <>
          <div className="admin-summary-grid"><article className="summary-card summary-highlight"><span className="summary-icon">♙</span><span className="eyebrow">АКТИВНЫЕ КЛИЕНТЫ</span><strong>{dashboardSummary.active_clients}</strong><small>с действующим абонементом</small></article><article className="summary-card"><span className="summary-icon">▤</span><span className="eyebrow">АБОНЕМЕНТЫ</span><strong>{dashboardSummary.active_memberships}</strong><small>активно сейчас</small></article><article className="summary-card"><span className="summary-icon">↗</span><span className="eyebrow">ВЫРУЧКА ЗА МЕСЯЦ</span><strong>{dashboardSummary.monthly_revenue.toLocaleString('ru-RU', { maximumFractionDigits: 0 })}<small> сом</small></strong><small>по зарегистрированным оплатам</small></article><article className="summary-card"><span className="summary-icon">◷</span><span className="eyebrow">ПОСЕЩАЕМОСТЬ</span><strong>{dashboardSummary.average_visits}</strong><small>визита на активного клиента в среднем</small></article><article className="summary-card"><span className="summary-icon">＋</span><span className="eyebrow">НОВЫЕ КЛИЕНТЫ</span><strong>{dashboardSummary.new_clients}</strong><small>зарегистрировались в этом месяце</small></article><article className="summary-card"><span className="summary-icon">✓</span><span className="eyebrow">ПРОДЛЕНИЯ</span><strong>{dashboardSummary.renewals}</strong><small>абонементов продлено в этом месяце</small></article></div>
          <div className="analytics-footnote"><span className="live-dot"/> Данные обновлены по текущей базе GymAI. Выручка включает только оплаты, зарегистрированные в системе.</div>
        </>}
      </section>}
      {activeSection === 'visits' && <section className="visits-page">
        <div className="section-heading"><div><span className="eyebrow">CRM · ЖУРНАЛ</span><h2>Посещения зала.</h2></div><span className="section-count">ПОСЛЕДНИЕ {adminVisits.length}</span></div>
        {visitsError && <div className="notice" role="alert">{visitsError}</div>}
        <section className="checkin-qr-card"><div className="checkin-qr-copy"><span className="eyebrow">ОТМЕТКА ПО QR-КОДУ</span><h3>Покажите код у входа.</h3><p>Клиент сканирует QR камерой телефона. Если он вошёл в GymAI и у него есть действующий абонемент, посещение отметится автоматически.</p><small>{dailyCheckinCode ? `Код действует до ${new Date(dailyCheckinCode.expires_at).toLocaleString('ru-RU', { hour: '2-digit', minute: '2-digit', day: 'numeric', month: 'long' })}` : 'Код обновляется каждый день.'}</small><small>Для сканирования телефоном откройте GymAI по сетевому адресу компьютера, а не через localhost.</small><button className="secondary-button" onClick={loadDailyCheckinCode} disabled={!dailyCheckinCode && Boolean(checkinCodeError)}>Обновить код</button>{checkinCodeError && <span className="checkin-qr-error" role="alert">Не удалось загрузить QR-код: {checkinCodeError}</span>}</div><div className="checkin-qr-image">{dailyCheckinCode ? <QRCodeSVG value={`${window.location.origin}${window.location.pathname}?checkin=${encodeURIComponent(dailyCheckinCode.code)}`} size={220} level="M" includeMargin aria-label="Ежедневный QR-код отметки посещения"/> : <div className="qr-placeholder">{checkinCodeError ? 'QR-код недоступен' : 'Загружаем код…'}</div>}</div></section>
        <div className="visits-layout"><section className="visit-form-card"><div className="section-heading compact"><div><span className="eyebrow">НОВАЯ ЗАПИСЬ</span><h3>Отметить визит.</h3></div></div><form className="visit-form" onSubmit={recordAdminVisit}><label htmlFor="visit-client">Клиент</label><select id="visit-client" value={visitClientId} onChange={event => setVisitClientId(event.target.value)} required><option value="">Выберите клиента</option>{visitClients.map(item => <option key={item.id} value={item.id}>{item.full_name} · {item.email}</option>)}</select><label htmlFor="visit-datetime">Дата и время</label><input id="visit-datetime" type="datetime-local" value={visitDateTime} onChange={event => setVisitDateTime(event.target.value)} required/><label htmlFor="visit-duration">Длительность, минут</label><input id="visit-duration" type="number" min="1" max="600" step="1" value={visitDuration} onChange={event => setVisitDuration(event.target.value)} required/><button className="primary-button" disabled={visitsLoading || visitClients.length === 0}>{visitsLoading ? 'Сохраняем…' : 'Зарегистрировать визит'} <span>↗</span></button>{visitClients.length === 0 && !visitsLoading && <small>Добавьте клиента, чтобы внести посещение.</small>}</form></section>
          <section className="visit-list-card"><div className="section-heading compact"><div><span className="eyebrow">ИСТОРИЯ ПОСЕЩЕНИЙ</span><h3>Последние визиты.</h3></div><form className="visit-filter" onSubmit={event => { event.preventDefault(); void loadAdminVisits(visitFilterClientId) }}><select aria-label="Фильтр по клиенту" value={visitFilterClientId} onChange={event => setVisitFilterClientId(event.target.value)}><option value="">Все клиенты</option>{visitClients.map(item => <option key={item.id} value={item.id}>{item.full_name}</option>)}</select><button className="secondary-button" disabled={visitsLoading}>Фильтр</button></form></div>
            {visitsLoading ? <div className="empty-state">Загружаем журнал…</div> : adminVisits.length === 0 ? <div className="crm-empty">Посещений пока нет.</div> : <div className="visit-list">{adminVisits.map(visit => { const client = visitClients.find(item => item.id === visit.client_id); return <article className="visit-row" key={visit.id}><span className="visit-icon">◷</span><div className="visit-client"><strong>{client?.full_name ?? `Клиент #${visit.client_id}`}</strong><small>{client?.email ?? ''}</small></div><div className="visit-time"><strong>{new Date(visit.visited_at).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short', year: 'numeric' })}</strong><small>{new Date(visit.visited_at).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })}</small></div><span className="visit-duration">{visit.duration_minutes} мин.</span></article>})}</div>}
            {adminVisits.length === 100 && <small className="visit-limit-note">Показаны последние 100 записей.</small>}
          </section></div>
      </section>}
      {activeSection === 'ml' && <section className="ml-page">
        <div className="section-heading"><div><span className="eyebrow">МАШИННОЕ ОБУЧЕНИЕ</span><h2>Аналитика клиентов.</h2></div><button className="secondary-button" onClick={openMlAnalytics} disabled={mlLoading}>{mlLoading ? 'Обновляем…' : 'Обновить'}</button></div>
        <div className="ml-tabs" role="tablist" aria-label="Разделы ML-аналитики"><button className={mlTab === 'churn' ? 'active' : ''} onClick={() => setMlTab('churn')}>Риск оттока</button><button className={mlTab === 'segments' ? 'active' : ''} onClick={() => setMlTab('segments')}>Сегменты</button><button className={mlTab === 'metrics' ? 'active' : ''} onClick={() => setMlTab('metrics')}>Метрики моделей</button></div>
        {mlTab === 'churn' && <section className="ml-panel">
          <div className="section-heading compact"><div><span className="eyebrow">АГЕНТ УДЕРЖАНИЯ · АКТИВНЫЕ АБОНЕМЕНТЫ</span><h3>Кому нужна поддержка.</h3></div><button className="secondary-button" onClick={exportChurnRisk} disabled={mlLoading || churnRows.length === 0}>Экспорт CSV</button></div>
          <div className="retention-agent-note"><span className="summary-icon">✳</span><p>Модель оценивает риск, агент показывает заметные сигналы и предлагает сотруднику следующий шаг. Рекомендации не отправляются клиенту автоматически.</p></div>
          {churnError ? <div className="ml-artifact-error"><strong>Модель оттока недоступна</strong><p>{churnError}</p><small>Подготовьте данные и обучите модель командами из README: prepare_churn_dataset.py, затем train_churn_model.py.</small></div> : mlLoading ? <div className="empty-state">Загружаем оценки риска…</div> : churnRows.length === 0 ? <div className="crm-empty">Нет клиентов с активным абонементом для оценки.</div> : <div className="crm-table-wrap"><table className="crm-table retention-table"><thead><tr><th>Клиент</th><th>Вероятность оттока</th><th>Уровень риска</th><th>План</th></tr></thead><tbody>{churnRows.map(row => <Fragment key={row.client_id}>
            <tr key={row.client_id}><td><strong>{row.full_name}</strong><small>{row.email}</small></td><td><div className="risk-meter"><i style={{ width: `${Math.round(row.churn_probability * 100)}%` }}/><strong>{Math.round(row.churn_probability * 100)}%</strong></div></td><td><span className={`risk-label ${row.risk_level === 'high' ? 'risk-high' : row.risk_level === 'medium' ? 'risk-medium' : 'risk-low'}`}>{row.risk_level === 'high' ? 'Высокий' : row.risk_level === 'medium' ? 'Средний' : 'Низкий'}</span></td><td><button className="secondary-button retention-detail-button" aria-expanded={expandedChurnClientId === row.client_id} onClick={() => setExpandedChurnClientId(expandedChurnClientId === row.client_id ? null : row.client_id)}>{expandedChurnClientId === row.client_id ? 'Скрыть' : 'План действий'}</button></td></tr>
            {expandedChurnClientId === row.client_id && <tr className="retention-detail-row" key={`${row.client_id}-advice`}><td colSpan={4}><div className="retention-advice-grid"><div><span className="eyebrow">НАБЛЮДАЕМЫЕ СИГНАЛЫ</span><ul>{row.risk_signals.map(signal => <li key={signal}>{signal}</li>)}</ul></div><div className="retention-recommendation"><span className="eyebrow">РЕКОМЕНДУЕМ СОТРУДНИКУ</span><p>{row.recommendation}</p></div></div></td></tr>}
          </Fragment>)}</tbody></table></div>}
          <small className="retention-disclaimer">Сигналы сформированы по посещениям и сроку абонемента. Это объяснение данных клиента, а не точная атрибуция решения ML-модели.</small>
        </section>}
        {mlTab === 'segments' && <section className="ml-panel"><div className="section-heading compact"><div><span className="eyebrow">ПОВЕДЕНИЕ КЛИЕНТОВ</span><h3>Сегменты аудитории.</h3></div><span className="section-count">{segmentRows.length} ПОКАЗАНО</span></div>{segmentError ? <div className="ml-artifact-error"><strong>Сегментация недоступна</strong><p>{segmentError}</p><small>Создайте демонстрационные данные и запустите backend/scripts/segment_clients.py.</small></div> : mlLoading ? <div className="empty-state">Загружаем сегменты…</div> : segmentRows.length === 0 ? <div className="crm-empty">Сегментов пока нет.</div> : <div className="crm-table-wrap"><table className="crm-table"><thead><tr><th>Клиент</th><th>Сегмент</th><th>Визитов в неделю</th><th>Дней с последнего визита</th><th>Продлений</th></tr></thead><tbody>{segmentRows.map(row => <tr key={row.client_id}><td><strong>Клиент #{row.client_id}</strong></td><td><span className="segment-chip">{row.segment}</span></td><td>{row.visits_per_week}</td><td>{row.days_since_last_visit}</td><td>{row.renewal_count}</td></tr>)}</tbody></table></div>}</section>}
        {mlTab === 'metrics' && <section className="ml-panel"><div className="section-heading compact"><div><span className="eyebrow">КАЧЕСТВО МОДЕЛЕЙ</span><h3>Метрики на отложенной выборке.</h3></div></div>{metricsError ? <div className="ml-artifact-error"><strong>Метрики пока не готовы</strong><p>{metricsError}</p><small>Обучите модель оттока и сегментацию клиентов, чтобы сохранить артефакты в ml/artifacts/.</small></div> : mlLoading || !modelMetrics ? <div className="empty-state">Загружаем метрики…</div> : <div className="model-metrics-grid">{modelMetrics.churn && <article className="model-metric-card"><span className="eyebrow">ПРОГНОЗ ОТТОКА</span><h4>{modelMetrics.churn.selected_model}</h4><p>{modelMetrics.churn.train_rows} строк для обучения · {modelMetrics.churn.test_rows} для проверки</p><div className="quality-metrics">{Object.entries(modelMetrics.churn.models[modelMetrics.churn.selected_model] ?? {}).filter(([key]) => key !== 'confusion_matrix').map(([key, value]) => <div key={key}><strong>{(Number(value) * 100).toFixed(1)}%</strong><small>{key.toUpperCase().replace('_', '-')}</small></div>)}</div></article>}{modelMetrics.segmentation && <article className="model-metric-card"><span className="eyebrow">СЕГМЕНТАЦИЯ · K-MEANS</span><h4>{modelMetrics.segmentation.selected_k} сегмента</h4><p>{modelMetrics.segmentation.clients} клиентов · silhouette score {(modelMetrics.segmentation.selected_silhouette_score ?? 0).toFixed(3)}</p><div className="segment-summary">{modelMetrics.segmentation.cluster_profiles.map(cluster => <div key={cluster.cluster_id}><span>{cluster.segment}</span><strong>{cluster.clients}</strong></div>)}</div></article>}{!modelMetrics.churn && !modelMetrics.segmentation && <div className="crm-empty">Метрики моделей ещё не созданы.</div>}</div>}</section>}
      </section>}
      {activeSection === 'forecast' && <section className="forecast-page">
        <div className="section-heading"><div><span className="eyebrow">ПЛАНИРОВАНИЕ ЗАЛА</span><h2>Прогноз посещаемости и выручки.</h2></div><button className="secondary-button" onClick={openForecast} disabled={forecastLoading}>{forecastLoading ? 'Обновляем…' : 'Обновить прогноз'}</button></div>
        {forecastLoading && !forecast ? <div className="empty-state">Рассчитываем прогноз…</div> : forecastError ? <div className="ml-artifact-error" role="alert"><strong>Прогноз пока недоступен</strong><p>{forecastError}</p><small>Для расчёта нужно не менее 37 дней истории посещений или оплат. Проверьте журнал посещений и данные об оплатах.</small></div> : forecast && <>
          <div className="forecast-controls"><div className="forecast-switch" role="group" aria-label="Показатель прогноза"><button className={forecastMetric === 'visits' ? 'active' : ''} onClick={() => setForecastMetric('visits')}>Посещения</button><button className={forecastMetric === 'revenue' ? 'active' : ''} onClick={() => setForecastMetric('revenue')}>Выручка</button></div><div className="forecast-switch" role="group" aria-label="Период прогноза">{([30, 90, 365] as const).map(days => <button key={days} className={forecastHorizon === days ? 'active' : ''} onClick={() => setForecastHorizon(days)}>{days === 365 ? '12 месяцев' : `${days} дней`}</button>)}</div></div>
          {(() => {
            const points = forecast.forecast.slice(0, forecastHorizon)
            const values = points.map(point => point[forecastMetric])
            const maxValue = Math.max(1, ...values)
            const chartPoints = values.map((value, index) => `${(index / Math.max(1, values.length - 1)) * 1000},${190 - (value / maxValue) * 165}`).join(' ')
            const total = values.reduce((sum, value) => sum + value, 0)
            const metric = forecast.metrics[forecastMetric]
            return <>
              <div className="forecast-summary"><article className="forecast-summary-card"><span className="eyebrow">ПРОГНОЗ · {forecastHorizon === 365 ? '12 МЕСЯЦЕВ' : `${forecastHorizon} ДНЕЙ`}</span><strong>{Math.round(total).toLocaleString('ru-RU')}</strong><small>{forecastMetric === 'visits' ? 'ожидаемых посещений' : 'сом ожидаемой выручки'}</small></article><article className="forecast-summary-card"><span className="eyebrow">СРЕДНЕЕ ЗА ДЕНЬ</span><strong>{(total / Math.max(1, values.length)).toLocaleString('ru-RU', { maximumFractionDigits: forecastMetric === 'visits' ? 1 : 0 })}</strong><small>{forecastMetric === 'visits' ? 'посещений в день' : 'сом в день'}</small></article><article className="forecast-summary-card"><span className="eyebrow">ИСТОРИЯ ДАННЫХ</span><strong>{forecast.history_days}</strong><small>дней · проверка на {forecast.validation_days} днях</small></article></div>
              <section className="forecast-chart-card"><div className="forecast-chart-heading"><div><span className="eyebrow">ОЖИДАЕМАЯ ДИНАМИКА</span><h3>{forecastMetric === 'visits' ? 'Посещения по дням' : 'Выручка по дням'}</h3></div><span className="forecast-chart-unit">{forecastMetric === 'visits' ? 'визиты' : 'сом'}</span></div><div className="forecast-chart-wrap"><svg viewBox="0 0 1000 220" preserveAspectRatio="none" role="img" aria-label={`${forecastHorizon}-дневный прогноз: ${forecastMetric === 'visits' ? 'посещения' : 'выручка'}`}><line x1="0" y1="25" x2="1000" y2="25"/><line x1="0" y1="107" x2="1000" y2="107"/><line x1="0" y1="190" x2="1000" y2="190"/><polyline points={chartPoints}/></svg></div><div className="forecast-chart-dates"><span>{new Date(points[0]?.date ?? '').toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })}</span><span>{new Date(points[Math.floor(points.length / 2)]?.date ?? '').toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })}</span><span>{new Date(points[points.length - 1]?.date ?? '').toLocaleDateString('ru-RU', { day: 'numeric', month: 'short', year: 'numeric' })}</span></div></section>
              <div className="forecast-quality"><strong>Точность на исторических данных</strong><span>Средняя абсолютная ошибка: {metric.mae.toLocaleString('ru-RU', { maximumFractionDigits: 1 })} {forecastMetric === 'visits' ? 'визита' : 'сом'}</span><span>MAPE: {metric.mape_percent == null ? 'недостаточно ненулевых дней' : `${metric.mape_percent.toLocaleString('ru-RU', { maximumFractionDigits: 1 })}%`}</span><small>Оценка выполнена на последних {forecast.validation_days} днях истории. Это ориентир для планирования, а не гарантия фактических значений.</small></div>
            </>
          })()}
        </>}
      </section>}
      {activeSection === 'clients' && <section className="crm-clients">
        <div className="section-heading"><div><span className="eyebrow">CRM · КАРТОТЕКА</span><h2>Клиенты зала.</h2></div><span className="section-count">{adminClients?.total ?? 0} ВСЕГО</span></div>
        <div className="client-management-actions"><button type="button" className="primary-button" onClick={startCreateClient}><span>Добавить клиента</span><span>＋</span></button></div>
        {clientFormOpen && <form className="client-editor" onSubmit={saveAdminClient}>
          <div className="client-editor-heading"><div><span className="eyebrow">КАРТОЧКА КЛИЕНТА</span><h3>{editingAdminClientId ? 'Редактирование клиента' : 'Новый клиент'}</h3></div><button type="button" className="secondary-button" onClick={() => setClientFormOpen(false)}>Закрыть</button></div>
          <div className="client-editor-grid">
            <label>Имя<input value={adminClientForm.full_name} onChange={event => setAdminClientForm({ ...adminClientForm, full_name: event.target.value })} minLength={2} maxLength={200} required /></label>
            <label>Электронная почта<input type="email" value={adminClientForm.email} onChange={event => setAdminClientForm({ ...adminClientForm, email: event.target.value })} required /></label>
            <label>{editingAdminClientId ? 'Новый пароль (необязательно)' : 'Пароль'}<input type="password" autoComplete="new-password" value={adminClientForm.password} onChange={event => setAdminClientForm({ ...adminClientForm, password: event.target.value })} minLength={8} maxLength={128} required={!editingAdminClientId} /></label>
            <label>Дата рождения<input type="date" value={adminClientForm.birth_date} onChange={event => setAdminClientForm({ ...adminClientForm, birth_date: event.target.value })} required /></label>
            <label>Пол<select value={adminClientForm.gender} onChange={event => setAdminClientForm({ ...adminClientForm, gender: event.target.value })}><option value="female">Женский</option><option value="male">Мужской</option><option value="other">Не указан</option></select></label>
            <label>Рост, см<input type="number" min={120} max={230} value={adminClientForm.height_cm} onChange={event => setAdminClientForm({ ...adminClientForm, height_cm: event.target.value })} required /></label>
            <label>Цель<select value={adminClientForm.goal} onChange={event => setAdminClientForm({ ...adminClientForm, goal: event.target.value })}><option value="weight_loss">Снижение веса</option><option value="muscle_gain">Набор мышц</option><option value="endurance">Выносливость</option><option value="maintenance">Поддержание формы</option></select></label>
            <label>Уровень<select value={adminClientForm.level} onChange={event => setAdminClientForm({ ...adminClientForm, level: event.target.value })}><option value="beginner">Начинающий</option><option value="intermediate">Средний</option><option value="advanced">Продвинутый</option></select></label>
            <label>Тренировок в неделю<input type="number" min={1} max={7} value={adminClientForm.days_per_week} onChange={event => setAdminClientForm({ ...adminClientForm, days_per_week: event.target.value })} required /></label>
          </div>
          <div className="client-editor-actions"><button type="button" className="secondary-button" onClick={() => setClientFormOpen(false)}>Отмена</button><button className="primary-button" disabled={busy}>{busy ? 'Сохраняем…' : editingAdminClientId ? 'Сохранить изменения' : 'Создать клиента'} <span>↗</span></button></div>
        </form>}
        <form className="client-filters" onSubmit={submitClientFilters}><div className="client-search-field"><label htmlFor="client-search">Поиск клиента</label><input id="client-search" type="search" placeholder="Имя или электронная почта" value={clientSearch} onChange={event => setClientSearch(event.target.value)}/></div><div><label htmlFor="client-membership-filter">Абонемент</label><select id="client-membership-filter" value={membershipFilter} onChange={event => setMembershipFilter(event.target.value)}><option value="">Все статусы</option><option value="active">Активен</option><option value="expired">Истёк</option><option value="none">Нет абонемента</option></select></div><div><label htmlFor="client-goal-filter">Цель</label><select id="client-goal-filter" value={goalFilter} onChange={event => setGoalFilter(event.target.value)}><option value="">Все цели</option><option value="weight_loss">Снижение веса</option><option value="muscle_gain">Набор мышц</option><option value="endurance">Выносливость</option><option value="maintenance">Поддержание формы</option></select></div><button className="primary-button" disabled={adminClientLoading}>{adminClientLoading ? 'Загружаем…' : 'Найти клиентов'} <span>↗</span></button></form>
        {adminClientLoading ? <div className="empty-state">Загружаем список клиентов…</div> : !adminClients?.items.length ? <div className="crm-empty">Клиенты по выбранным условиям не найдены.</div> : <><div className="crm-table-wrap"><table className="crm-table"><thead><tr><th>Клиент</th><th>Цель / уровень</th><th>Абонемент</th><th>Последнее посещение</th><th>Действия</th></tr></thead><tbody>{adminClients.items.map(item => <tr key={item.id}><td><strong>{item.full_name}</strong><small>{item.email}</small></td><td><strong>{goalNames[item.goal] ?? item.goal}</strong><small>{levelNames[item.level] ?? item.level} · {item.days_per_week} дн. в неделю</small></td><td>{item.membership ? <><span className={`status-chip ${item.membership.status === 'active' ? 'status-active' : 'status-inactive'}`}>{item.membership.status === 'active' ? 'Активен' : 'Истёк'}</span><small>{item.membership.name} · до {item.membership.end_date}</small></> : <span className="client-no-membership">Нет абонемента</span>}</td><td>{item.last_visit ? <><strong>{new Date(item.last_visit.visited_at).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short', year: 'numeric' })}</strong><small>{item.last_visit.duration_minutes} минут</small></> : <span className="client-no-membership">Посещений пока нет</span>}</td><td><div className="client-row-actions"><button type="button" className="secondary-button" onClick={() => startEditClient(item)}>Изменить</button><button type="button" className="danger-button" onClick={() => void deleteAdminClient(item)} disabled={busy}>Удалить</button></div></td></tr>)}</tbody></table></div><div className="crm-pagination"><span>Показаны {adminClients.offset + 1}–{Math.min(adminClients.offset + adminClients.items.length, adminClients.total)} из {adminClients.total}</span><div><button className="secondary-button" onClick={() => changeClientPage(Math.max(0, adminClients.offset - adminClients.limit))} disabled={adminClients.offset === 0 || adminClientLoading}>Назад</button><button className="secondary-button" onClick={() => changeClientPage(adminClients.offset + adminClients.limit)} disabled={adminClients.offset + adminClients.limit >= adminClients.total || adminClientLoading}>Дальше</button></div></div></>}
      </section>}
      {activeSection === 'staff' && <AdminStaffPanel token={token} />}
    </> : <>
      {activeSection === 'overview' && <>
      <section className="welcome-card"><div className="welcome-content"><span className="pill"><span className="live-dot"/> ТВОЯ ЦЕЛЬ</span><h2>{client ? goalNames[client.goal] ?? client.goal : 'Твой следующий уровень'}</h2><p>{client ? `Тренировочный ритм: ${client.days_per_week} ${client.days_per_week === 1 ? 'день' : client.days_per_week < 5 ? 'дня' : 'дней'} в неделю. Маленькие шаги складываются в большие результаты.` : 'Начни с малого — и преврати регулярность в результат.'}</p><a href="#membership-types" className="text-link">Абонементы <span>↓</span></a></div><div className="welcome-graphic"><div className="graphic-ring ring-a"/><div className="graphic-ring ring-b"/><span className="graphic-star">✳</span><span className="graphic-label">MOVE<br />FORWARD</span></div><span className="card-index">GYM / 001</span></section><div className="section-heading"><div><span className="eyebrow">ТВОЯ ОСНОВА</span><h2>Всё начинается с ритма.</h2></div><span className="section-count">01 — 03</span></div><section className="stats-grid"><article className="stat-card"><div className="stat-top"><span className="stat-icon lime">◷</span><span className="stat-overline">НЕДЕЛЬНЫЙ ПЛАН</span></div><strong>{client?.days_per_week ?? '—'}<small> дн.</small></strong><p>Тренировок в неделю</p><div className="week-dots">{Array.from({ length: 7 }, (_, i) => <i key={i} className={i < (client?.days_per_week ?? 0) ? 'filled' : ''}/>)}</div></article><article className="stat-card"><div className="stat-top"><span className="stat-icon peach">↗</span><span className="stat-overline">ТВОЙ УРОВЕНЬ</span></div><strong className="stat-word">{client ? levelNames[client.level] ?? client.level : '—'}</strong><p>Путь строится шаг за шагом</p><div className="level-line"><i className={client ? 'level-filled' : ''}/></div></article><article className="stat-card" id="profile"><div className="stat-top"><span className="stat-icon lilac">⌖</span><span className="stat-overline">ПРОФИЛЬ</span></div><strong>{client?.height_cm ?? '—'}<small> см</small></strong><p>{user?.email ?? 'Данные загрузятся после входа'}</p><button className="profile-edit-link" onClick={startProfileEdit}>Изменить профиль <span>↗</span></button></article></section>
      {editingProfile && <section className="profile-editor"><div className="section-heading compact"><div><span className="eyebrow">ВАШИ ДАННЫЕ</span><h2>Настроить профиль.</h2></div><button type="button" className="secondary-button" onClick={() => setEditingProfile(false)}>Закрыть</button></div><form className="profile-form" onSubmit={saveProfile}><div><label htmlFor="profile-height">Рост, см</label><input id="profile-height" type="number" min={120} max={230} step={1} value={profileForm.height_cm} onChange={e => setProfileForm({ ...profileForm, height_cm: e.target.value })} required /></div><div><label htmlFor="profile-weight">Вес, кг</label><input id="profile-weight" type="number" min={20.1} max={400} step="0.1" value={profileForm.weight_kg} onChange={e => setProfileForm({ ...profileForm, weight_kg: e.target.value })} placeholder="Не указан" /></div><div><label htmlFor="profile-goal">Цель</label><select id="profile-goal" value={profileForm.goal} onChange={e => setProfileForm({ ...profileForm, goal: e.target.value })}><option value="weight_loss">Снижение веса</option><option value="muscle_gain">Набор мышц</option><option value="endurance">Выносливость</option><option value="maintenance">Поддержание формы</option></select></div><div><label htmlFor="profile-level">Уровень</label><select id="profile-level" value={profileForm.level} onChange={e => setProfileForm({ ...profileForm, level: e.target.value })}><option value="beginner">Начинающий</option><option value="intermediate">Средний</option><option value="advanced">Продвинутый</option></select></div><div><label htmlFor="profile-days">Тренировок в неделю</label><input id="profile-days" type="number" min={1} max={7} step={1} value={profileForm.days_per_week} onChange={e => setProfileForm({ ...profileForm, days_per_week: e.target.value })} required /></div><div className="profile-form-actions"><button className="primary-button" disabled={busy}>{busy ? 'Сохраняем…' : 'Сохранить профиль'} <span>↗</span></button></div></form></section>}
      <section className="client-memberships" id="membership-types"><div className="section-heading"><div><span className="eyebrow">ДЛЯ ТВОИХ ЦЕЛЕЙ</span><h2>Абонементы зала.</h2></div><span className="section-count">{membershipTypes.length} ДОСТУПНО</span></div>{activeMembership && <div className="active-membership-banner"><span className="membership-card-icon">✓</span><div><strong>У вас уже есть активный абонемент{activeMembershipType ? ` «${activeMembershipType.name}»` : ''}</strong><small>Действует до {activeMembership.end_date}</small></div><span className="status-chip status-active">Активен</span></div>}{membershipTypes.length === 0 ? <div className="empty-state">Сейчас нет доступных типов абонементов.</div> : <div className="client-membership-grid">{membershipTypes.map(item => <article className="client-membership-card" key={item.id}><span className="membership-card-icon">✳</span><span className="eyebrow">GYM MEMBERSHIP · {item.duration_days} ДНЕЙ</span><h3>{item.name}</h3><div className="client-price">{item.price.toLocaleString('ru-RU')} <small>сом</small></div><p>Доступ в зал на {item.duration_days} дней.</p><button className="purchase-button" disabled={Boolean(activeMembership) || purchasingId !== null} onClick={() => purchaseMembership(item)}>{purchasingId === item.id ? 'Оформляем…' : activeMembership ? 'Уже есть абонемент' : 'Оформить абонемент'} <span>↗</span></button></article>)}</div>}</section>
      </>}
      {activeSection === 'checkin' && <section className="client-checkin-page">
        <div className="section-heading"><div><span className="eyebrow">ПОСЕЩЕНИЕ ЗАЛА</span><h2>Отметь приход.</h2></div></div>
        <section className="client-checkin-card"><div><span className="eyebrow">QR-СКАНЕР</span><h3>Наведите камеру на код у входа.</h3><p>После сканирования GymAI проверит ваш абонемент и добавит визит в журнал.</p><small>Для отметки нужен действующий абонемент. Посещение можно отметить один раз в день.</small></div>{scannerActive ? <div className="checkin-camera"><video ref={scannerVideo} autoPlay muted playsInline/><button className="secondary-button" onClick={stopCheckinScanner}>Остановить камеру</button></div> : <button className="primary-button scanner-start" onClick={() => void startCheckinScanner()}>Включить камеру <span>↗</span></button>}{scannerError && <div className="notice" role="alert">{scannerError}</div>}{scannerStatus && <div className={scannerError ? 'notice' : 'success-notice'} role="status">{scannerStatus}</div>}</section>
      </section>}
      {activeSection === 'workouts' && <section className="workout-page">
        <div className="section-heading"><div><span className="eyebrow">ВАШ ПЛАН</span><h2>Тренировки и питание.</h2></div>{program && <button className="secondary-button" onClick={() => createProgram(true)} disabled={programLoading}>Пересчитать план</button>}</div>
        {programError && <div className="notice" role="alert">{programError}{programError.includes('актуальный замер веса') && <button type="button" className="secondary-button program-weight-link" onClick={() => void openProgress()}>Перейти к замерам веса ↗</button>}</div>}
        {programLoading ? <div className="empty-state">Загружаем вашу программу…</div> : program ? <>
          {programAdaptation && <section className="adaptation-card"><div><span className="eyebrow">АДАПТАЦИЯ ПЛАНА</span><h3>{programAdaptation.title}</h3><p>{programAdaptation.detail}</p></div><button className="primary-button" onClick={() => void adaptProgram(programAdaptation.level)} disabled={programLoading}>{programLoading ? 'Обновляем план…' : 'Применить адаптацию'} <span>↗</span></button></section>}{progress && progress.total_tasks > 0 && !programAdaptation && ((taskCompletion !== null && taskCompletion < 70 && levelIndex === 0) || (taskCompletion === 100 && levelIndex === 2)) && <p className="adaptation-note">{taskCompletion < 70 ? 'На этой неделе выполнено меньше 70% заданий, но программа уже на начальном уровне.' : 'Все задания выполнены. Программа уже на продвинутом уровне.'}</p>}          <div className="program-summary"><div><span className="eyebrow">ПЕРСОНАЛЬНАЯ ПРОГРАММА · ВЕРСИЯ {program.version}</span><h3>{program.name}</h3><p>План подобран под вашу цель, уровень и доступные тренировочные дни.</p></div><span className="program-days">{program.workout_days.length}<small>тренировок<br/>в неделю</small></span></div>
          <section className="training-schedule-card"><div className="training-schedule-heading"><div><span className="eyebrow">ТВОЁ РАСПИСАНИЕ</span><h3>Выбери дни тренировок.</h3><p>Отметь ровно {client?.days_per_week ?? 0} дней в неделю. Для каждого дня будет отдельная отметка.</p></div><span className="schedule-selected-count">{trainingWeekdays.length} / {client?.days_per_week ?? 0}</span></div><div className="training-weekday-grid">{weekdayLabels.map((label, index) => { const weekday = index + 1; const chosen = trainingWeekdays.includes(weekday); return <button type="button" key={weekday} className={`training-weekday-choice ${chosen ? 'chosen' : ''}`} onClick={() => toggleScheduledWeekday(weekday)} disabled={!canEditTrainingSchedule || (!chosen && trainingWeekdays.length >= (client?.days_per_week ?? 0))} aria-pressed={chosen}><span>{label.slice(0, 2)}</span><small>{label}</small></button> })}</div><div className="training-schedule-actions"><span>{trainingWeekdays.length === (client?.days_per_week ?? 0) ? 'Расписание готово к сохранению.' : `Выбери ещё ${Math.max(0, (client?.days_per_week ?? 0) - trainingWeekdays.length)} дн.`}</span><button type="button" className="secondary-button" onClick={() => void saveTrainingSchedule()} disabled={!canEditTrainingSchedule || trainingScheduleSaving || trainingWeekdays.length !== (client?.days_per_week ?? 0) || (trainingWeekdays.length === savedTrainingWeekdays.length && trainingWeekdays.every((day, index) => day === savedTrainingWeekdays[index]))}>{trainingScheduleSaving ? 'Сохраняем…' : 'Сохранить расписание'}</button></div><div className="scheduled-workout-list">{scheduledWorkouts.map((item, index) => { const done = uniqueCompletionDates.has(item.date); const future = item.date > todayKey; const isToday = item.date === todayKey; return <div className={`scheduled-workout-row ${selectedTrainingWeekday === item.weekday ? 'selected' : ''}`} key={item.weekday}><button type="button" className="scheduled-workout-select" onClick={() => setSelectedTrainingWeekday(item.weekday)} aria-pressed={selectedTrainingWeekday === item.weekday}><span className="scheduled-workout-date">{weekdayLabels[item.weekday - 1]}<small>{new Date(`${item.date}T00:00:00`).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })}</small></span><span className="scheduled-workout-title">{item.plan?.title ?? '\u041f\u043b\u0430\u043d \u043d\u0435 \u043d\u0430\u0439\u0434\u0435\u043d'}</span></button>{item.plan && <button type="button" className={`workout-complete-toggle ${done ? 'is-complete' : ''}`} onClick={() => void toggleWorkoutCompletion(item.plan!.id, item.date)} disabled={workoutSavingDayId === item.plan.id || !isToday || done || trainingWeekdays.length !== savedTrainingWeekdays.length || !trainingWeekdays.every((day, dayIndex) => day === savedTrainingWeekdays[dayIndex])} aria-pressed={done} aria-label={done ? '\u0422\u0440\u0435\u043d\u0438\u0440\u043e\u0432\u043a\u0430 \u0432\u044b\u043f\u043e\u043b\u043d\u0435\u043d\u0430' : isToday ? '\u041e\u0442\u043c\u0435\u0442\u0438\u0442\u044c \u0442\u0440\u0435\u043d\u0438\u0440\u043e\u0432\u043a\u0443' : future ? '\u0422\u0440\u0435\u043d\u0438\u0440\u043e\u0432\u043a\u0430 \u0437\u0430\u043f\u043b\u0430\u043d\u0438\u0440\u043e\u0432\u0430\u043d\u0430' : '\u0414\u0435\u043d\u044c \u0442\u0440\u0435\u043d\u0438\u0440\u043e\u0432\u043a\u0438 \u043f\u0440\u043e\u0448\u0451\u043b'}><span aria-hidden="true">{done ? '✓' : '□'}</span>{done ? '\u0412\u044b\u043f\u043e\u043b\u043d\u0435\u043d\u043e' : !isToday ? future ? '\u0417\u0430\u043f\u043b\u0430\u043d\u0438\u0440\u043e\u0432\u0430\u043d\u043e' : '\u0414\u0435\u043d\u044c \u043f\u0440\u043e\u0448\u0451\u043b' : workoutSavingDayId === item.plan.id ? '\u0421\u043e\u0445\u0440\u0430\u043d\u044f\u0435\u043c\u2026' : '\u041e\u0442\u043c\u0435\u0442\u0438\u0442\u044c'}</button>}</div> })}</div></section><section className="workout-tracker"><div className="workout-tracker-heading"><div><span className="eyebrow">ПРОГРЕСС</span><h3>Твой ритм.</h3></div><p>{workoutStreak > 0 ? `Серия уже ${workoutStreak} дн. Продолжай в том же духе!` : 'Начни новую серию — отметь первую тренировку сегодня.'}</p></div><div className="workout-tracker-stats"><div><strong>{completedThisWeek}<small> / {plannedWorkouts}</small></strong><span>За эту неделю</span></div><div><strong>{workoutStreak}<small> дн.</small></strong><span>Серия тренировок</span></div><div><strong>{weeklyGoalPercent}%</strong><span>Недельная цель</span></div></div><div className="workout-goal-track" role="progressbar" aria-label="Прогресс недельной цели" aria-valuemin={0} aria-valuemax={100} aria-valuenow={weeklyGoalPercent}><i style={{ width: `${weeklyGoalPercent}%` }} /></div><div className="workout-week-history" aria-label="Тренировки за последние четыре недели">{lastFourWeeks.map(week => <div className="workout-week-column" key={week.label}><span>{week.count}</span><i style={{ height: `${Math.max(6, week.count / maxWeeklyCompletions * 48)}px` }} /><small>{week.label}</small></div>)}</div></section>{selectedWorkout?.plan ? <article className="workout-day workout-day-detail"><div className="workout-day-head"><span className="day-number">{String(trainingWeekdays.indexOf(selectedWorkout.weekday) + 1).padStart(2, '0')}</span><div><span className="eyebrow">ПЛАН НА {weekdayLabels[selectedWorkout.weekday - 1].toUpperCase()}</span><h3>{selectedWorkout.plan.title}</h3></div><span className="day-weekday">{selectedWorkout.plan.workout_items.length} упражнений</span></div><div className="exercise-list">{selectedWorkout.plan.workout_items.map(item => <div className="exercise-row" key={item.id}><span className="exercise-icon">↗</span><div className="exercise-name"><strong>{item.exercise.name}</strong><small>{item.exercise.muscle_group} · {item.exercise.description}</small></div><span className="exercise-dose">{item.sets} × {item.repetitions}<small>отдых {item.rest_seconds} сек.</small></span></div>)}</div><button type="button" className={`workout-complete-toggle workout-detail-complete ${selectedWorkoutDone ? 'is-complete' : ''}`} onClick={() => void toggleWorkoutCompletion(selectedWorkout.plan!.id, selectedWorkout.date)} disabled={workoutSavingDayId === selectedWorkout.plan.id || selectedWorkout.date !== todayKey || selectedWorkoutDone} aria-pressed={selectedWorkoutDone}><span aria-hidden="true">{selectedWorkoutDone ? '\u2713' : '\u25a1'}</span>{selectedWorkoutDone ? '\u0412\u044b\u043f\u043e\u043b\u043d\u0435\u043d\u043e' : selectedWorkout.date !== todayKey ? selectedWorkout.date > todayKey ? '\u0417\u0430\u043f\u043b\u0430\u043d\u0438\u0440\u043e\u0432\u0430\u043d\u043e' : '\u0414\u0435\u043d\u044c \u043f\u0440\u043e\u0448\u0451\u043b' : '\u041e\u0442\u043c\u0435\u0442\u0438\u0442\u044c \u0442\u0440\u0435\u043d\u0438\u0440\u043e\u0432\u043a\u0443'}</button><p className="workout-motivation">{workoutStreak > 0 ? 'Каждая тренировка укрепляет привычку. Ты уже на хорошем пути.' : 'Не нужно быть идеальным — достаточно просто начать.'}</p></article> : <div className="empty-state">Выбери и сохрани тренировочные дни, чтобы увидеть план на выбранный день.</div>}
          {nutritionPlan && <section className="nutrition-card"><div className="section-heading compact"><div><span className="eyebrow">ПИТАНИЕ НА ДЕНЬ</span><h3>Меню с ингредиентами.</h3></div><span className="calories-total">{nutritionPlan.calories}<small>ккал</small></span></div><div className="macro-grid"><div><strong>{Math.round(nutritionPlan.protein_grams)} г</strong><small>Белки</small></div><div><strong>{Math.round(nutritionPlan.fat_grams)} г</strong><small>Жиры</small></div><div><strong>{Math.round(nutritionPlan.carbs_grams)} г</strong><small>Углеводы</small></div></div><div className="meal-plan-grid">{exampleMeals.map((meal, index) => <article className="meal-plan-card" key={meal.title}><div className="meal-plan-card-heading"><span>{meal.time}</span><div><small>ПРИЁМ ПИЩИ {index + 1}</small><h4>{meal.title}</h4></div></div><strong className="meal-recipe-name">{meal.name}</strong><ul>{meal.ingredients.map(([ingredient, amount]) => <li key={ingredient}><span>{ingredient}</span><strong>{Math.round(amount * mealScale / 5) * 5} г</strong></li>)}</ul></article>)}</div><small className="nutrition-note">Это пример меню с ориентировочными порциями под вашу калорийность. Продукты можно заменять с учётом предпочтений и ограничений. Расчёт не заменяет консультацию специалиста.</small><button className="profile-edit-link" onClick={async () => { setProgramLoading(true); setProgramError(''); try { const meal = await api<WorkoutProgram['meal_plans'][number]>('/client/program/nutrition/recalculate', token, { method: 'POST' }); setProgram(current => current ? { ...current, meal_plans: [meal] } : current) } catch (reason) { setProgramError(reason instanceof Error ? reason.message : 'Не удалось обновить план питания.') } finally { setProgramLoading(false) } }}>Пересчитать питание <span>↗</span></button></section>}
        </> : <div className="program-empty"><div className="empty-symbol">◷</div><span className="eyebrow">ПЕРСОНАЛЬНЫЙ ПЛАН</span><h3>Начните с программы.</h3><p>Составим расписание тренировок и рассчитаем ориентир по калориям и БЖУ на основе вашего профиля.</p><button className="primary-button" onClick={() => createProgram()} disabled={programLoading}>Создать программу <span>↗</span></button></div>}
      </section>}
        {activeSection === 'progress' && <section className="progress-page">
        <div className="section-heading"><div><span className="eyebrow">ВАШИ РЕЗУЛЬТАТЫ</span><h2>Прогресс шаг за шагом.</h2></div><span className="section-count">ЭТА НЕДЕЛЯ</span></div>
        {progressError && <div className="notice" role="alert">{progressError}</div>}
        {progressLoading || !progress ? <div className="empty-state">Загружаем статистику и задачи…</div> : <>
          <div className="progress-stats"><article className="progress-stat"><span className="stat-icon lime">↗</span><strong>{progress.visits_this_week}</strong><small>Посещений на этой неделе</small></article><article className="progress-stat"><span className="stat-icon peach">✓</span><strong>{progress.completed_tasks}<small> / {progress.total_tasks}</small></strong><small>Задач выполнено</small></article><article className="progress-stat"><span className="stat-icon lilac">⌖</span><strong>{progress.task_completion_percent}%</strong><small>Выполнение плана</small></article></div>
          <div className="progress-columns"><section className="progress-panel"><div className="section-heading compact"><div><span className="eyebrow">ИСТОРИЯ ЗАМЕРОВ</span><h3>Вес тела.</h3></div>{progress.weight_history.length > 0 && <span className="current-weight">{progress.weight_history[progress.weight_history.length - 1].weight_kg} кг</span>}</div>
            {progress.weight_history.length < 2 ? <div className="weight-empty">{progress.weight_history.length === 0 ? 'Добавьте первый замер, чтобы начать отслеживать изменения.' : 'Добавьте ещё один замер — здесь появится график.'}</div> : <div className="weight-history">{progress.weight_history.slice(-8).map(metric => <div className="weight-point" key={metric.id}><span>{metric.weight_kg}<small>кг</small></span><i style={{ height: `${Math.max(24, Math.min(100, 35 + (metric.weight_kg - Math.min(...progress.weight_history.map(item => item.weight_kg))) * 8))}%` }}/><small>{new Date(`${metric.measured_at}T00:00:00`).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })}</small></div>)}</div>}
            <form className="metric-form" onSubmit={saveBodyMetric}><label htmlFor="metric-date">Дата замера</label><input id="metric-date" type="date" max={new Date().toISOString().slice(0, 10)} value={metricDate} onChange={event => setMetricDate(event.target.value)} required/><label htmlFor="metric-weight">Вес, кг</label><input id="metric-weight" type="number" min="20.1" max="400" step="0.1" placeholder="Например, 68.5" value={metricWeight} onChange={event => setMetricWeight(event.target.value)} required/><button className="primary-button" disabled={busy}>{busy ? 'Сохраняем…' : 'Добавить замер'} <span>↗</span></button></form>
          </section><section className="progress-panel"><div className="section-heading compact"><div><span className="eyebrow">НЕДЕЛЬНЫЙ ПЛАН</span><h3>Задачи.</h3></div><span className="section-count">{weeklyTasks.filter(task => task.is_completed || task.completed).length} / {weeklyTasks.length}</span></div>
            {weeklyTasks.length === 0 ? <div className="weight-empty">На эту неделю задач пока нет.</div> : <div className="task-list">{weeklyTasks.map(task => <article className={`task-item ${(task.is_completed || task.completed) ? 'task-done' : ''}`} key={task.id}><span className="task-check">{(task.is_completed || task.completed) ? '✓' : '·'}</span><div><strong>{task.title}</strong><p>{task.description}</p></div>{!(task.is_completed || task.completed) && <button className="task-complete" onClick={() => completeTask(task.id)} aria-label={`Отметить выполненной: ${task.title}`}>Готово</button>}</article>)}</div>}
            <div className="personal-task-block">
              <div className="personal-task-heading"><div><span className="eyebrow">ЛИЧНЫЙ ТРЕКЕР</span><h4>Мои задачи</h4></div><span className="section-count">{personalTasks.filter(task => task.is_completed).length} / {personalTasks.length}</span></div>
              <form className="personal-task-form" onSubmit={savePersonalTask}>
                <label>Название<input value={personalTaskTitle} onChange={event => setPersonalTaskTitle(event.target.value)} minLength={2} maxLength={160} placeholder="Например, записаться к тренеру" required /></label>
                <label>Описание<textarea value={personalTaskDescription} onChange={event => setPersonalTaskDescription(event.target.value)} maxLength={2000} rows={2} placeholder="Дополнительные заметки (необязательно)" /></label>
                <div className="personal-task-form-row"><label>Срок<input type="date" value={personalTaskDueDate} onChange={event => setPersonalTaskDueDate(event.target.value)} /></label><label>Приоритет<select value={personalTaskPriority} onChange={event => setPersonalTaskPriority(event.target.value as 'low' | 'normal' | 'high')}><option value="low">Низкий</option><option value="normal">Обычный</option><option value="high">Высокий</option></select></label></div>
                <div className="personal-task-form-actions"><button className="primary-button" disabled={busy}>{busy ? 'Сохраняем…' : editingPersonalTaskId ? 'Сохранить задачу' : 'Добавить задачу'} <span>＋</span></button>{editingPersonalTaskId && <button type="button" className="secondary-button" onClick={resetPersonalTaskForm}>Отмена</button>}</div>
              </form>
              {personalTasks.length === 0 ? <div className="weight-empty">Добавь сюда личные дела и цели, которые хочешь отслеживать.</div> : <div className="personal-task-list">{personalTasks.map(task => <article className={'personal-task-item ' + (task.is_completed ? 'personal-task-done' : '')} key={task.id}>
                <button type="button" className="personal-task-check" aria-label={task.is_completed ? 'Снять отметку' : 'Отметить выполненной'} onClick={() => void togglePersonalTask(task)}>{task.is_completed ? '✓' : ''}</button>
                <div className="personal-task-content"><strong>{task.title}</strong>{task.description && <p>{task.description}</p>}<div className="personal-task-meta">{task.due_date && <span>Срок: {new Date(`${task.due_date}T00:00:00`).toLocaleDateString('ru-RU')}</span>}<span className={'priority-' + task.priority}>{task.priority === 'high' ? 'Высокий приоритет' : task.priority === 'low' ? 'Низкий приоритет' : 'Обычный приоритет'}</span></div></div>
                <div className="personal-task-actions"><button type="button" onClick={() => editPersonalTask(task)}>Изменить</button><button type="button" onClick={() => void deletePersonalTask(task)}>Удалить</button></div>
              </article>)}</div>}
            </div>
          </section></div>
        </>}
      </section>}
    </>}
          {activeSection === 'account' && <section className="account-page">
        <div className="section-heading"><div><span className="eyebrow">ЛИЧНЫЙ КАБИНЕТ</span><h2>Настройки аккаунта.</h2></div></div>
        <button type="button" className="account-edit-toggle" aria-expanded={accountEditorOpen} onClick={() => setAccountEditorOpen(open => !open)}><span>{accountEditorOpen ? "Скрыть настройки" : "Редактировать профиль"}</span><span aria-hidden="true">{accountEditorOpen ? "−" : "+"}</span></button>
        <section className="account-logout"><div><strong>Выход из аккаунта</strong><p>Потребуется снова войти с электронной почтой и паролем</p></div><button type="button" className="danger-button" onClick={confirmSignOut}>Выйти</button></section>
        {accountEditorOpen && <form className="account-card" onSubmit={saveAccount}>
          <div className="account-photo-row"><div className="account-photo">{accountAvatar ? <img src={accountAvatar} alt="Фото профиля" /> : <span>{accountName?.[0] ?? 'G'}</span>}</div><div><strong>Фото профиля</strong><p>Изображение автоматически уменьшается перед сохранением.</p><label className="secondary-button account-upload">Выбрать фото<input type="file" accept="image/jpeg,image/png,image/webp" onChange={event => void selectAccountPhoto(event.target.files?.[0])} /></label>{accountAvatar && <button type="button" className="text-button" onClick={() => setAccountAvatar(null)}>Удалить фото</button>}</div></div>
          <label htmlFor="account-name">Имя</label><input id="account-name" value={accountName} onChange={event => setAccountName(event.target.value)} minLength={2} maxLength={200} required />
          <label htmlFor="account-email">Электронная почта</label><input id="account-email" type="email" value={user?.email ?? ''} readOnly />
          <h3>Сменить пароль</h3><p className="account-hint">Оставьте поля пустыми, если не хотите менять пароль.</p>
          <label htmlFor="account-current-password">Текущий пароль</label><input id="account-current-password" type="password" autoComplete="current-password" minLength={8} value={accountCurrentPassword} onChange={event => setAccountCurrentPassword(event.target.value)} />
          <label htmlFor="account-new-password">Новый пароль</label><input id="account-new-password" type="password" autoComplete="new-password" minLength={8} maxLength={128} value={accountNewPassword} onChange={event => setAccountNewPassword(event.target.value)} />
          <button className="primary-button" disabled={busy}>{busy ? 'Сохраняем…' : 'Сохранить настройки'} <span>↗</span></button>
        </form>}

      </section>}
<footer className="dashboard-footer"><span>GYMAI <span className="footer-dot">✳</span> ДВИГАЙСЯ В СВОЁМ ТЕМПЕ</span><span>МЕНЬШЕ ШУМА. БОЛЬШЕ ДВИЖЕНИЯ.</span></footer></main></div>
}
