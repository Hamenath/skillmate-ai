import { createContext, useContext, useEffect, useState } from 'react';
import { onUser, login, logout } from './lib/firebase';

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined); // undefined = loading
  useEffect(() => onUser(setUser), []);
  return <Ctx.Provider value={{ user, login, logout }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
