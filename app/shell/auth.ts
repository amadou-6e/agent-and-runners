import { createContext } from "react";

// The server authenticates every request. This ID only namespaces component state.
export const AuthContext = createContext<{ userData?: { id: string; providers: string[] } }>({});
