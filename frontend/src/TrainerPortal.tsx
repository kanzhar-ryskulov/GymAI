import { FormEvent, useEffect, useMemo, useState } from 'react'

type TrainerUser = { id: number; email: string; role: string; registered_at: string; full_name: string; avatar_data: string | null }
type TrainerClient = { id: number; full_name: string; goal: string; level: string; days_per_week: number }
type AssistantAdvice = { client: TrainerClient; period_days: number; completed_workouts: number; expected_workouts: number; adherence_percent: number; gym_visits: number; latest_weight_kg: number | null; previous_weight_kg: number | null; weight_change_kg?: number | null; assigned_tasks?: number; completed_tasks?: number; task_adherence_percent?: number | null; signals: string[]; recommendation: string; assistant_source?: 'ollama' | 'rules'; assistant_model?: string | null; disclaimer: string }
type ExercisePlan = { id: number; sets: number; repetitions: number; rest_seconds: number; exercise: { id: number; name: string; muscle_group: string; difficulty: string; description: string } }
type ProgramDay = { id: number; day_of_week: number; title: string; workout_items: ExercisePlan[] }
type MealPlan = { id: number; calories: number; protein_grams: number; fat_grams: number; carbs_grams: number; menu_example: string }
type ClientProgram = { id: number; client_id: number; name: string; goal: string; fitness_level: string; version: number; is_active: boolean; assigned_by_user_id: number | null; created_at: string; workout_days: ProgramDay[]; meal_plans: MealPlan[] }
type WorkoutDayDraft = { day_of_week: number; title: string; exercises: string; sets: string; repetitions: string; rest_seconds: string }
type MealDraft = { calories: string; protein_grams: string; fat_grams: string; carbs_grams: string; menu_example: string }
type Props = { token: string; user: TrainerUser; onLogout: () => void }
type Tab = 'clients' | 'workouts' | 'nutrition'

async function trainerApi<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Authorization', `Bearer ${token}`)
  if (init.body) headers.set('Content-Type', 'application/json')
  const response = await fetch(path, { ...init, headers })
  const type = response.headers.get('content-type') ?? ''
  if (!type.includes('application/json')) {
    const raw = await response.text()
    if (raw.trimStart().startsWith('<')) throw new Error('API вернул страницу сайта вместо данных. Обновите frontend-контейнер: docker compose up --build -d frontend')
    throw new Error(raw || 'Сервер вернул пустой ответ.')
  }
  const body = await response.json()
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Не удалось выполнить запрос.')
  return body as T
}

const weekdays = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
const goals: Record<string, string> = { weight_loss: 'Снижение веса', muscle_gain: 'Набор мышц', endurance: 'Выносливость', maintenance: 'Поддержание формы' }
const levels: Record<string, string> = { beginner: 'Начинающий', intermediate: 'Средний', advanced: 'Продвинутый' }
const emptyMeal: MealDraft = { calories: '2000', protein_grams: '120', fat_grams: '70', carbs_grams: '220', menu_example: '' }
const newWorkoutDay = (weekday: number, index: number): WorkoutDayDraft => ({ day_of_week: weekday, title: `Тренировка ${String.fromCharCode(65 + index)}`, exercises: '', sets: '3', repetitions: '10', rest_seconds: '60' })

export default function TrainerPortal({ token, user, onLogout }: Props) {
  const [clients, setClients] = useState<TrainerClient[]>([])
  const [selected, setSelected] = useState<number | null>(null)
  const [query, setQuery] = useState('')
  const [tab, setTab] = useState<Tab>('clients')
  const [advice, setAdvice] = useState<AssistantAdvice | null>(null)
  const [program, setProgram] = useState<ClientProgram | null>(null)
  const [workoutName, setWorkoutName] = useState('План тренировок')
  const [workoutDays, setWorkoutDays] = useState<WorkoutDayDraft[]>([newWorkoutDay(1, 0)])
  const [meal, setMeal] = useState<MealDraft>(emptyMeal)
  const [clientLoading, setClientLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  useEffect(() => {
    let cancelled = false
    trainerApi<TrainerClient[]>('/trainer/clients', token)
      .then(items => { if (!cancelled) setClients(items) })
      .catch(reason => { if (!cancelled) setError(reason instanceof Error ? reason.message : 'Не удалось загрузить клиентов.') })
      .finally(() => { if (!cancelled) setClientLoading(false) })
    return () => { cancelled = true }
  }, [token])

  useEffect(() => {
    if (selected === null) { setAdvice(null); setProgram(null); return }
    let cancelled = false
    setDetailLoading(true); setError(''); setSuccess(''); setAdvice(null); setProgram(null)
    Promise.all([
      trainerApi<AssistantAdvice>(`/trainer/clients/${selected}/assistant`, token),
      trainerApi<ClientProgram | null>(`/trainer/clients/${selected}/plan`, token),
    ]).then(([clientAdvice, clientProgram]) => {
      if (cancelled) return
      setAdvice(clientAdvice); setProgram(clientProgram)
      setWorkoutName(clientProgram?.name ?? 'План тренировок')
      const days = clientProgram?.workout_days ?? []
      setWorkoutDays(days.length ? days.map((day) => ({
        day_of_week: day.day_of_week,
        title: day.title,
        exercises: day.workout_items.map(item => item.exercise.name).join('\n'),
        sets: String(day.workout_items[0]?.sets ?? 3),
        repetitions: String(day.workout_items[0]?.repetitions ?? 10),
        rest_seconds: String(day.workout_items[0]?.rest_seconds ?? 60),
      })) : [newWorkoutDay(1, 0)])
      const mealPlans = clientProgram?.meal_plans ?? []
      const mealPlan = mealPlans[mealPlans.length - 1]
      setMeal(mealPlan ? {
        calories: String(mealPlan.calories), protein_grams: String(mealPlan.protein_grams),
        fat_grams: String(mealPlan.fat_grams), carbs_grams: String(mealPlan.carbs_grams),
        menu_example: mealPlan.menu_example,
      } : emptyMeal)
    }).catch(reason => {
      if (!cancelled) setError(reason instanceof Error ? reason.message : 'Не удалось загрузить профиль клиента.')
    }).finally(() => { if (!cancelled) setDetailLoading(false) })
    return () => { cancelled = true }
  }, [selected, token])

  const selectedClient = clients.find(client => client.id === selected) ?? null
  const visibleClients = useMemo(() => clients.filter(client => client.full_name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())), [clients, query])

  function addWorkoutDay() {
    if (workoutDays.length >= 7) return
    const used = new Set(workoutDays.map(day => day.day_of_week))
    const weekday = weekdays.findIndex((_, index) => !used.has(index + 1)) + 1
    setWorkoutDays(days => [...days, newWorkoutDay(weekday, days.length)])
  }

  function updateWorkoutDay(index: number, field: keyof WorkoutDayDraft, value: string) {
    setWorkoutDays(days => days.map((day, dayIndex) => dayIndex === index
      ? { ...day, [field]: field === 'day_of_week' ? Number(value) : value }
      : day))
  }

  async function saveWorkoutPlan(event: FormEvent) {
    event.preventDefault()
    if (selected === null) return
    setSaving(true); setError(''); setSuccess('')
    try {
      const updated = await trainerApi<ClientProgram>(`/trainer/clients/${selected}/workout-plan`, token, {
        method: 'PUT',
        body: JSON.stringify({
          name: workoutName,
          days: workoutDays.map(day => ({
            day_of_week: day.day_of_week,
            title: day.title,
            exercises: day.exercises.split(/\r?\n/).map(name => name.trim()).filter(Boolean).map(name => ({
              name, muscle_group: 'Общее', sets: Number(day.sets),
              repetitions: Number(day.repetitions), rest_seconds: Number(day.rest_seconds),
            })),
          })),
        }),
      })
      setProgram(updated)
      setSuccess('Тренировочный план сохранён и уже доступен клиенту в разделе «Тренировки».')
      setClients(current => current.map(client => client.id === selected ? { ...client, days_per_week: updated.workout_days.length } : client))
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось сохранить план.') }
    finally { setSaving(false) }
  }

  async function saveMealPlan(event: FormEvent) {
    event.preventDefault()
    if (selected === null) return
    setSaving(true); setError(''); setSuccess('')
    try {
      const updatedMeal = await trainerApi<MealPlan>(`/trainer/clients/${selected}/meal-plan`, token, {
        method: 'PUT',
        body: JSON.stringify({
          calories: Number(meal.calories), protein_grams: Number(meal.protein_grams),
          fat_grams: Number(meal.fat_grams), carbs_grams: Number(meal.carbs_grams),
          menu_example: meal.menu_example,
        }),
      })
      setProgram(current => current ? { ...current, assigned_by_user_id: user.id, meal_plans: [updatedMeal] } : current)
      setSuccess('План питания сохранён и отображается клиенту в разделе «Тренировки».')
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Не удалось сохранить план питания.') }
    finally { setSaving(false) }
  }

  const tabs: { id: Tab; title: string; icon: string }[] = [
    { id: 'clients', title: 'Клиенты', icon: '♙' },
    { id: 'workouts', title: 'Тренировки', icon: '◷' },
    { id: 'nutrition', title: 'Питание', icon: '✳' },
  ]

  return <div className="trainer-workspace">
    <header className="trainer-header"><div className="trainer-brand"><span className="trainer-brand-mark">G</span><span>GYMAI <span className="trainer-brand-accent">COACH</span></span></div><div className="trainer-header-meta"><span>{user.full_name}</span><button type="button" className="secondary-button" onClick={onLogout}>Выйти</button></div></header>
    <main className="trainer-main">
      <div className="trainer-heading"><div><span className="eyebrow">РАБОЧЕЕ МЕСТО ТРЕНЕРА</span><h1>Тренерская панель <span className="wave">✳</span></h1><p>Клиенты, тренировочные планы и питание — в одном месте.</p></div><span className="trainer-period">◷ &nbsp;ПЕРСОНАЛЬНАЯ РАБОТА</span></div>
      <nav className="trainer-tabs" aria-label="Разделы тренерской панели">{tabs.map(item => <button type="button" key={item.id} className={`trainer-tab ${tab === item.id ? 'active' : ''}`} onClick={() => { setTab(item.id); setError(''); setSuccess('') }}><span>{item.icon}</span>{item.title}</button>)}</nav>
      {error && <div className="trainer-notice" role="alert"><span>!</span><div><strong>Не удалось выполнить действие</strong>{error}</div></div>}
      {success && <div className="trainer-success" role="status"><span>✓</span>{success}</div>}
      <div className="trainer-layout">
        <aside className="trainer-client-panel"><div className="trainer-panel-head"><strong>Мои клиенты</strong><span className="trainer-count">{clients.length}</span></div><div className="trainer-search"><span>⌕</span><input aria-label="Поиск клиента" placeholder="Найти клиента" value={query} onChange={event => setQuery(event.target.value)}/></div>{clientLoading ? <div className="trainer-empty-list">Загружаем список клиентов…</div> : visibleClients.length ? <div className="trainer-client-list">{visibleClients.map(client => <button type="button" className={`trainer-client-option ${selected === client.id ? 'selected' : ''}`} key={client.id} onClick={() => setSelected(client.id)}><span className="trainer-client-avatar">{client.full_name.trim().charAt(0).toUpperCase()}</span><span className="trainer-client-copy"><strong>{client.full_name}</strong><small>{goals[client.goal] ?? client.goal} · {client.days_per_week} трен./нед.</small></span><span className="trainer-client-chevron">›</span></button>)}</div> : <div className="trainer-empty-list">{query ? 'Совпадений не найдено.' : 'Клиентов пока нет. Попросите администратора назначить вам клиентов.'}</div>}</aside>
        <section className="trainer-content-panel">
          {!selectedClient ? <div className="trainer-welcome"><span className="trainer-welcome-icon">✳</span><h2>Выберите клиента</h2><p>Сначала выберите клиента слева. Здесь появятся его прогресс и инструменты для назначения плана.</p></div> : <>
            <div className="trainer-content-top"><span className="eyebrow">{tab === 'clients' ? 'ПРОФИЛЬ КЛИЕНТА' : tab === 'workouts' ? 'ПЛАН ТРЕНИРОВОК' : 'ПЛАН ПИТАНИЯ'}</span><h2>{selectedClient.full_name}</h2><p>{goals[selectedClient.goal] ?? selectedClient.goal} · {levels[selectedClient.level] ?? selectedClient.level} · {selectedClient.days_per_week} тренировок в неделю</p></div>
            <div className="trainer-tab-body">
              {detailLoading ? <div className="trainer-loading">Загружаем данные клиента…</div> : tab === 'clients' ? <>
                <div className="trainer-metric-grid"><div className="trainer-metric"><span>Тренировки · 28 дней</span><strong>{advice?.completed_workouts ?? '—'}<small> / {advice?.expected_workouts ?? '—'}</small></strong></div><div className="trainer-metric"><span>Выполнение плана</span><strong>{advice ? `${advice.adherence_percent}%` : '—'}</strong></div><div className="trainer-metric"><span>Посещения зала</span><strong>{advice?.gym_visits ?? '—'}</strong></div></div>
                <div className="trainer-advice"><div className="trainer-advice-title"><span className="trainer-advice-icon">✳</span><strong>Помощник тренера</strong><small>{advice?.assistant_source === 'ollama' ? `Локальная модель ${advice.assistant_model ?? ''}` : advice ? 'Резервные правила' : 'Анализируем данные…'}</small></div><p>{advice?.recommendation ?? 'Данных пока недостаточно для рекомендации.'}</p><div className="trainer-signals">{advice?.signals.map((signal, index) => <span className="trainer-signal" key={index}>↗ &nbsp;{signal}</span>)}</div></div><p className="trainer-disclaimer">{advice?.disclaimer}</p>
                <div className="trainer-overview-actions"><button type="button" className="secondary-button" onClick={() => setTab('workouts')}>Назначить тренировку <span>↗</span></button><button type="button" className="secondary-button" onClick={() => setTab('nutrition')}>Составить питание <span>↗</span></button></div>
              </> : tab === 'workouts' ? <form className="trainer-plan-form" onSubmit={saveWorkoutPlan}>
                <label className="trainer-form-label">Название плана<input value={workoutName} onChange={event => setWorkoutName(event.target.value)} minLength={2} maxLength={120} required/></label>
                <div className="trainer-form-section-head"><div><strong>Тренировочные дни</strong><small>Добавь занятия и упражнения. Каждое упражнение введи с новой строки.</small></div><button type="button" className="trainer-add-button" onClick={addWorkoutDay} disabled={workoutDays.length >= 7}>＋ Добавить день</button></div>
                {workoutDays.map((day, index) => <article className="trainer-day-editor" key={index}><div className="trainer-day-editor-head"><span className="trainer-day-number">{String(index + 1).padStart(2, '0')}</span><label>День недели<select value={day.day_of_week} onChange={event => updateWorkoutDay(index, 'day_of_week', event.target.value)}>{weekdays.map((name, dayIndex) => <option key={name} value={dayIndex + 1} disabled={workoutDays.some((other, otherIndex) => otherIndex !== index && other.day_of_week === dayIndex + 1)}>{name}</option>)}</select></label><label>Фокус тренировки<input value={day.title} onChange={event => updateWorkoutDay(index, 'title', event.target.value)} maxLength={120} required placeholder="Например, Ноги и корпус"/></label>{workoutDays.length > 1 && <button type="button" className="trainer-remove-button" onClick={() => setWorkoutDays(days => days.filter((_, dayIndex) => dayIndex !== index))} aria-label="Удалить день">×</button>}</div><label className="trainer-form-label">Упражнения<textarea value={day.exercises} onChange={event => updateWorkoutDay(index, 'exercises', event.target.value)} rows={4} placeholder={'Приседания\nЖим гантелей\nПланка'} required/></label><div className="trainer-exercise-settings"><label>Подходы<input type="number" min={1} max={20} value={day.sets} onChange={event => updateWorkoutDay(index, 'sets', event.target.value)} required/></label><label>Повторения<input type="number" min={1} max={100} value={day.repetitions} onChange={event => updateWorkoutDay(index, 'repetitions', event.target.value)} required/></label><label>Отдых, сек.<input type="number" min={0} max={900} value={day.rest_seconds} onChange={event => updateWorkoutDay(index, 'rest_seconds', event.target.value)} required/></label></div></article>)}
                <div className="trainer-save-row"><span>План появится у клиента в разделе «Тренировки».</span><button className="primary-button" disabled={saving || !selected}>{saving ? 'Сохраняем…' : 'Назначить план'} <span>↗</span></button></div>
              </form> : <form className="trainer-plan-form" onSubmit={saveMealPlan}>
                <div className="trainer-form-section-head"><div><strong>Цель на день</strong><small>Укажи ориентир по калориям и макронутриентам.</small></div></div><div className="trainer-nutrition-fields"><label>Калории<input type="number" min={500} max={10000} value={meal.calories} onChange={event => setMeal(current => ({ ...current, calories: event.target.value }))} required/><small>ккал / день</small></label><label>Белки<input type="number" min={0} max={500} step="0.1" value={meal.protein_grams} onChange={event => setMeal(current => ({ ...current, protein_grams: event.target.value }))} required/><small>граммов</small></label><label>Жиры<input type="number" min={0} max={500} step="0.1" value={meal.fat_grams} onChange={event => setMeal(current => ({ ...current, fat_grams: event.target.value }))} required/><small>граммов</small></label><label>Углеводы<input type="number" min={0} max={1000} step="0.1" value={meal.carbs_grams} onChange={event => setMeal(current => ({ ...current, carbs_grams: event.target.value }))} required/><small>граммов</small></label></div><label className="trainer-form-label">Меню и рекомендации<textarea value={meal.menu_example} onChange={event => setMeal(current => ({ ...current, menu_example: event.target.value }))} rows={9} minLength={3} maxLength={5000} required placeholder={'Завтрак — овсянка, творог и ягоды\nОбед — курица, гречка и овощи\nПерекус — йогурт и фрукт\nУжин — рыба и салат'}/></label><p className="trainer-nutrition-note">Питание — ориентир для клиента и не заменяет рекомендации врача или диетолога.</p><div className="trainer-save-row"><span>Клиент увидит меню и БЖУ в своём плане.</span><button className="primary-button" disabled={saving || !selected}>{saving ? 'Сохраняем…' : 'Назначить питание'} <span>↗</span></button></div>
              </form>}
            </div>
          </>}
        </section>
      </div>
    </main>
  </div>
}
