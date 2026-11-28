import { useAuth } from '../AuthContext';

export default function Home() {
  const { user, login } = useAuth();
  return (
    <section className="hero">
      <h1>Find the right skills. Find the right people.</h1>
      <p>SkillMate AI matches you with collaborators by what they can do, and maps the skills you still need.</p>
      {!user && <button onClick={login}>Get started with Google</button>}
      {user && <p><a href="/finder">Search talent →</a></p>}
    </section>
  );
}
