import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { checkServerHealth } from "../data/api";

const ServerStatusContext = createContext(null);
const CHECK_INTERVAL_MS = 15_000;
const HEALTH_TIMEOUT_MS = 3_000;

export function ServerStatusProvider({ children }) {
  const [status, setStatus] = useState("checking");
  const [lastCheckedAt, setLastCheckedAt] = useState(null);
  const requestIdRef = useRef(0);

  const checkNow = useCallback(async () => {
    const requestId = ++requestIdRef.current;
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), HEALTH_TIMEOUT_MS);

    try {
      const healthy = await checkServerHealth({ signal: controller.signal });
      if (requestId === requestIdRef.current) {
        setStatus(healthy ? "online" : "offline");
        setLastCheckedAt(new Date());
      }
      return healthy;
    } catch {
      if (requestId === requestIdRef.current) {
        setStatus("offline");
        setLastCheckedAt(new Date());
      }
      return false;
    } finally {
      window.clearTimeout(timeout);
    }
  }, []);

  useEffect(() => {
    checkNow();
    const interval = window.setInterval(checkNow, CHECK_INTERVAL_MS);
    const handleOnline = () => checkNow();
    window.addEventListener("online", handleOnline);
    return () => {
      window.clearInterval(interval);
      window.removeEventListener("online", handleOnline);
      requestIdRef.current += 1;
    };
  }, [checkNow]);

  return (
    <ServerStatusContext.Provider
      value={{
        status,
        serverAvailable: status === "online",
        checking: status === "checking",
        lastCheckedAt,
        checkNow,
      }}
    >
      {children}
    </ServerStatusContext.Provider>
  );
}

export function useServerStatus() {
  const context = useContext(ServerStatusContext);
  if (!context) {
    throw new Error("useServerStatus must be used inside ServerStatusProvider");
  }
  return context;
}
