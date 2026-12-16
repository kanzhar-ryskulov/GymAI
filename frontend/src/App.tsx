import { FormEvent, useEffect, useState } from 'react'

type User = { id: number; email: string; role: string; registered_at: string }
type Client = { id: number; full_name: string; goal: string; level: string; days_per_week: number; height_cm: number }
type MembershipType = { id: number; name: string; duration_days: number; price: number; is_active: boolean }
type MembershipTypeForm = { name: string; duration_days: number; price: number; is_active: boolean }

async function api<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Authorization', `Bearer ${token}`)
  if (init.body) headers.set('Content-Type', 'application/json')
  const response = await fetch(path, { ...init, headers })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    const detail = typeof body.detail === 'string' ? body.detail : ''
    if (response.status === 401) throw new Error('Сессия завершилась. Войдите снова.')
    if (response.status === 403) throw new Error('У вашей учётной записи нет прав для этого действия.')
    if (response.status === 422) throw new Error('Проверьте название, срок и цену абонемента.')
    throw new Error(detail || 'Не удалось выполнить запрос к серверу.')
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

const goalNames: Record<string, string> = { weight_loss: 'Снижение веса', muscle_gain: 'Набор мышц', endurance: 'Выносливость', maintenance: 'Поддержание формы' }
const levelNames: Record<string, string> = { beginner: 'Начинающий', intermediate: 'Средний', advanced: 'Продвинутый' }
const emptyForm: MembershipTypeForm = { name: '', duration_days: 30, price: 5000, is_active: true }

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem('gymai_token') ?? '')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [user, setUser] = useState<User | null>(null)
  const [client, setClient] = useState<Client | null>(null)
  const [membershipTypes, setMembershipTypes] = useState<MembershipType[]>([])
  const [form, setForm] = useState<MembershipTypeForm>(emptyForm)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [busy, setBusy] = useState(false)

  async function loadMembershipTypes(accessToken = token) {
    const types = await api<MembershipType[]>('/membership-types', accessToken)
    setMembershipTypes(types)
  }

  useEffect(() => {
    if (!token) return
    let cancelled = false
    async function loadDashboard() {
      try {
        const currentUser = await api<User>('/auth/me', token)
        if (cancelled) return
        setUser(currentUser)
        if (currentUser.role === 'admin') {
          const types = await api<MembershipType[]>('/membership-types', token)
          if (!cancelled) setMembershipTypes(types)
        } else {
          const [profile, types] = await Promise.all([
            api<Client>('/clients/me', token),
            api<MembershipType[]>('/membership-types', token),
          ])
          if (!cancelled) { setClient(profile); setMembershipTypes(types) }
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

  function signOut() {
    localStorage.removeItem('gymai_token'); setToken(''); setUser(null); setClient(null)
    setMembershipTypes([]); setEditingId(null); setForm(emptyForm); setError(''); setSuccess('')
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

  if (!token) return <main className="login-shell"><section className="login-card"><div className="brand"><span className="brand-mark">G</span><span>GYM<span className="brand-ai">AI</span></span></div><p className="eyebrow">ЛИЧНЫЙ КАБИНЕТ</p><h1>Сильнее<br />с каждым днём.</h1><p className="login-copy">Тренировки, цели и прогресс — в одном месте.</p><form onSubmit={signIn}><label htmlFor="email">Электронная почта</label><input id="email" type="email" autoComplete="email" placeholder="you@example.com" value={email} onChange={e => setEmail(e.target.value)} required /><label htmlFor="password">Пароль</label><input id="password" type="password" autoComplete="current-password" placeholder="Введите пароль" value={password} onChange={e => setPassword(e.target.value)} required />{error && <p className="error">{error}</p>}<button className="primary-button" disabled={busy}>{busy ? 'Входим…' : 'Войти в кабинет'} <span>↗</span></button></form><p className="login-foot">Войдите с аккаунтом клиента или администратора.</p></section><aside className="login-art"><div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/><div className="art-caption"><span className="live-dot"/> ТВОЙ ПУТЬ НАЧИНАЕТСЯ ЗДЕСЬ</div><div className="art-stat"><span>01</span><div><strong>Цель задаёт направление</strong><small>Планируй. Тренируйся. Расти.</small></div><span className="art-arrow">↗</span></div><div className="art-figure">G<span>.</span></div></aside></main>

  const isAdmin = user?.role === 'admin'
  return <div className="app-shell"><aside className="sidebar"><div className="brand"><span className="brand-mark">G</span><span>GYM<span className="brand-ai">AI</span></span></div><p className="nav-label">МЕНЮ</p><div className="nav-item active"><span>▦</span>{isAdmin ? 'Абонементы' : 'Обзор'}</div>{!isAdmin && <><div className="nav-item" aria-disabled="true"><span>◷</span> Тренировки <small>скоро</small></div><div className="nav-item" aria-disabled="true"><span>⌁</span> Прогресс <small>скоро</small></div></>}<div className="sidebar-bottom"><div className="help-card"><span className="help-icon">✳</span><strong>{isAdmin ? 'Управляйте предложением' : 'Твой темп —'}<br />{isAdmin ? 'зала' : 'твой результат'}</strong><p>{isAdmin ? 'Создавайте и обновляйте абонементы.' : 'Регулярность важнее идеала.'}</p></div><button className="profile-mini" onClick={signOut}><span className="avatar">{isAdmin ? 'A' : client?.full_name?.[0] ?? 'G'}</span><span><strong>{isAdmin ? 'Администратор' : client?.full_name ?? 'Участник GymAI'}</strong><small>Выйти из аккаунта</small></span><span className="logout">↗</span></button></div></aside><main className="dashboard"><header className="topbar"><div><span className="breadcrumb">GYMAI <span>/</span> {isAdmin ? 'АДМИНИСТРИРОВАНИЕ' : 'ЛИЧНЫЙ КАБИНЕТ'}</span><h1>{isAdmin ? 'Управление абонементами' : `Добро пожаловать${client ? `, ${client.full_name.split(' ')[0]}` : ''}`} <span className="wave">✳</span></h1></div><div className="top-actions"><span className="today"><span className="live-dot"/> {isAdmin ? 'ПАНЕЛЬ АДМИНИСТРАТОРА' : 'ВАШ ПРОФИЛЬ'}</span><span className="avatar avatar-top">{isAdmin ? 'A' : client?.full_name?.[0] ?? 'G'}</span></div></header>
    {error && <div className="notice" role="alert">{error}</div>}{success && <div className="success-notice" role="status">{success}</div>}
    {isAdmin ? <>
      <section className="admin-intro"><span className="pill"><span className="live-dot"/> ПАНЕЛЬ АДМИНИСТРАТОРА</span><h2>Предложения вашего зала.</h2><p>Создавайте типы абонементов, меняйте условия и управляйте их доступностью для клиентов.</p><div className="admin-count"><strong>{membershipTypes.length}</strong><span>типов абонементов</span></div></section>
      <div className="admin-layout"><section className="admin-form-card"><div className="section-heading compact"><div><span className="eyebrow">{editingId === null ? 'НОВОЕ ПРЕДЛОЖЕНИЕ' : `РЕДАКТИРОВАНИЕ · №${editingId}`}</span><h2>{editingId === null ? 'Создать абонемент' : 'Изменить абонемент'}</h2></div></div><form className="membership-form" onSubmit={saveMembershipType}><label htmlFor="membership-name">Название</label><input id="membership-name" minLength={2} maxLength={80} value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="Например, Стандарт" required /><div className="form-row"><div><label htmlFor="membership-duration">Срок, дней</label><input id="membership-duration" type="number" min={1} max={3650} step={1} value={form.duration_days} onChange={e => setForm({ ...form, duration_days: Number(e.target.value) })} required /></div><div><label htmlFor="membership-price">Цена, сом</label><input id="membership-price" type="number" min={0.01} step="0.01" value={form.price} onChange={e => setForm({ ...form, price: Number(e.target.value) })} required /></div></div><label className="active-toggle"><input type="checkbox" checked={form.is_active} onChange={e => setForm({ ...form, is_active: e.target.checked })} /><span><strong>Показывать клиентам</strong><small>Неактивный тип останется в списке администратора.</small></span></label><div className="form-actions"><button className="primary-button" disabled={busy}>{busy ? 'Сохраняем…' : editingId === null ? 'Создать тип' : 'Сохранить изменения'} <span>↗</span></button>{editingId !== null && <button type="button" className="secondary-button" onClick={() => { setEditingId(null); setForm(emptyForm); setError('') }}>Отмена</button>}</div></form></section>
        <section className="admin-list"><div className="section-heading compact"><div><span className="eyebrow">КАТАЛОГ</span><h2>Типы абонементов</h2></div><span className="section-count">{membershipTypes.length} ВСЕГО</span></div>{membershipTypes.length === 0 ? <div className="empty-state">Типов пока нет. Создайте первый абонемент.</div> : <div className="membership-list">{membershipTypes.map(item => <article className="membership-row" key={item.id}><div className="membership-badge">{item.duration_days}<small>дн.</small></div><div className="membership-info"><strong>{item.name}</strong><span>{item.duration_days} дней · {item.price.toLocaleString('ru-RU')} сом</span></div><span className={`status-chip ${item.is_active ? 'status-active' : 'status-inactive'}`}>{item.is_active ? 'Активен' : 'Скрыт'}</span><button className="edit-button" onClick={() => startEdit(item)} aria-label={`Изменить ${item.name}`}>Изменить <span>↗</span></button></article>)}</div>}</section></div>
    </> : <>
      <section className="welcome-card"><div className="welcome-content"><span className="pill"><span className="live-dot"/> ТВОЯ ЦЕЛЬ</span><h2>{client ? goalNames[client.goal] ?? client.goal : 'Твой следующий уровень'}</h2><p>{client ? `Тренировочный ритм: ${client.days_per_week} ${client.days_per_week === 1 ? 'день' : client.days_per_week < 5 ? 'дня' : 'дней'} в неделю. Маленькие шаги складываются в большие результаты.` : 'Начни с малого — и преврати регулярность в результат.'}</p><a href="#membership-types" className="text-link">Абонементы <span>↓</span></a></div><div className="welcome-graphic"><div className="graphic-ring ring-a"/><div className="graphic-ring ring-b"/><span className="graphic-star">✳</span><span className="graphic-label">MOVE<br />FORWARD</span></div><span className="card-index">GYM / 001</span></section><div className="section-heading"><div><span className="eyebrow">ТВОЯ ОСНОВА</span><h2>Всё начинается с ритма.</h2></div><span className="section-count">01 — 03</span></div><section className="stats-grid"><article className="stat-card"><div className="stat-top"><span className="stat-icon lime">◷</span><span className="stat-overline">НЕДЕЛЬНЫЙ ПЛАН</span></div><strong>{client?.days_per_week ?? '—'}<small> дн.</small></strong><p>Тренировок в неделю</p><div className="week-dots">{Array.from({ length: 7 }, (_, i) => <i key={i} className={i < (client?.days_per_week ?? 0) ? 'filled' : ''}/>)}</div></article><article className="stat-card"><div className="stat-top"><span className="stat-icon peach">↗</span><span className="stat-overline">ТВОЙ УРОВЕНЬ</span></div><strong className="stat-word">{client ? levelNames[client.level] ?? client.level : '—'}</strong><p>Путь строится шаг за шагом</p><div className="level-line"><i className={client ? 'level-filled' : ''}/></div></article><article className="stat-card" id="profile"><div className="stat-top"><span className="stat-icon lilac">⌖</span><span className="stat-overline">ПРОФИЛЬ</span></div><strong>{client?.height_cm ?? '—'}<small> см</small></strong><p>{user?.email ?? 'Данные загрузятся после входа'}</p><span className="profile-link">Профиль подключён <span>✓</span></span></article></section>
      <section className="client-memberships" id="membership-types"><div className="section-heading"><div><span className="eyebrow">ДЛЯ ТВОИХ ЦЕЛЕЙ</span><h2>Абонементы зала.</h2></div><span className="section-count">{membershipTypes.length} ДОСТУПНО</span></div>{membershipTypes.length === 0 ? <div className="empty-state">Сейчас нет доступных типов абонементов.</div> : <div className="client-membership-grid">{membershipTypes.map(item => <article className="client-membership-card" key={item.id}><span className="membership-card-icon">✳</span><span className="eyebrow">GYM MEMBERSHIP · {item.duration_days} ДНЕЙ</span><h3>{item.name}</h3><div className="client-price">{item.price.toLocaleString('ru-RU')} <small>сом</small></div><p>Доступ в зал на {item.duration_days} дней.</p></article>)}</div>}</section>
    </>}
    <footer className="dashboard-footer"><span>GYMAI <span className="footer-dot">✳</span> ДВИГАЙСЯ В СВОЁМ ТЕМПЕ</span><span>МЕНЬШЕ ШУМА. БОЛЬШЕ ДВИЖЕНИЯ.</span></footer></main></div>
}
