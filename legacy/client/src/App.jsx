import { Link, Route, Routes, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './AuthContext';
import Home from './pages/Home';
import Finder from './pages/Finder';
import Profile from './pages/Profile';
import Learn from './pages/Learn';

function Nav() {
  const { user, login, logout } = useAuth();
  return (
    <header>
      <Link to="/" className="brand">SkillMate AI</Link>
      <nav>
        <Link to="/finder">Find talent</Link>
        <Link to="/learn">Learn</Link>
        <Link to="/profile">Profile</Link>
        {user
          ? <button onClick={logout} style={{ marginLeft: 18 }}>Sign out</button>
          : <button onClick={login} style={{ marginLeft: 18 }}>Sign in</button>}
      </nav>
    </header>
  );
}

function Protected({ children }) {
  const { user } = useAuth();
  if (user === undefined) return <p>Loading…</p>;
  return user ? children : <Navigate to="/" replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <Nav />
      <main>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/finder" element={<Protected><Finder /></Protected>} />
          <Route path="/learn" element={<Protected><Learn /></Protected>} />
          <Route path="/profile" element={<Protected><Profile /></Protected>} />
        </Routes>
      </main>
    </AuthProvider>
  );
}
