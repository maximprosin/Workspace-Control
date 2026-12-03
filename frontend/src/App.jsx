import { useEffect, useMemo, useState } from 'react'
import {
  LayoutDashboard, ClipboardCheck, Package, Users, CalendarDays,
  Search, Bell, Plus, ChevronRight, AlertTriangle,
  TrendingUp, Boxes, ArrowUpRight, LogOut, X, Minus,
  FolderUp, Settings, Upload, Download, Trash2, Pencil,
  ChevronDown, Tags, MapPin, RotateCcw, Sparkles,
  ShoppingCart, Check, ChevronUp, CircleDollarSign
} from 'lucide-react'
import './App.css'

// Клиент приложения: интерфейс разбит на страницы-компоненты, API и авторизация общие для всех разделов.
const API = `${window.location.protocol}//${window.location.hostname}:8000/api`
const RELEASES = [
  {
    version: '1.1.0',
    date: '3 декабря 2026',
    changes: [
      'Добавлены личные и общие заказы с архивом и приёмкой товаров на склад.',
      'Подзадачи отмечаются по отдельности, прогресс задачи рассчитывается автоматически.',
      'Добавлены аналитика длительности смен и почасовые ставки сотрудников.',
    ],
  },
  {
    version: '1.0.1',
    date: '3 декабря 2026',
    changes: [
      'Добавлены редактирование и удаление смен с проверкой прав сотрудника.',
      'Администратор может назначать задачи любому активному сотруднику, включая себя.',
      'Добавлена эта история обновлений.',
      'Внедрены миграции базы данных Alembic и безопасное обновление сервера.',
    ],
  },
  {
    version: '1.0.0',
    date: 'Первый выпуск',
    changes: [
      'Запущены задачи, склад, учёт рабочего времени, сотрудники и файловое хранилище.',
      'Добавлены роли, персональные настройки интерфейса и уведомления.',
    ],
  },
]

function api(path, options = {}) {
  // Токен добавляется централизованно, а ошибки FastAPI превращаются в сообщения для интерфейса.
  const token = localStorage.getItem('token')
  return fetch(API + path, {
    ...options,
    headers: {'Content-Type': 'application/json', ...(token ? {Authorization: `Bearer ${token}`} : {}), ...options.headers},
  }).then(async r => {
    const data = await r.json().catch(() => ({}))
    if (!r.ok) throw new Error(data.detail || 'Ошибка запроса')
    return data
  })
}

function externalHref(value) {
  // Ссылки из заказов открываются только по HTTP(S), остальные значения показываются как обычный текст.
  const candidate=value.trim()
  if(!candidate)return null
  try {
    const parsed=new URL(/^https?:\/\//i.test(candidate)?candidate:`https://${candidate}`)
    return ['http:','https:'].includes(parsed.protocol)?parsed.href:null
  } catch { return null }
}

function App() {
  // Здесь живёт оболочка приложения: вход, активная страница, общие настройки и переходы между разделами.
  const [user, setUser] = useState(() => JSON.parse(localStorage.getItem('user') || 'null'))
  const [page, setPage] = useState('dashboard')
  const [mobileMenu, setMobileMenu] = useState(false)
  const [prefs, setPrefs] = useState({theme:'violet',density:'comfortable',font_scale:100,accent:'violet'})
  const [notifications, setNotifications] = useState({items:[],unread:0})
  const [notificationsOpen,setNotificationsOpen]=useState(false)
  const [inventoryFilter,setInventoryFilter]=useState('all')
  const [inventoryExpanded,setInventoryExpanded]=useState(['inventory','categories','locations'].includes(page))
  const [orderForStock,setOrderForStock]=useState(null)

  useEffect(() => {
    if (!user) return
    api('/preferences').then(setPrefs).catch(()=>{})
    api('/notifications').then(setNotifications).catch(()=>{})
  }, [user])

  useEffect(() => {
    if (!user) {
      document.documentElement.dataset.theme = 'violet'
      document.documentElement.dataset.accent = 'violet'
      document.documentElement.style.fontSize = ''
      document.documentElement.style.setProperty('--font-scale','1')
      document.documentElement.dataset.density = 'comfortable'
      return
    }
    document.documentElement.dataset.theme = prefs.theme
    document.documentElement.dataset.accent = prefs.accent
    document.documentElement.style.fontSize = `${prefs.font_scale}%`
    document.documentElement.style.setProperty('--font-scale',String(prefs.font_scale/100))
    document.documentElement.dataset.density = prefs.density
  }, [prefs,user])

  async function toggleNotifications() {
    setNotificationsOpen(v => !v)
    if (notifications.unread) {
      await api('/notifications/read', {method:'POST'})
      setNotifications(v => ({...v, unread:0, items:v.items.map(i => ({...i, read:1}))}))
    }
  }

  async function readAllNotifications() {
    await api('/notifications/read', {method:'POST'})
    setNotifications(v=>({...v, unread:0, items:v.items.map(i=>({...i,read:1}))}))
  }

  async function removeNotification(id) {
    await api('/notifications/'+id,{method:'DELETE'})
    setNotifications(v=>({...v, unread:v.items.find(i=>i.id===id&&!i.read)?Math.max(0,v.unread-1):v.unread, items:v.items.filter(i=>i.id!==id)}))
  }

  function logout() {
    localStorage.removeItem('token')
    localStorage.removeItem('user')
    setUser(null)
    setNotifications({items:[],unread:0})
    setNotificationsOpen(false)
    setPrefs({theme:'violet',density:'comfortable',font_scale:100,accent:'violet'})
  }

  if (!user) return <Login onLogin={(u) => setUser(u)} />

  const nav = [
    ['dashboard', 'Обзор', LayoutDashboard],
    ['tasks', 'Задачи', ClipboardCheck],
    ['orders', 'Заказы', ShoppingCart],
    ['time', 'Учёт времени', CalendarDays],
    ['whats-new', 'Что нового?', Sparkles],
    ['files', 'Файлы', FolderUp],
    ['settings', 'Настройки', Settings],
    ...(user.role === 'admin' ? [['team', 'Сотрудники', Users]] : []),
  ]

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileMenu ? 'open' : ''}`}>
        <button className="brand" onClick={() => setPage('dashboard')}>
          <span className="brand-mark"><Boxes size={20} /></span>
          <span>Workspace</span>
        </button>
        <nav>
          {nav.map(([id, label, Icon]) => (
          <button key={id} className={page === id ? 'active' : ''} onClick={() => { setPage(id); setMobileMenu(false) }}>
            <Icon size={19} /><span>{label}</span>
          </button>
          ))}
          <button className={`nav-parent ${['inventory','categories','locations'].includes(page)?'active':''}`} aria-expanded={inventoryExpanded} onClick={()=>{setInventoryExpanded(v=>!v);setPage('inventory')}}>
          <Package size={19}/><span>Склад</span>{inventoryExpanded?<ChevronDown size={16}/>:<ChevronRight size={16}/>}
          </button>
          {inventoryExpanded&&<div className="nav-submenu">
          {[['inventory','Предметы',Package],['categories','Категории',Tags],['locations','Места хранения',MapPin]].map(([id,label,Icon])=><button key={id} className={page===id?'active':''} onClick={()=>{setPage(id);setMobileMenu(false)}}><Icon size={16}/><span>{label}</span></button>)}
          </div>}
        </nav>
        <div className="sidebar-foot">
          <div className="mini-profile">
            <div className="avatar">{user.name.split(' ').map(n => n[0]).slice(0, 2).join('')}</div>
            <div><strong>{user.name}</strong><span>{user.role === 'admin' ? 'Администратор' : 'Сотрудник'}</span></div>
          </div>
          <button className="icon-button" title="Выйти" onClick={logout}><LogOut size={18}/></button>
        </div>
      </aside>
      {mobileMenu && <div className="overlay" onClick={() => setMobileMenu(false)} />}
      <main>
        <header className="topbar">
          <button className="menu-button" onClick={() => setMobileMenu(true)}>☰</button>
          <div className="search"><Search size={17}/><input placeholder="Поиск по системе…" /></div>
          <div className="notification-wrap">
            <button className="icon-button" onClick={toggleNotifications}><Bell size={19}/>{notifications.unread>0&&<span className="notification-dot">{notifications.unread}</span>}</button>
            {notificationsOpen&&<div className="notification-menu"><div className="notification-head"><b>Уведомления</b><button className="text-button" onClick={readAllNotifications}>Прочитать все</button></div>{notifications.items.length?notifications.items.map(n=><div className={`notification-item ${n.read?'read':''}`} key={n.id} onClick={()=>removeNotification(n.id)} onContextMenu={e=>{e.preventDefault();if(n.target_type==='task')setPage('tasks');if(n.target_type==='file')setPage('files');if(n.target_type==='inventory')setPage('inventory');setNotificationsOpen(false)}}><b>{n.title}</b><span>{n.message}</span></div>):<Empty text="Уведомлений пока нет"/>}</div>}
          </div>
        </header>
        <section className="content">
          {page === 'dashboard' && <Dashboard user={user} openTasks={() => setPage('tasks')} openInventory={(filter='all')=>{setInventoryFilter(filter);setPage('inventory')}} />}
          {page === 'tasks' && <Tasks user={user} />}
          {page === 'orders' && <Orders user={user} onReceive={(order)=>{setOrderForStock(order);setInventoryExpanded(true);setPage('inventory')}} />}
          {page === 'whats-new' && <WhatsNew />}
          {page === 'inventory' && <Inventory initialFilter={inventoryFilter} initialOrder={orderForStock} onOrderHandled={()=>{setOrderForStock(null);setPage('orders')}} />}
          {page === 'categories' && <InventoryReference kind="categories" />}
          {page === 'locations' && <InventoryReference kind="locations" />}
          {page === 'time' && <TimeBoard user={user} />}
          {page === 'files' && <Files user={user} />}
          {page === 'settings' && <SettingsPage user={user} setUser={setUser} prefs={prefs} setPrefs={setPrefs} />}
          {page === 'team' && <Team currentUser={user} />}
        </section>
      </main>
    </div>
  )
}

function Login({ onLogin }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setLoading(true); setError('')
    try {
      const data = await api('/login', {method: 'POST', body: JSON.stringify({username, password})})
      localStorage.setItem('token', data.token)
      localStorage.setItem('user', JSON.stringify(data.user))
      onLogin(data.user)
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }

  return (
    <div className="login-page">
      <div className="login-visual">
        <div className="login-brand"><span className="brand-mark"><Boxes size={21}/></span><b>Workspace</b></div>
        <div className="visual-copy">
          <span>CONTROL CENTER</span>
          <h1>Всё важное<br/>в одном месте.</h1>
          <p>Задачи, склад и рабочее время — понятно, быстро и без лишнего шума.</p>
        </div>
        <div className="visual-grid"/>
      </div>
      <form className="login-card" onSubmit={submit} autoComplete="off">
        <span className="eyebrow">ДОБРО ПОЖАЛОВАТЬ</span>
        <h2>Войдите в аккаунт</h2>
        <label>Логин<input value={username} onChange={e => setUsername(e.target.value)} required autoComplete="off" /></label>
        <label>Пароль<input type="password" value={password} onChange={e => setPassword(e.target.value)} required autoComplete="new-password" /></label>
        {error && <div className="form-error">{error}</div>}
        <button className="primary wide" disabled={loading}>{loading ? 'Вход…' : 'Войти'} <ChevronRight size={18}/></button>
      </form>
    </div>
  )
}

// Общие заголовок страницы и карточки обновлений используются разными разделами.
function PageTitle({ eyebrow, title, action }) {
  return <div className="page-title"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1></div>{action&&<div className="page-actions">{action}</div>}</div>
}

function WhatsNew() {
  return <>
    <PageTitle eyebrow="ИСТОРИЯ ВЕРСИЙ" title="Что нового?" />
    <div className="release-list">
      {RELEASES.map((release, index) => <article className={`release-card ${index === 0 ? 'current' : ''}`} key={release.version}>
        <div className="release-heading">
          <div><span className="eyebrow">{index === 0 ? 'ТЕКУЩАЯ ВЕРСИЯ' : release.date}</span><h2>Версия {release.version}</h2></div>
          {index === 0 && <span className="release-badge">Актуально</span>}
        </div>
        <ul>{release.changes.map(change => <li key={change}>{change}</li>)}</ul>
      </article>)}
    </div>
  </>
}

// Главный экран собирает короткие сводки и открывает нужный раздел по клику на показатель.
function Dashboard({ user, openTasks, openInventory }) {
  const [stats, setStats] = useState(null)
  const [tasks, setTasks] = useState([])
  useEffect(() => {
    api('/stats').then(setStats)
    api('/tasks').then(setTasks)
  }, [])
  const completion = stats?.tasks ? Math.round(stats.done / stats.tasks * 100) : 0
  return <>
    <PageTitle eyebrow={user.role === 'admin' ? 'АДМИНИСТРАТОР' : 'МОЙ КОМПОНЕНТ'} title={`С возвращением, ${user.name.split(' ')[0]}`} />
    <div className="metrics">
      <Metric icon={ClipboardCheck} label="Активные задачи" value={stats ? stats.tasks : '—'} detail={`${stats?.done || 0} завершено`} tone="violet" onClick={openTasks}/>
      <Metric icon={Boxes} label="На складе" value={stats ? stats.inventory : '—'} detail="единиц товара" tone="blue" onClick={()=>openInventory('all')}/>
      <Metric icon={AlertTriangle} label="Низкий запас" value={stats ? stats.low_stock : '—'} detail="требуют внимания" tone="orange" onClick={()=>openInventory('low')}/>
      <Metric icon={TrendingUp} label="Выполнение" value={`${completion}%`} detail="общий прогресс" tone="green"/>
    </div>
    <div className="dashboard-grid">
      <div className="panel">
        <div className="panel-head"><div><span className="eyebrow">АКТУАЛЬНО</span><h3>Задачи</h3></div><button className="text-button" onClick={openTasks}>Все задачи <ArrowUpRight size={16}/></button></div>
        <div className="task-list">
          {tasks.slice(0, 5).map(task => <div className="task-row" key={task.id}>
            <button className={`check ${task.status === 'done' ? 'checked' : ''}`} onClick={async()=>{await api(`/tasks/${task.id}`,{method:'PATCH',body:JSON.stringify(task.status==='done'?{status:'todo',progress:0}:{status:'done',progress:100})});const [s,t]=await Promise.all([api('/stats'),api('/tasks')]);setStats(s);setTasks(t)}} />
            <div className="task-main"><strong>{task.title}</strong><span>{task.assignee_name || 'Без исполнителя'} · до {task.due_date || 'без срока'}</span></div>
            <span className={`status ${task.status}`}>{task.status === 'done' ? 'Готово' : task.status === 'in_progress' ? 'В работе' : 'Новая'}</span>
          </div>)}
          {!tasks.length && <Empty text="Задач пока нет"/>}
        </div>
      </div>
      <div className="panel progress-panel">
        <span className="eyebrow">ПРОГРЕСС НЕДЕЛИ</span>
        <div className="progress-ring" style={{'--p': `${completion * 3.6}deg`}}><div><strong>{completion}%</strong><span>выполнено</span></div></div>
        <div className="progress-caption"><span><i className="dot violet"/>Активно</span><strong>{stats?.tasks - stats?.done || 0}</strong></div>
      </div>
    </div>
  </>
}

function Metric({icon: Icon, label, value, detail, tone, onClick}) {
  return <button className="metric" onClick={onClick}><div className={`metric-icon ${tone}`}><Icon size={20}/></div><span>{label}</span><strong>{value}</strong><small>{detail}</small></button>
}

// Список задач загружает карточки и отправляет изменения статуса, заметок и отдельных подзадач в API.
function Tasks({ user }) {
  const [tasks, setTasks] = useState([])
  const [users, setUsers] = useState([])
  const [filter, setFilter] = useState('all')
  const [priorityFilter,setPriorityFilter]=useState('all')
  const [assigneeFilter,setAssigneeFilter]=useState('all')
  const [dateSort,setDateSort]=useState('nearest')
  const [modal, setModal] = useState(false)
  const [error,setError]=useState('')
  const [openAccordion,setOpenAccordion]=useState(null)
  useEffect(() => { api('/tasks').then(setTasks); if (user.role === 'admin') api('/users').then(setUsers) }, [user.role])
  async function refreshTasks(){setTasks(await api('/tasks'))}
  async function updateTask(id, data) {
    try { await api(`/tasks/${id}`, {method:'PATCH', body:JSON.stringify(data)}); await refreshTasks();setError('');return true }
    catch(e){setError(e.message);return false}
  }
  async function toggleStep(task,step,done) {
    try {await api(`/tasks/${task.id}/steps/${step.id}`,{method:'PATCH',body:JSON.stringify({done})});await refreshTasks();setError('')}
    catch(e){setError(e.message)}
  }
  async function createTask(data) {
    try {await api('/tasks', {method:'POST', body:JSON.stringify(data)});await refreshTasks();setModal(false);setError('')}
    catch(e){setError(e.message)}
  }
  async function deleteTask(task) {
    if(!confirm(`Удалить задачу «${task.title}»?`))return
    try { await api(`/tasks/${task.id}`,{method:'DELETE'});setTasks(await api('/tasks'));setError('') }
    catch(e){setError(e.message)}
  }
  let filtered = tasks.filter(t =>
    (filter === 'all' || t.status === filter) &&
    (priorityFilter === 'all' || t.priority === priorityFilter) &&
    (assigneeFilter === 'all' || String(t.assignee_id) === assigneeFilter)
  )
  filtered = [...filtered].sort((a,b)=>{
    const ad=a.due_date||'9999-12-31', bd=b.due_date||'9999-12-31'
    return dateSort==='nearest'?ad.localeCompare(bd):bd.localeCompare(ad)
  })
  return <>
    <PageTitle eyebrow="РАБОЧИЕ ПРОЦЕССЫ" title="Задачи" action={user.role === 'admin' && <button className="primary" onClick={() => setModal(true)}><Plus size={18}/>Новая задача</button>} />
    <div className="tabs">
      {[['all','Все'],['todo','Новые'],['in_progress','В работе'],['done','Готово']].map(([id,label]) => <button key={id} className={filter === id ? 'active':''} onClick={()=>setFilter(id)}>{label}<b>{id === 'all' ? tasks.length : tasks.filter(t=>t.status===id).length}</b></button>)}
    </div>
    <div className="task-toolbar">
      <select value={priorityFilter} onChange={e=>setPriorityFilter(e.target.value)}><option value="all">Все приоритеты</option><option value="high">Высокий</option><option value="medium">Средний</option><option value="low">Низкий</option></select>
      <select value={dateSort} onChange={e=>setDateSort(e.target.value)}><option value="nearest">Сначала ближайший срок</option><option value="farthest">Сначала дальний срок</option></select>
      {user.role==='admin'&&<select value={assigneeFilter} onChange={e=>setAssigneeFilter(e.target.value)}><option value="all">Все сотрудники</option>{users.filter(u=>u.active).map(u=><option key={u.id} value={u.id}>{u.name}</option>)}</select>}
    </div>
    {error&&<div className="inline-error">{error}</div>}
    <div className="task-cards">
      {filtered.map(task => <div className="task-card" key={task.id}>
        <div className="task-card-head"><span className={`priority ${task.priority}`}>{task.priority === 'high' ? 'Высокий' : task.priority === 'medium' ? 'Средний' : 'Низкий'}</span><span className="due">{task.due_date || 'Без срока'}</span></div>
        <h3>{task.title}</h3>
        {task.description&&<Accordion id={`${task.id}:description`} title="Описание" openId={openAccordion} setOpenId={setOpenAccordion}><p className="task-description">{task.description}</p></Accordion>}
        {task.steps?.length>0&&<Accordion id={`${task.id}:steps`} title={`Подзадачи · ${task.steps.filter(s=>s.done).length}/${task.steps.length}`} openId={openAccordion} setOpenId={setOpenAccordion}><div className="task-steps">{task.steps.map(step=><label key={step.id} className={step.done?'done':''}><input type="checkbox" checked={Boolean(step.done)} onChange={e=>toggleStep(task,step,e.target.checked)}/><span>{step.title}</span></label>)}</div></Accordion>}
        <Accordion id={`${task.id}:note`} title="Заметка" openId={openAccordion} setOpenId={setOpenAccordion}><TaskNoteEditor initial={task.note||''} onSave={note=>updateTask(task.id,{note})}/></Accordion>
        <div className="assignee"><div className="avatar small">{(task.assignee_name || '?').split(' ').map(n=>n[0]).slice(0,2).join('')}</div><span>{task.assignee_name || 'Не назначена'}</span></div>
        <div className="progress-line"><div><span style={{width:`${task.progress}%`}} /></div><b>{task.progress}%</b></div>
        <div className="card-actions">
          {task.status !== 'done' && <button className="secondary" onClick={() => updateTask(task.id,{status:'done',progress:100})}><ClipboardCheck size={16}/>Завершить</button>}
          {task.status === 'done' && <button className="secondary" onClick={() => updateTask(task.id,{status:'todo',progress:0})}>Вернуть в работу</button>}
          {user.role==='admin'&&<button className="icon-button danger-icon" title="Удалить задачу" onClick={()=>deleteTask(task)}><Trash2 size={16}/></button>}
        </div>
      </div>)}
      {!filtered.length && <Empty text="В этой категории пока нет задач"/>}
    </div>
    {modal && <Modal title="Новая задача" onClose={()=>setModal(false)}><TaskForm users={users} onSubmit={createTask}/></Modal>}
  </>
}

function TaskForm({ users, onSubmit }) {
  const [form,setForm]=useState({title:'',description:'',assignee_id:'',priority:'medium',due_date:'',status:'todo',progress:0})
  const [steps,setSteps]=useState([])
  const [stepDraft,setStepDraft]=useState('')
  const [openAccordion,setOpenAccordion]=useState(null)
  function addStep() {
    const title=stepDraft.trim()
    if(title&&steps.length<30){setSteps([...steps,title]);setStepDraft('')}
  }
  return <form className="modal-form" onSubmit={e=>{e.preventDefault();onSubmit({...form,assignee_id:form.assignee_id?Number(form.assignee_id):null,steps})}}>
    <label>Название<input required value={form.title} onChange={e=>setForm({...form,title:e.target.value})}/></label>
    <label>Описание<textarea value={form.description} onChange={e=>setForm({...form,description:e.target.value})}/></label>
    <label>Исполнитель<select value={form.assignee_id} onChange={e=>setForm({...form,assignee_id:e.target.value})}><option value="">Не назначен</option>{users.filter(u=>u.active).map(u=><option key={u.id} value={u.id}>{u.name}{u.role==='admin'?' · администратор':''}</option>)}</select></label>
    <Accordion id="new-task-options" title="Дополнительные параметры" openId={openAccordion} setOpenId={setOpenAccordion}><div className="form-row"><label>Приоритет<select value={form.priority} onChange={e=>setForm({...form,priority:e.target.value})}><option value="low">Низкий</option><option value="medium">Средний</option><option value="high">Высокий</option></select></label><label>Срок<input type="date" value={form.due_date} onChange={e=>setForm({...form,due_date:e.target.value})}/></label></div></Accordion>
    <Accordion id="new-task-steps" title={`Подзадачи · ${steps.length}`} openId={openAccordion} setOpenId={setOpenAccordion}><div className="step-editor"><div className="step-add"><input maxLength={300} placeholder="Например: проверить комплектность" value={stepDraft} onChange={e=>setStepDraft(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();addStep()}}}/><button type="button" className="secondary" onClick={addStep}>Добавить</button></div>{steps.map((step,index)=><div className="step-draft" key={`${step}-${index}`}><span>{step}</span><button type="button" className="icon-button danger-icon" title="Удалить подзадачу" onClick={()=>setSteps(steps.filter((_,i)=>i!==index))}><X size={15}/></button></div>)}</div></Accordion>
    <button className="primary wide">Создать задачу</button>
  </form>
}

function Accordion({id,title,openId,setOpenId,children}) {
  const open=openId===id
  return <section className={`accordion ${open?'open':''}`}>
    <button type="button" className="accordion-toggle" aria-expanded={open} onClick={()=>setOpenId(open?null:id)}><span>{title}</span>{open?<ChevronUp size={16}/>:<ChevronDown size={16}/>}</button>
    <div className={`accordion-panel ${open?'expanded':''}`}><div><div className="accordion-content">{children}</div></div></div>
  </section>
}

function TaskNoteEditor({initial,onSave}) {
  const [value,setValue]=useState(initial)
  const [saved,setSaved]=useState(false)
  return <div className="note-editor"><textarea value={value} onChange={e=>{setValue(e.target.value);setSaved(false)}} placeholder="Добавить заметку к задаче"/><button type="button" className="secondary" onClick={async()=>setSaved(await onSave(value))}>{saved?'Сохранено':'Сохранить заметку'}</button></div>
}

// Раздел заказов управляет списком и архивом; форма ниже различает товар со склада и новый заказной товар.
function Orders({user,onReceive}) {
  // Keep the order list, warehouse catalogue, and administrator filter data in one screen-level state.
  const [orders,setOrders]=useState([])
  const [inventory,setInventory]=useState([])
  const [users,setUsers]=useState([])
  const [createView,setCreateView]=useState(false)
  const [editing,setEditing]=useState(null)
  const [showArchived,setShowArchived]=useState(false)
  const [ownerFilter,setOwnerFilter]=useState('')
  const [dateSort,setDateSort]=useState('nearest')
  const [confirmOrder,setConfirmOrder]=useState(null)
  const [error,setError]=useState('')

  async function load() {
    // The backend applies ownership rules; these parameters only narrow the visible admin list.
    const params=new URLSearchParams({archived:String(showArchived)})
    if(ownerFilter)params.set('owner_id',ownerFilter)
    setOrders(await api('/orders?'+params))
  }
  useEffect(()=>{api('/inventory').then(setInventory);if(user.role==='admin')api('/users').then(setUsers)},[])
  useEffect(()=>{load()},[showArchived,ownerFilter])

  async function saveOrder(data) {
    try {
      if(editing)await api(`/orders/${editing.id}`,{method:'PATCH',body:JSON.stringify(data)})
      else await api('/orders',{method:'POST',body:JSON.stringify(data)})
      setEditing(null);setCreateView(false);setError('');await load()
    } catch(e){setError(e.message)}
  }
  async function removeOrder(order) {
    if(!confirm(`Удалить заказ «${order.item_name}»?`))return
    try{await api(`/orders/${order.id}`,{method:'DELETE'});setError('');await load()}
    catch(e){setError(e.message)}
  }
  async function setArchived(order,archived) {
    try{await api(`/orders/${order.id}`,{method:'PATCH',body:JSON.stringify({archived})});setConfirmOrder(null);setError('');await load()}
    catch(e){setError(e.message)}
  }
  function markComplete(order) {
    if(order.archived){setArchived(order,false);return}
    setConfirmOrder(order)
  }
  const sorted=[...orders].sort((a,b)=>{
    if(!a.needed_by)return b.needed_by?1:0
    if(!b.needed_by)return -1
    const da=a.needed_by,db=b.needed_by
    return dateSort==='nearest'?da.localeCompare(db):db.localeCompare(da)
  })

  return <section className="orders-page">
    <PageTitle eyebrow="ЗАПРОСЫ НА ПОСТАВКУ" title="Заказы"/>
    <div className="tabs order-tabs">
      <button className={!createView?'active':''} onClick={()=>{setCreateView(false);setEditing(null)}}>{user.role==='admin'?'Все заказы':'Мои заказы'}<b>{orders.length}</b></button>
      <button className={createView?'active':''} onClick={()=>{setCreateView(true);setEditing(null)}}>{editing?'Редактировать заказ':'Добавить заказ'}</button>
    </div>
    {error&&<div className="inline-error">{error}</div>}
    {createView?<div className="panel order-form-panel"><OrderForm key={editing?.id||'new-order'} initial={editing} inventory={inventory} onSubmit={saveOrder} onCancel={()=>{setCreateView(false);setEditing(null)}}/></div>:<>
      <div className="order-toolbar">
        <div className="order-toolbar-title"><strong>{showArchived?'Архив заказов':'Активные заказы'}</strong><span>{sorted.length} {sorted.length===1?'заказ':'заказов'}</span></div>
        <div className="order-toolbar-actions">
          <label>Срок<select value={dateSort} onChange={e=>setDateSort(e.target.value)}><option value="nearest">Ближайшие</option><option value="farthest">Дальние</option></select></label>
          {user.role==='admin'&&<label>Сотрудник<select value={ownerFilter} onChange={e=>setOwnerFilter(e.target.value)}><option value="">Все сотрудники</option>{users.filter(u=>u.active).map(u=><option key={u.id} value={u.id}>{u.name}</option>)}</select></label>}
          <button className="secondary" onClick={()=>setShowArchived(v=>!v)}>{showArchived?'К активным':'Открыть архив'}</button>
        </div>
      </div>
      <div className="order-list">{sorted.map(order=><article className={`order-card ${order.archived?'archived':''}`} key={order.id}>
        <label className="order-complete" title={order.archived?'Вернуть в активные':'Отметить выполненным'}><input type="checkbox" checked={Boolean(order.archived)} onChange={()=>markComplete(order)}/><span><Check size={15}/></span></label>
        <div className="order-body"><div className="order-title-row"><h3>{order.item_name}</h3><span className="order-quantity">{order.quantity} шт.</span></div>
          <div className="order-meta">{user.role==='admin'&&<span>{order.owner_name}</span>}<span>{order.needed_by?`Нужно к ${order.needed_by}`:'Дата не указана'}</span><span>{order.inventory_item_id?'Из каталога склада':'Новый предмет'}</span></div>
          {order.links&&<div className="order-links">{order.links.split(/\r?\n/).filter(Boolean).map((value,index)=>{const href=externalHref(value);return href?<a href={href} target="_blank" rel="noreferrer" key={`${href}-${index}`}>{value}</a>:<span key={`${value}-${index}`}>{value}</span>})}</div>}
        </div>
        {order.owner_id===user.id&&<div className="order-actions"><button title="Редактировать" onClick={()=>{setEditing(order);setCreateView(true)}}><Pencil size={16}/></button><button title="Удалить" className="danger-icon" onClick={()=>removeOrder(order)}><Trash2 size={16}/></button></div>}
      </article>)}{!sorted.length&&<Empty text={showArchived?'Архив заказов пуст':'Активных заказов пока нет'}/>}</div>
    </>}
    {confirmOrder&&<Modal title="Заказ выполнен" onClose={()=>setConfirmOrder(null)}><div className="order-confirm"><p>Добавить «{confirmOrder.item_name}» на склад?</p><div><button className="secondary" onClick={()=>setArchived(confirmOrder,true)}>Нет, в архив</button><button className="primary" onClick={()=>{const order=confirmOrder;setConfirmOrder(null);onReceive(order)}}><Package size={17}/>Да, принять на склад</button></div></div></Modal>}
  </section>
}

function OrderForm({initial,inventory,onSubmit,onCancel}) {
  // A catalogue choice stores its ID, while free-text orders remain independent until received.
  const [selection,setSelection]=useState(initial?.inventory_item_id?String(initial.inventory_item_id):'custom')
  const [customItemName,setCustomItemName]=useState(initial?.item_name||'')
  const [form,setForm]=useState({quantity:String(initial?.quantity||1),needed_by:initial?.needed_by||'',links:initial?.links||''})
  const selected=inventory.find(item=>String(item.id)===selection)
  const customName=selection==='custom'?customItemName.trim():''
  const itemName=selected?.name||customName
  function submit(e) {
    e.preventDefault()
    onSubmit({...form,item_name:itemName,inventory_item_id:selected?.id||null,needed_by:form.needed_by||null,quantity:Number(form.quantity)})
  }
  return <form className="modal-form order-form" onSubmit={submit}>
    <div className="order-form-heading"><div><span className="eyebrow">{initial?'ИЗМЕНЕНИЕ ЗАПРОСА':'НОВАЯ ЗАЯВКА'}</span><h2>{initial?'Редактировать заказ':'Добавить заказ'}</h2></div></div>
    <label>Предмет со склада<select value={selected?selection:'custom'} onChange={e=>setSelection(e.target.value)}><option value="custom">Новый предмет</option>{inventory.map(item=><option key={item.id} value={item.id}>{item.name} · {item.category} · {item.quantity}</option>)}</select></label>
    {selected?<span className="order-selected-hint">Заказ будет связан с остатком этого предмета</span>:<label>Название нового предмета<input required maxLength="200" placeholder="Например, кабель HDMI" value={customItemName} onChange={e=>setCustomItemName(e.target.value)}/></label>}
    <div className="form-row"><label>Количество<input required type="number" min="1" step="1" value={form.quantity} onChange={e=>setForm({...form,quantity:e.target.value})}/></label><label>Необходимо к<input type="date" value={form.needed_by} onChange={e=>setForm({...form,needed_by:e.target.value})}/></label></div>
    <label>Ссылки на товар<textarea className="order-links-input" placeholder="По одной ссылке на строку" value={form.links} onChange={e=>setForm({...form,links:e.target.value})}/></label>
    <div className="order-form-actions"><button type="button" className="secondary" onClick={onCancel}>Отмена</button><button className="primary" disabled={!itemName||Number(form.quantity)<1}>{initial?'Сохранить заказ':'Создать заказ'}</button></div>
  </form>
}

// Склад и его формы используют общий каталог, а при приёмке заказа обновляют количество на складе.
function Inventory({initialFilter='all',initialOrder=null,onOrderHandled=()=>{}}) {
  const [items,setItems]=useState([])
  const [categories,setCategories]=useState([])
  const [locations,setLocations]=useState([])
  const [search,setSearch]=useState('')
  const [categoryFilter,setCategoryFilter]=useState('all')
  const [locationFilter,setLocationFilter]=useState('all')
  const [stockFilter,setStockFilter]=useState(initialFilter)
  const [modal,setModal]=useState(false)
  const [editItem,setEditItem]=useState(null)
  const [loaded,setLoaded]=useState(false)
  const [receipt,setReceipt]=useState(null)
  const [receiptQuantity,setReceiptQuantity]=useState('1')
  const [receiptError,setReceiptError]=useState('')
  useEffect(()=>{setStockFilter(initialFilter)},[initialFilter])
  useEffect(()=>{Promise.all([api('/inventory'),api('/categories'),api('/locations')]).then(([nextItems,nextCategories,nextLocations])=>{setItems(nextItems);setCategories(nextCategories);setLocations(nextLocations);setLoaded(true)})},[])
  useEffect(()=>{
    if(!loaded||!initialOrder)return
    const item=items.find(entry=>entry.id===initialOrder.inventory_item_id)||
      items.find(entry=>entry.name.trim().toLowerCase()===initialOrder.item_name.trim().toLowerCase())||null
    setReceipt({order:initialOrder,item})
    setReceiptQuantity(String(initialOrder.quantity))
    setReceiptError('')
  },[loaded,initialOrder,items])
  async function createItem(data){await api('/inventory',{method:'POST',body:JSON.stringify(data)});setItems(await api('/inventory'));setModal(false)}
  async function updateItem(data){await api(`/inventory/${editItem.id}`,{method:'PATCH',body:JSON.stringify(data)});setItems(await api('/inventory'));setEditItem(null)}
  async function receiveOrder(data) {
    try {
      await api(`/orders/${receipt.order.id}/receive`,{method:'POST',body:JSON.stringify(data)})
      setItems(await api('/inventory'));setReceipt(null);onOrderHandled()
    } catch(e){setReceiptError(e.message)}
  }
  function cancelReceipt(){setReceipt(null);onOrderHandled()}
  async function deleteItem(item){if(confirm(`Удалить «${item.name}» со склада?`)){await api(`/inventory/${item.id}`,{method:'DELETE'});setItems(await api('/inventory'))}}
  async function change(id, delta){const item=items.find(i=>i.id===id); await api(`/inventory/${id}`,{method:'PATCH',body:JSON.stringify({quantity:Math.max(0,item.quantity+delta)})});setItems(await api('/inventory'))}
  const filtered=items.filter(i =>
    `${i.name} ${i.category} ${i.location||''}`.toLowerCase().includes(search.toLowerCase()) &&
    (categoryFilter==='all'||i.category===categoryFilter) &&
    (locationFilter==='all'||i.location===locationFilter) &&
    (stockFilter==='all'||i.quantity<=5)
  )
  return <>
    <PageTitle eyebrow="АКТИВЫ И РАСХОДНИКИ" title="Склад" action={<button className="primary" onClick={()=>setModal(true)}><Plus size={18}/>Добавить предмет</button>}/>
    <div className="inventory-controls">
      <div className="search light inventory-search"><Search size={17}/><input placeholder="Найти предмет или место хранения" value={search} onChange={e=>setSearch(e.target.value)}/></div>
      <div className="inventory-filters">
        <select aria-label="Фильтр по категории" value={categoryFilter} onChange={e=>setCategoryFilter(e.target.value)}><option value="all">Все категории</option>{categories.map(c=><option key={c.id}>{c.name}</option>)}</select>
        <select aria-label="Фильтр по месту хранения" value={locationFilter} onChange={e=>setLocationFilter(e.target.value)}><option value="all">Все места</option>{locations.map(location=><option key={location.id}>{location.name}</option>)}</select>
        <select aria-label="Фильтр по наличию" value={stockFilter} onChange={e=>setStockFilter(e.target.value)}><option value="all">Любой запас</option><option value="low">Низкий запас</option></select>
      </div>
    </div>
    <div className="table-panel"><table><thead><tr><th>Предмет</th><th>Категория</th><th>Размещение</th><th>Количество</th><th>Действия</th></tr></thead><tbody>
      {filtered.map(item=><tr key={item.id}><td><strong>{item.name}</strong></td><td><span className="category">{item.category}</span></td><td>{item.location||'—'}</td><td><div className="qty-control"><button onClick={()=>change(item.id,-1)}><Minus size={14}/></button><strong className={item.quantity<=5?'low':''}>{item.quantity}</strong><button onClick={()=>change(item.id,1)}>+</button></div></td><td><div className="row-actions"><button title="Редактировать" onClick={()=>setEditItem(item)}><Pencil size={15}/></button><button title="Удалить" onClick={()=>deleteItem(item)}><Trash2 size={15}/></button></div></td></tr>)}
    </tbody></table>{!filtered.length&&<Empty text="Ничего не найдено"/>}</div>
    {modal&&<Modal title="Новый предмет" onClose={()=>setModal(false)}><InventoryForm categories={categories} locations={locations} onSubmit={createItem}/></Modal>}
    {editItem&&<Modal title="Редактировать предмет" onClose={()=>setEditItem(null)}><InventoryForm categories={categories} locations={locations} initial={editItem} onSubmit={updateItem}/></Modal>}
    {receipt&&receipt.item&&<Modal title="Принять заказ на склад" onClose={cancelReceipt}><form className="modal-form" onSubmit={e=>{e.preventDefault();receiveOrder({quantity:Number(receiptQuantity),category:receipt.item.category,location:receipt.item.location,unit:receipt.item.unit})}}><div className="receipt-summary"><strong>{receipt.item.name}</strong><span>Текущий остаток: {receipt.item.quantity} {receipt.item.unit}</span></div><label>Добавить количество<input type="number" min="1" step="1" required value={receiptQuantity} onChange={e=>setReceiptQuantity(e.target.value)}/></label>{receiptError&&<div className="inline-error">{receiptError}</div>}<div className="order-form-actions"><button type="button" className="secondary" onClick={cancelReceipt}>Отмена</button><button className="primary">Добавить на склад</button></div></form></Modal>}
    {receipt&& !receipt.item&&<Modal title="Новый предмет со склада заказа" onClose={cancelReceipt}><p className="receipt-intro">Заполните категорию и место хранения. Название и количество можно изменить.</p>{receiptError&&<div className="inline-error">{receiptError}</div>}<InventoryForm categories={categories} locations={locations} initial={{name:receipt.order.item_name,category:categories[0]?.name||'Оборудование',quantity:Number(receiptQuantity),location:'',unit:'шт.'}} onSubmit={data=>receiveOrder(data)}/></Modal>}
  </>
}

function InventoryForm({onSubmit,categories=[],locations=[],initial=null}) {
  const [form,setForm]=useState(initial?{name:initial.name,category:initial.category,quantity:initial.quantity,location:initial.location||'',unit:initial.unit||'шт.'}:{name:'',category:'Оборудование',quantity:0,location:'',unit:'шт.'})
  useEffect(()=>{if(categories.length&&!categories.some(c=>c.name===form.category))setForm(f=>({...f,category:categories[0].name}))},[categories])
  return <form className="modal-form" onSubmit={e=>{e.preventDefault();onSubmit({...form,quantity:Number(form.quantity)})}}>
    <label>Название<input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/></label>
    <div className="form-row"><label>Категория<select value={form.category} onChange={e=>setForm({...form,category:e.target.value})}>{categories.map(c=><option key={c.id}>{c.name}</option>)}</select></label><label>Единица измерения<input value={form.unit} onChange={e=>setForm({...form,unit:e.target.value})}/></label></div>
    <div className="form-row"><label>Количество<input type="number" min="0" value={form.quantity} onChange={e=>setForm({...form,quantity:e.target.value})}/></label><label>Место хранения<select value={form.location} onChange={e=>setForm({...form,location:e.target.value})}><option value="">Не выбрано</option>{locations.map(location=><option key={location.id} value={location.name}>{location.name}</option>)}</select></label></div>
    <button className="primary wide">Добавить на склад</button>
  </form>
}

function CategoryForm({onSubmit,initialName=''}) {
  const [name,setName]=useState(initialName)
  return <form className="modal-form" onSubmit={e=>{e.preventDefault();onSubmit({name})}}>
    <label>Название категории<input required value={name} onChange={e=>setName(e.target.value)} /></label>
    <button className="primary wide">{initialName?'Сохранить изменения':'Создать категорию'}</button>
  </form>
}

function LocationForm({onSubmit,initialName=''}) {
  const [name,setName]=useState(initialName)
  return <form className="modal-form" onSubmit={e=>{e.preventDefault();onSubmit({name})}}>
    <label>Название места / стеллажа<input required value={name} onChange={e=>setName(e.target.value)} placeholder="Например: Стеллаж A-3"/></label>
    <button className="primary wide">{initialName?'Сохранить изменения':'Добавить место'}</button>
  </form>
}

function InventoryReference({kind}) {
  const isCategory=kind==='categories'
  const endpoint=isCategory?'/categories':'/locations'
  const title=isCategory?'Категории склада':'Места хранения'
  const label=isCategory?'категорию':'место хранения'
  const [rows,setRows]=useState([])
  const [items,setItems]=useState([])
  const [search,setSearch]=useState('')
  const [edit,setEdit]=useState(null)
  const [create,setCreate]=useState(false)
  const [error,setError]=useState('')

  async function load() {
    const [references,inventory]=await Promise.all([api(endpoint),api('/inventory')])
    setRows(references);setItems(inventory)
  }
  useEffect(()=>{load()},[endpoint])
  async function save(data) {
    try {
      if(edit) await api(`${endpoint}/${edit.id}`,{method:'PATCH',body:JSON.stringify(data)})
      else await api(endpoint,{method:'POST',body:JSON.stringify(data)})
      setEdit(null);setCreate(false);setError('');await load()
    } catch(e) {setError(e.message)}
  }
  async function remove(row) {
    if(!confirm(`Удалить «${row.name}»?`))return
    try {await api(`${endpoint}/${row.id}`,{method:'DELETE'});setError('');await load()}
    catch(e){setError(e.message)}
  }
  const filtered=rows.filter(row=>row.name.toLowerCase().includes(search.toLowerCase()))

  return <>
    <PageTitle eyebrow="СПРАВОЧНИК СКЛАДА" title={title} action={<button className="primary" onClick={()=>setCreate(true)}><Plus size={18}/>Добавить {isCategory?'категорию':'место'}</button>}/>
    <div className="reference-toolbar"><div className="search light"><Search size={17}/><input placeholder={`Поиск: ${label}`} value={search} onChange={e=>setSearch(e.target.value)}/></div><span>{filtered.length} {isCategory?'категорий':'мест'}</span></div>
    {error&&<div className="inline-error">{error}</div>}
    <div className="reference-list">{filtered.map(row=>{
      const count=items.filter(item=>item[isCategory?'category':'location']===row.name).length
      return <div className="reference-row" key={row.id}><div className={`reference-icon ${isCategory?'category-icon':'location-icon'}`}>{isCategory?<Tags size={19}/>:<MapPin size={19}/>}</div><div className="reference-name"><strong>{row.name}</strong><span>{count} {count===1?'предмет':'предметов'} на складе</span></div><div className="row-actions"><button title="Переименовать" onClick={()=>setEdit(row)}><Pencil size={15}/></button><button className="danger-icon" title="Удалить" onClick={()=>remove(row)}><Trash2 size={15}/></button></div></div>
    })}{!filtered.length&&<Empty text={rows.length?'По запросу ничего не найдено':'Справочник пока пуст'}/>}</div>
    {(create||edit)&&<Modal title={`${edit?'Изменить':'Добавить'} ${isCategory?'категорию':'место хранения'}`} onClose={()=>{setCreate(false);setEdit(null)}}>{isCategory?<CategoryForm initialName={edit?.name||''} onSubmit={save}/>:<LocationForm initialName={edit?.name||''} onSubmit={save}/>}</Modal>}
  </>
}

// Управление сотрудниками и персональными настройками доступно через отдельные страницы приложения.
function Team({currentUser}) {
  const [users,setUsers]=useState([])
  const [modal,setModal]=useState(false)
  const [editing,setEditing]=useState(null)
  const [error,setError]=useState('')
  useEffect(()=>{api('/users').then(setUsers)},[])
  async function refresh(){setUsers(await api('/users'))}
  async function saveUser(data){
    try {
      if(editing) await api(`/users/${editing.id}`,{method:'PATCH',body:JSON.stringify(data)})
      else await api('/users',{method:'POST',body:JSON.stringify(data)})
      await refresh();setModal(false);setEditing(null);setError('')
    } catch(e){setError(e.message)}
  }
  async function deactivate(user){
    if(!confirm(`Отключить учётную запись ${user.name}? История задач и рабочего времени сохранится.`))return
    try{await api(`/users/${user.id}`,{method:'DELETE'});await refresh();setError('')}
    catch(e){setError(e.message)}
  }
  async function activate(user){
    try{await api(`/users/${user.id}`,{method:'PATCH',body:JSON.stringify({active:true})});await refresh();setError('')}
    catch(e){setError(e.message)}
  }
  return <>
    <PageTitle eyebrow="УПРАВЛЕНИЕ ДОСТУПОМ" title="Сотрудники" action={<button className="primary" onClick={()=>setModal(true)}><Plus size={18}/>Добавить сотрудника</button>}/>
    {error&&<div className="inline-error">{error}</div>}
    <div className="team-grid">{users.map(u=><div className={`team-card ${u.active?'':'inactive'}`} key={u.id}><div className="avatar large">{u.name.split(' ').map(n=>n[0]).slice(0,2).join('')}</div><h3>{u.name}</h3><span>@{u.username}</span><div className="team-meta"><b className={u.role}>{u.role==='admin'?'Администратор':'Сотрудник'}</b><span>{u.active?'Активен':'Отключён'}</span></div><div className="employee-rate">{u.hourly_rate==null?'Ставка не задана':formatMoney(u.hourly_rate)+' / ч'}</div><div className="employee-actions"><button className="secondary" onClick={()=>{setEditing(u);setModal(true)}}><Pencil size={15}/>Изменить</button>{u.active?<button className="employee-disable" disabled={u.id===currentUser.id} title={u.id===currentUser.id?'Нельзя отключить свою учётную запись':'Отключить доступ'} onClick={()=>deactivate(u)}><Trash2 size={15}/></button>:<button className="employee-restore" title="Восстановить доступ" onClick={()=>activate(u)}><RotateCcw size={15}/></button>}</div></div>)}</div>
    {modal&&<Modal title={editing?'Редактировать сотрудника':'Новый сотрудник'} onClose={()=>{setModal(false);setEditing(null)}}><UserForm initial={editing} currentUser={currentUser} onSubmit={saveUser}/></Modal>}
  </>
}

function UserForm({onSubmit,initial=null,currentUser}) {
  const [form,setForm]=useState({name:initial?.name||'',username:initial?.username||'',password:'',role:initial?.role||'worker',hourly_rate:initial?.hourly_rate==null?'':String(initial.hourly_rate)})
  const isEditingSelf=initial?.id===currentUser.id
  return <form className="modal-form" onSubmit={e=>{e.preventDefault();const data={...form,hourly_rate:form.hourly_rate===''?null:Number(form.hourly_rate)};if(!data.password)delete data.password;onSubmit(data)}}><label>Имя<input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/></label><label>Логин<input required pattern="[A-Za-z0-9._-]+" value={form.username} onChange={e=>setForm({...form,username:e.target.value.toLowerCase()})}/></label><label>{initial?'Новый пароль (необязательно)':'Пароль'}<input type="password" required={!initial} minLength={6} autoComplete="new-password" placeholder={initial?'Оставьте пустым, чтобы не менять':''} value={form.password} onChange={e=>setForm({...form,password:e.target.value})}/></label><label>Почасовая ставка (руб.)<input type="number" min="0" step="0.01" placeholder="Не задана" value={form.hourly_rate} onChange={e=>setForm({...form,hourly_rate:e.target.value})}/></label><label>Роль<select disabled={isEditingSelf} value={form.role} onChange={e=>setForm({...form,role:e.target.value})}><option value="worker">Сотрудник</option><option value="admin">Администратор</option></select>{isEditingSelf&&<small>Нельзя менять собственную роль</small>}</label><button className="primary wide">{initial?'Сохранить изменения':'Создать аккаунт'}</button></form>
}

function SettingsPage({user,setUser,prefs,setPrefs}) {
  const [saving,setSaving]=useState(false)
  const [account,setAccount]=useState({username:user.username,password:''})
  const [accountMessage,setAccountMessage]=useState('')
  const [accountError,setAccountError]=useState('')
  async function save(next) {
    const updated={...prefs,...next}
    setPrefs(updated)
    setSaving(true)
    try { await api('/preferences',{method:'PUT',body:JSON.stringify(updated)}) } finally { setSaving(false) }
  }
  async function saveAccount(e) {
    e.preventDefault()
    setAccountMessage('');setAccountError('')
    const data={username:account.username}
    if(account.password) data.password=account.password
    try {
      await api('/account',{method:'PUT',body:JSON.stringify(data)})
      const updated={...user,username:account.username}
      localStorage.setItem('user',JSON.stringify(updated))
      setUser(updated)
      setAccount({...account,password:''})
      setAccountMessage('Данные аккаунта обновлены')
    } catch (error) {setAccountError(error.message)}
  }
  const allowAccent=['violet','midnight'].includes(prefs.theme)
  return <>
    <PageTitle eyebrow="ПЕРСОНАЛИЗАЦИЯ" title="Настройки интерфейса"/>
    <div className="settings-grid">
      <div className="panel settings-card">
        <span className="eyebrow">ЦВЕТОВАЯ СХЕМА</span>
        <h3>Тема оформления</h3>
        <div className="theme-options">
          {[['violet','Светлая'],['midnight','Тёмная'],['ocean','Океан'],['forest','Лесная']].map(([id,label])=><button key={id} className={`theme-choice ${prefs.theme===id?'active':''}`} onClick={()=>save({theme:id})}><i className={`theme-preview ${id}`}/><span>{label}</span></button>)}
        </div>
      </div>
      <div className="panel settings-card">
        <span className="eyebrow">АКЦЕНТ</span>
        <h3>Цвет элементов</h3>
        <div className={`accent-options ${allowAccent?'':'disabled'}`}>{[['violet','Фиолетовый'],['blue','Синий'],['cyan','Бирюзовый'],['green','Зелёный'],['lime','Лаймовый'],['orange','Оранжевый'],['coral','Коралловый'],['rose','Розовый']].map(([id,label])=><button key={id} title={allowAccent?label:'Цвет акцента доступен только в светлой и тёмной темах'} disabled={!allowAccent} className={`accent-choice ${id} ${prefs.accent===id?'active':''}`} onClick={()=>save({accent:id})}/>)}</div>
        {!allowAccent&&<small className="setting-hint">Цветовые акценты доступны только для светлой и тёмной тем.</small>}
      </div>
      <form className="panel settings-card account-settings" onSubmit={saveAccount}>
        <span className="eyebrow">УЧЁТНАЯ ЗАПИСЬ</span>
        <h3>Логин и пароль</h3>
        <label>Новый логин<input required pattern="[A-Za-z0-9._-]+" value={account.username} onChange={e=>setAccount({...account,username:e.target.value.toLowerCase()})}/></label>
        <label>Новый пароль<input type="password" minLength={6} autoComplete="new-password" placeholder="Оставьте пустым, чтобы не менять" value={account.password} onChange={e=>setAccount({...account,password:e.target.value})}/></label>
        {accountError&&<span className="account-error">{accountError}</span>}
        {accountMessage&&<span className="account-success">{accountMessage}</span>}
        <button className="primary">Сохранить данные</button>
      </form>
      <div className="panel settings-card">
        <span className="eyebrow">КОМПАКТНОСТЬ</span>
        <h3>Размер интерфейса</h3>
        <div className="density-options">{[['compact','Компактный'],['comfortable','Стандартный']].map(([id,label])=><button key={id} className={prefs.density===id?'active':''} onClick={()=>save({density:id})}>{label}</button>)}</div>
        <label className="font-scale">Масштаб текста <b>{prefs.font_scale}%</b><input type="range" min="85" max="115" step="5" value={prefs.font_scale} onChange={e=>save({font_scale:Number(e.target.value)})}/></label>
      </div>
    </div>
    {saving&&<div className="saving-toast">Сохраняю настройки…</div>}
  </>
}

// Файловый раздел совмещает навигацию по папкам, загрузку с прогрессом и управление пользовательскими файлами.
function Files({user}) {
  const [data,setData]=useState({items:[],used:0,limit:15*1024*1024*1024})
  const [progress,setProgress]=useState(0)
  const [uploading,setUploading]=useState(false)
  const [search,setSearch]=useState('')
  const [owner,setOwner]=useState('')
  const [users,setUsers]=useState([])
  const [typeFilter,setTypeFilter]=useState('all')
  const [dateSort,setDateSort]=useState('newest')
  const [folderId,setFolderId]=useState(null)
  const [folderModal,setFolderModal]=useState(false)
  const [folders,setFolders]=useState([])
  const [folderName,setFolderName]=useState('')
  const [folderError,setFolderError]=useState('')

  async function load() {
    const params=new URLSearchParams()
    if(owner)params.set('owner_id',owner)
    if(folderId)params.set('folder_id',folderId)
    const result=await api('/files'+(params.toString()?`?${params}`:''))
    setData(result);setFolders(result.folders||[])
  }
  useEffect(()=>{load();if(user.role==='admin')api('/users').then(setUsers)},[])
  useEffect(()=>{load()},[owner,folderId])

  function upload(file) {
    if(!file) return
    setUploading(true);setProgress(0)
    const xhr=new XMLHttpRequest()
    xhr.open('POST',API+'/files/upload'+(folderId?`?folder_id=${folderId}`:''))
    xhr.setRequestHeader('Authorization','Bearer '+localStorage.getItem('token'))
    xhr.upload.onprogress=e=>{if(e.lengthComputable)setProgress(Math.round(e.loaded/e.total*100))}
    xhr.onload=async()=>{setUploading(false);setProgress(0);if(xhr.status>=200&&xhr.status<300)load();else alert(JSON.parse(xhr.responseText||'{}').detail||'Не удалось загрузить файл')}
    xhr.onerror=()=>{setUploading(false);alert('Ошибка загрузки')}
    const form=new FormData();form.append('upload',file);xhr.send(form)
  }
  async function download(file) {
    const response=await fetch(API+'/files/'+file.id+'/download',{headers:{Authorization:'Bearer '+localStorage.getItem('token')}})
    const blob=await response.blob()
    const url=URL.createObjectURL(blob)
    const a=document.createElement('a');a.href=url;a.download=file.original_name;document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url)
  }
  async function remove(file) {
    if(!confirm(`Удалить «${file.original_name}»?`)) return
    await api('/files/'+file.id,{method:'DELETE'});load()
  }
  async function rename(file) {
    const name=prompt('Новое название файла',file.original_name)
    if(name&&name!==file.original_name){await api('/files/'+file.id,{method:'PATCH',body:JSON.stringify({name})});load()}
  }
  async function deleteFolder(folder) {
    if(!confirm(`Удалить папку «${folder.name}»?`))return
    try {await api(`/files/folders/${folder.id}`,{method:'DELETE'});setFolderError('');await load()}
    catch(e){setFolderError(e.message)}
  }
  let filtered=data.items.filter(f=>{
    const text=`${f.original_name} ${f.owner_name}`.toLowerCase().includes(search.toLowerCase())
    const mime=f.mime_type||''
    const typeOk=typeFilter==='all'||
      (typeFilter==='image'&&mime.startsWith('image/'))||
      (typeFilter==='document'&&(mime.includes('pdf')||mime.includes('word')||mime.includes('text')||mime.includes('document')||mime.includes('spreadsheet')))||
      (typeFilter==='archive'&&(mime.includes('zip')||mime.includes('rar')||mime.includes('7z')||mime.includes('tar')))||
      (typeFilter==='other'&&!mime.startsWith('image/')&&!mime.includes('pdf')&&!mime.includes('word')&&!mime.includes('text')&&!mime.includes('document')&&!mime.includes('spreadsheet')&&!mime.includes('zip')&&!mime.includes('rar')&&!mime.includes('7z')&&!mime.includes('tar'))
    return text&&typeOk
  })
  filtered=[...filtered].sort((a,b)=>dateSort==='newest'?b.updated_at.localeCompare(a.updated_at):a.updated_at.localeCompare(b.updated_at))
  const usedPercent=Math.min(100,data.used/data.limit*100)
  return <>
    <PageTitle eyebrow="ОБЩЕЕ ХРАНИЛИЩЕ" title="Файлы" action={<><label className="primary upload-button"><Upload size={18}/>Загрузить файл<input type="file" onChange={e=>upload(e.target.files[0])}/></label><button className="secondary" onClick={()=>setFolderModal(true)}><Plus size={16}/>Новая папка</button></>}/>
    {uploading&&<div className="upload-progress"><div><span>Загрузка файла</span><b>{progress}%</b></div><i><b style={{width:`${progress}%`}}/></i></div>}
    <div className="storage-grid">
      <div className="panel storage-card"><div className="storage-icon"><FolderUp size={22}/></div><span>Моё хранилище</span><strong>{formatSize(data.used)} <small>из 15 ГБ</small></strong><i><b style={{width:`${usedPercent}%`}}/></i></div>
    </div>
    <div className="files-toolbar"><div className="search light file-search"><Search size={17}/><input placeholder="Поиск по названию файла" value={search} onChange={e=>setSearch(e.target.value)}/></div><div className="file-filters"><select aria-label="Тип файла" value={typeFilter} onChange={e=>setTypeFilter(e.target.value)}><option value="all">Все типы</option><option value="document">Документы</option><option value="image">Изображения</option><option value="archive">Архивы</option><option value="other">Прочее</option></select><select aria-label="Сортировка по дате" value={dateSort} onChange={e=>setDateSort(e.target.value)}><option value="newest">Сначала новые</option><option value="oldest">Сначала старые</option></select>{user.role==='admin'&&<select aria-label="Владелец файла" value={owner} onChange={e=>setOwner(e.target.value)}><option value="">Все сотрудники</option>{users.map(u=><option key={u.id} value={u.id}>{u.name}</option>)}</select>}</div></div>
    {folderError&&<div className="inline-error">{folderError}</div>}
    {folderId&&<button className="secondary folder-back" onClick={()=>setFolderId(null)}>← На уровень выше</button>}
    {folders.length>0&&<div className="folder-grid">{folders.map(folder=><div className="folder-card" key={folder.id}><button className="folder-open" onClick={()=>setFolderId(folder.id)}><FolderUp size={20}/><strong>{folder.name}</strong><span>Открыть папку</span></button>{folder.user_id===user.id&&<button className="folder-delete" title="Удалить папку" onClick={()=>deleteFolder(folder)}><Trash2 size={15}/></button>}</div>)}</div>}
    <div className="table-panel file-table"><table><thead><tr><th>Файл</th><th>Владелец</th><th>Размер</th><th>Обновлён</th><th/></tr></thead><tbody>{filtered.map(file=><tr key={file.id}><td><strong>{file.original_name}</strong><span className="file-mime">{file.mime_type||'Файл'}</span></td><td><span className="owner-chip">{file.owner_name}</span></td><td>{formatSize(file.size)}</td><td>{new Date(file.updated_at).toLocaleString('ru-RU',{dateStyle:'short',timeStyle:'short'})}</td><td><div className="file-actions"><button title="Скачать" onClick={()=>download(file)}><Download size={16}/></button>{file.user_id===user.id&&<><button title="Переименовать" onClick={()=>rename(file)}><Pencil size={15}/></button><button title="Удалить" onClick={()=>remove(file)}><Trash2 size={15}/></button></>}</div></td></tr>)}</tbody></table>{!filtered.length&&<Empty text="Файлов пока нет"/>}</div>
    {folderModal&&<Modal title="Новая папка" onClose={()=>setFolderModal(false)}><form className="modal-form" onSubmit={async e=>{e.preventDefault();await api('/files/folders',{method:'POST',body:JSON.stringify({name:folderName,parent_id:folderId})});setFolderName('');setFolderModal(false);load()}}><label>Название папки<input required value={folderName} onChange={e=>setFolderName(e.target.value)}/></label><button className="primary wide">Создать папку</button></form></Modal>}
  </>
}

function formatSize(bytes) {
  if(!bytes)return '0 Б'
  const units=['Б','КБ','МБ','ГБ','ТБ']
  const index=Math.min(units.length-1,Math.floor(Math.log(bytes)/Math.log(1024)))
  return `${(bytes/Math.pow(1024,index)).toFixed(index?1:0)} ${units[index]}`
}

function minutes(entry) {
  const [sh, sm] = entry.start_time.split(':').map(Number)
  const [eh, em] = entry.end_time.split(':').map(Number)
  return eh * 60 + em - sh * 60 - sm
}

function formatHours(value) {
  const h = Math.floor(value / 60)
  const m = value % 60
  return `${h}ч ${String(m).padStart(2, '0')}м`
}

function formatMoney(value) {
  return new Intl.NumberFormat('ru-RU',{style:'currency',currency:'RUB',maximumFractionDigits:2}).format(value)
}

// Табель показывает смены за период и для администратора агрегирует длительность и начисления по сотрудникам.
function TimeBoard({ user }) {
  const today = new Date().toISOString().slice(0, 10)
  const monthStart = today.slice(0, 7) + '-01'
  const [entries,setEntries]=useState([])
  const [users,setUsers]=useState([])
  const [start,setStart]=useState(monthStart)
  const [end,setEnd]=useState(today)
  const [selectedUser,setSelectedUser]=useState('')
  const [form,setForm]=useState({date:today,start_time:'09:00',end_time:'18:00',note:''})
  const [modal,setModal]=useState(false)
  const [editing,setEditing]=useState(null)
  const [profile,setProfile]=useState(user)

  async function load() {
    const params = new URLSearchParams()
    if (start) params.set('start', start)
    if (end) params.set('end', end)
    if (selectedUser) params.set('user_id', selectedUser)
    setEntries(await api('/time?' + params.toString()))
  }
  useEffect(()=>{ load();api('/me').then(setProfile); if(user.role==='admin') api('/users').then(setUsers) },[])
  async function submit(e) {
    e.preventDefault()
    const data={...form,user_id:form.user_id?Number(form.user_id):null}
    await api(editing?`/time/${editing.id}`:'/time',{method:editing?'PUT':'POST',body:JSON.stringify(data)})
    setEditing(null)
    setModal(false)
    await load()
  }
  function addShift() {
    setEditing(null)
    setForm({date:today,start_time:'09:00',end_time:'18:00',note:''})
    setModal(true)
  }
  function editShift(entry) {
    setEditing(entry)
    setForm({date:entry.date,start_time:entry.start_time,end_time:entry.end_time,note:entry.note||'',user_id:String(entry.user_id)})
    setModal(true)
  }
  async function deleteShift(entry) {
    if(!confirm(`Удалить смену ${entry.date}, ${entry.start_time}–${entry.end_time}?`))return
    await api(`/time/${entry.id}`,{method:'DELETE'})
    await load()
  }
  const total = entries.reduce((sum,e)=>sum+minutes(e),0)
  const byDay = useMemo(()=>Object.fromEntries(entries.map(e=>[e.date,(Object.fromEntries(entries.filter(x=>x.date===e.date).map(x=>[x.id,x]))) ])),[entries])
  const averageByUser=useMemo(()=>{
    const groups={}
    entries.forEach(entry=>{const group=groups[entry.user_id]||(groups[entry.user_id]={sum:0,count:0});group.sum+=minutes(entry);group.count+=1})
    return Object.fromEntries(Object.entries(groups).map(([id,group])=>[id,group.sum/group.count]))
  },[entries])
  const selectedEmployee=selectedUser?users.find(person=>String(person.id)===selectedUser):null
  const hourlyRate=user.role==='admin'
    ? selectedUser?(selectedEmployee?.hourly_rate??entries.find(entry=>String(entry.user_id)===selectedUser)?.hourly_rate):null
    : profile.hourly_rate??entries[0]?.hourly_rate
  const hasHourlyRate=user.role==='admin'&&!selectedUser
    ? users.some(person=>person.hourly_rate!=null)
    : hourlyRate!=null
  const totalPay=user.role==='admin'&&!selectedUser
    ? entries.reduce((sum,entry)=>sum+minutes(entry)*(entry.hourly_rate||0)/60,0)
    : total*(Number(hourlyRate)||0)/60

  return <>
    <PageTitle eyebrow="РАБОЧЕЕ ВРЕМЯ" title="Календарь" action={<button className="primary" onClick={addShift}><Plus size={18}/>Добавить смену</button>}/>
    <div className="time-layout">
      <div className="panel calendar-panel">
        <div className="panel-head"><div><span className="eyebrow">ПЕРИОД</span><h3>Записи смен</h3></div></div>
        <div className="time-filters">
          <label>С<input type="date" value={start} onChange={e=>setStart(e.target.value)}/></label>
          <label>По<input type="date" value={end} onChange={e=>setEnd(e.target.value)}/></label>
          {user.role==='admin'&&<label>Сотрудник<select value={selectedUser} onChange={e=>setSelectedUser(e.target.value)}><option value="">Все сотрудники</option>{users.filter(u=>u.active).map(u=><option key={u.id} value={u.id}>{u.name}</option>)}</select></label>}
          <button className="secondary" onClick={load}>Применить</button>
        </div>
        <div className="attendance-legend"><span><i className="legend-below"/>Ниже средней</span><span><i className="legend-average"/>Средняя смена</span><span><i className="legend-above"/>Выше средней</span></div>
        <div className="entries">
          {entries.map(e=>{const duration=minutes(e);const average=averageByUser[e.user_id]||0;const percent=average?Math.min(100,duration/(average*2)*100):0;return <div className="attendance-entry" key={e.id}><div className="date-badge"><b>{new Date(e.date+'T12:00').toLocaleDateString('ru-RU',{day:'2-digit'})}</b><span>{new Date(e.date+'T12:00').toLocaleDateString('ru-RU',{month:'short'}).replace('.','')}</span></div><div className="attendance-content"><div className="entry-main"><strong>{e.start_time} — {e.end_time}</strong><span>{e.user_name}{e.note?' · '+e.note:''}</span></div><div className={`attendance-bar ${average&&duration<average?'below':'above'}`} style={{'--duration':`${percent}%`}}><span className="attendance-actual"/><span className="attendance-delta"/><i/></div><div className="attendance-caption"><span>{average?`Средняя ${formatHours(Math.round(average))}`:'Средняя не рассчитана'}</span><b>{formatHours(duration)}</b></div></div><div className="attendance-actions"><div className="entry-actions"><button className="icon-button" title="Редактировать смену" onClick={()=>editShift(e)}><Pencil size={15}/></button><button className="icon-button danger-icon" title="Удалить смену" onClick={()=>deleteShift(e)}><Trash2 size={15}/></button></div></div></div>})}
          {!entries.length&&<Empty text="За выбранный период записей нет"/>}
        </div>
      </div>
      <aside className="time-summary">
        <span className="eyebrow">ИТОГО ЗА ПЕРИОД</span>
        <strong className="hours-total">{formatHours(total)}</strong>
        <div className="summary-line"><span>Смен</span><b>{entries.length}</b></div>
        <div className="summary-line"><span>Средняя смена</span><b>{entries.length?formatHours(Math.round(total/entries.length)):'0ч 00м'}</b></div>
        {hasHourlyRate&&<div className="pay-summary"><span><CircleDollarSign size={17}/>Начислено за период</span><strong>{formatMoney(totalPay)}</strong></div>}
        <div className="summary-days">
          {Object.keys(byDay).length ? Object.keys(byDay).slice(0,5).map(d=><div key={d}><span>{new Date(d+'T12:00').toLocaleDateString('ru-RU',{weekday:'short',day:'numeric'})}</span><i><b style={{width:`${Math.min(100, entries.filter(e=>e.date===d).reduce((s,e)=>s+minutes(e),0)/600*100)}%`}}/></i></div>) : null}
        </div>
      </aside>
    </div>
    {modal&&<Modal title={editing?"Редактировать смену":"Добавить смену"} onClose={()=>{setModal(false);setEditing(null)}}><form className="modal-form" onSubmit={submit}>
      {user.role==='admin'&&<label>Сотрудник<select value={form.user_id||''} onChange={e=>setForm({...form,user_id:e.target.value})}><option value="">Мне</option>{users.filter(u=>u.active).map(u=><option key={u.id} value={u.id}>{u.name}{u.role==='admin'?' · администратор':''}</option>)}</select></label>}
      <label>Дата<input type="date" required value={form.date} onChange={e=>setForm({...form,date:e.target.value})}/></label>
      <div className="form-row"><label>Приход<input type="time" required value={form.start_time} onChange={e=>setForm({...form,start_time:e.target.value})}/></label><label>Уход<input type="time" required value={form.end_time} onChange={e=>setForm({...form,end_time:e.target.value})}/></label></div>
      <label>Заметка<input value={form.note} onChange={e=>setForm({...form,note:e.target.value})}/></label>
      <button className="primary wide">{editing?"Сохранить изменения":"Сохранить смену"}</button>
    </form></Modal>}
  </>
}

// Эти небольшие компоненты стандартизируют модальные окна и пустые состояния между страницами.
function Modal({title,onClose,children}) {
  return <div className="modal-backdrop"><div className="modal"><div className="modal-head"><h2>{title}</h2><button className="icon-button" onClick={onClose}><X size={18}/></button></div>{children}</div></div>
}

function Empty({text}) {
  return <div className="empty"><Boxes size={25}/><span>{text}</span></div>
}

export default App
