import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useEffect, useCallback } from 'react';
import { LayoutGrid, UsersRound, NotebookText, Settings2, LogOut } from 'lucide-react';
import { useAuth } from '../context/AuthContext.jsx';
import { useToast } from '../context/ToastContext.jsx';
import { Avatar, Brand, initials, ThemeSwitch } from './UI.jsx';

const nav = [
  ['/', 'Workspace', LayoutGrid], ['/patients', 'Patients', UsersRound],
  ['/notes', 'Note history', NotebookText], ['/settings', 'Settings', Settings2]
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const leave = useCallback(async (idle = false) => {
    await logout();
    navigate('/login', { replace: true });
    showToast(idle ? 'Signed out due to inactivity.' : 'Signed out.');
  }, [logout, navigate, showToast]);

  useEffect(() => {
    let timer;
    const reset = () => {
      clearTimeout(timer);
      timer = setTimeout(() => leave(true), (user.autoLogoutMinutes || 15) * 60000);
    };
    const events = ['pointerdown', 'keydown', 'scroll'];
    events.forEach(event => window.addEventListener(event, reset));
    reset();
    return () => {
      clearTimeout(timer);
      events.forEach(event => window.removeEventListener(event, reset));
    };
  }, [leave, user.autoLogoutMinutes]);

  return <div className="shell">
    <header className="topbar"><div className="wrap row">
      <div className="actions"><Link to="/" aria-label="MediMate workspace"><Brand /></Link>
        {user.demo && <span className="demo-label">Demo</span>}
      </div>
      <nav aria-label="Main navigation">{nav.map(([to, label, Icon]) =>
        <NavLink key={to} to={to}><Icon size={17} /><span>{label}</span></NavLink>)}</nav>
      <div className="actions account-actions">
        <ThemeSwitch />
        <Link to="/settings" className="profile" aria-label={initials(user.name) + ' · Edit profile'}><Avatar name={user.name} /></Link>
        <button className="icon-btn" title={user.demo ? 'Exit demo' : 'Sign out'} aria-label={user.demo ? 'Exit demo' : 'Sign out'} onClick={() => leave()}><LogOut size={19} /></button>
      </div>
    </div></header>
    <main className="wrap page"><Outlet /></main>
    <footer className="wrap app-foot">{user.demo ? 'Demo workspace · Changes reset on refresh' : 'Local workspace · Records stay in this browser'}<span>Prototype · Fictional data only</span></footer>
  </div>;
}
