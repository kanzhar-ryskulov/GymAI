import { FormEvent, useEffect, useState } from 'react'

type User = { id: number; email: string; role: string; registered_at: string }
type Client = { id: number; full_name: string; goal: string; level: string; days_per_week: number; height_cm: number }

async function api<T>(path: string, token: string): Promise<T> {
  const response = await fetch(path, { headers: { Authorization: `Bearer ${token}` } })
  if (!response.ok) throw new Error(response.status === 401 ? 'Сессия завершилась. Войдите снова.' : 'Не удалось загрузить данные профиля.')
  return response.json() as Promise<T>
}

const goalNames: Record<string, string> = { weight_loss: 'Снижение веса', muscle_gain: 'Набор мышц', endurance: 'Выносливость', maintenance: 'Поддержание формы' }
const levelNames: Record<string, string> = { beginner: 'Начинающий', intermediate: 'Средний', advanced: 'Продвинутый' }

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem('gymai_token') ?? '')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [user, setUser] = useState<User | null>(null)
  const [client, setClient] = useState<Client | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!token) return
    Promise.all([api<User>('/auth/me', token), api<Client>('/clients/me', token)])
      .then(([currentUser, profile]) => { setUser(currentUser); setClient(profile) })
      .catch((reason: Error) => { setError(reason.message); if (reason.message.includes('Сессия')) signOut() })
  }, [token])

  async function signIn(event: FormEvent) {
    event.preventDefault(); setError(''); setBusy(true)
    try {
      const response = await fetch('/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) })
      const data = await response.json()
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? 'Проверьте почту и пароль.' : 'Не удалось войти.')
      localStorage.setItem('gymai_token', data.access_token); setToken(data.access_token)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Ошибка соединения с сервером.') }
    finally { setBusy(false) }
  }

  function signOut() { localStorage.removeItem('gymai_token'); setToken(''); setUser(null); setClient(null) }

  if (!token) return <main className="login-shell"><section className="login-card"><div className="brand"><span className="brand-mark">G</span><span>GYM<span className="brand-ai">AI</span></span></div><p className="eyebrow">ЛИЧНЫЙ КАБИНЕТ</p><h1>Сильнее<br />с каждым днём.</h1><p className="login-copy">Тренировки, цели и прогресс — в одном месте.</p><form onSubmit={signIn}><label htmlFor="email">Электронная почта</label><input id="email" type="email" autoComplete="email" placeholder="you@example.com" value={email} onChange={e => setEmail(e.target.value)} required /><label htmlFor="password">Пароль</label><input id="password" type="password" autoComplete="current-password" placeholder="Введите пароль" value={password} onChange={e => setPassword(e.target.value)} required />{error && <p className="error">{error}</p>}<button className="primary-button" disabled={busy}>{busy ? 'Входим…' : 'Войти в кабинет'} <span>↗</span></button></form><p className="login-foot">Нет аккаунта? Регистрацию можно добавить следующим шагом.</p></section><aside className="login-art"><div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/><div className="art-caption"><span className="live-dot"/> ТВОЙ ПУТЬ НАЧИНАЕТСЯ ЗДЕСЬ</div><div className="art-stat"><span>01</span><div><strong>Цель задаёт направление</strong><small>Планируй. Тренируйся. Расти.</small></div><span className="art-arrow">↗</span></div><div className="art-figure">G<span>.</span></div></aside></main>

  return <div className="app-shell"><aside className="sidebar"><div className="brand"><span className="brand-mark">G</span><span>GYM<span className="brand-ai">AI</span></span></div><p className="nav-label">МЕНЮ</p><button className="nav-item active"><span>▦</span> Обзор</button><button className="nav-item" disabled><span>◷</span> Тренировки <small>скоро</small></button><button className="nav-item" disabled><span>⌁</span> Прогресс <small>скоро</small></button><div className="sidebar-bottom"><div className="help-card"><span className="help-icon">✳</span><strong>Твой темп —<br />твой результат</strong><p>Регулярность важнее идеала.</p></div><button className="profile-mini" onClick={signOut}><span className="avatar">{client?.full_name?.[0] ?? 'G'}</span><span><strong>{client?.full_name ?? 'Участник GymAI'}</strong><small>Выйти из аккаунта</small></span><span className="logout">↗</span></button></div></aside><main className="dashboard"><header className="topbar"><div><span className="breadcrumb">ЛИЧНЫЙ КАБИНЕТ <span>/</span> ОБЗОР</span><h1>Добро пожаловать{client ? `, ${client.full_name.split(' ')[0]}` : ''} <span className="wave">✳</span></h1></div><div className="top-actions"><span className="today"><span className="live-dot"/> ВАШ ПРОФИЛЬ</span><span className="avatar avatar-top">{client?.full_name?.[0] ?? 'G'}</span></div></header>{error && <div className="notice">{error}</div>}<section className="welcome-card"><div className="welcome-content"><span className="pill"><span className="live-dot"/> ТВОЯ ЦЕЛЬ</span><h2>{client ? goalNames[client.goal] ?? client.goal : 'Твой следующий уровень'}</h2><p>{client ? `Тренировочный ритм: ${client.days_per_week} ${client.days_per_week === 1 ? 'день' : client.days_per_week < 5 ? 'дня' : 'дней'} в неделю. Маленькие шаги складываются в большие результаты.` : 'Начни с малого — и преврати регулярность в результат.'}</p><a href="#profile" className="text-link">Мой профиль <span>↗</span></a></div><div className="welcome-graphic"><div className="graphic-ring ring-a"/><div className="graphic-ring ring-b"/><span className="graphic-star">✳</span><span className="graphic-label">MOVE<br />FORWARD</span></div><span className="card-index">GYM / 001</span></section><div className="section-heading"><div><span className="eyebrow">ТВОЯ ОСНОВА</span><h2>Всё начинается с ритма.</h2></div><span className="section-count">01 — 03</span></div><section className="stats-grid"><article className="stat-card"><div className="stat-top"><span className="stat-icon lime">◷</span><span className="stat-overline">НЕДЕЛЬНЫЙ ПЛАН</span></div><strong>{client?.days_per_week ?? '—'}<small> дн.</small></strong><p>Тренировок в неделю</p><div className="week-dots">{Array.from({ length: 7 }, (_, i) => <i key={i} className={i < (client?.days_per_week ?? 0) ? 'filled' : ''}/>)}</div></article><article className="stat-card"><div className="stat-top"><span className="stat-icon peach">↗</span><span className="stat-overline">ТВОЙ УРОВЕНЬ</span></div><strong className="stat-word">{client ? levelNames[client.level] ?? client.level : '—'}</strong><p>Путь строится шаг за шагом</p><div className="level-line"><i className={client ? 'level-filled' : ''}/></div></article><article className="stat-card" id="profile"><div className="stat-top"><span className="stat-icon lilac">⌖</span><span className="stat-overline">ПРОФИЛЬ</span></div><strong>{client?.height_cm ?? '—'}<small> см</small></strong><p>{user?.email ?? 'Данные загрузятся после входа'}</p><span className="profile-link">Профиль подключён <span>✓</span></span></article></section><footer className="dashboard-footer"><span>GYMAI <span className="footer-dot">✳</span> ДВИГАЙСЯ В СВОЁМ ТЕМПЕ</span><span>МЕНЬШЕ ШУМА. БОЛЬШЕ ДВИЖЕНИЯ.</span></footer></main></div>
}
