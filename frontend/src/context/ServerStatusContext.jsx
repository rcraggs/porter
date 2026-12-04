import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { checkServerHealth } from "../data/api";
import { getMetadata, setMetadata } from "../data/db";
import {
  DEFAULT_NORMALISATION,
  normalisationConfig,
} from "../audio/normalisation";

const ServerStatusContext = createContext(null);
const CHECK_INTERVAL_MS = 15_000;
const HEALTH_TIMEOUT_MS = 3_000;
const NORMALISATION_CACHE_KEY = "normalisationConfig";

export function ServerStatusProvider({ children }) {
  const [status, setStatus] = useState("checking");
  const [lastCheckedAt, setLastCheckedAt] = useState(null);
  const [normalisation, setNormalisation] = useState(DEFAULT_NORMALISATION);
  const requestIdRef = useRef(0);
  const receivedNormalisationRef = useRef(false);

  const checkNow = useCallback(async () => {
    const requestId = ++requestIdRef.current;
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), HEALTH_TIMEOUT_MS);

    try {
      const health = await checkServerHealth({ signal: controller.signal });
      const nextNormalisation = normalisationConfig(health.normalisation);
      receivedNormalisationRef.current = true;
      if (requestId === requestIdRef.current) {
        setStatus("online");
        setLastCheckedAt(new Date());
        setNormalisation(nextNormalisation);
        void setMetadata(NORMALISATION_CACHE_KEY, nextNormalisation)
          .catch((error) => console.error(
            "Unable to cache normalisation configuration",
            error,
          ));
      }
      return true;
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
    getMetadata(NORMALISATION_CACHE_KEY)
      .then((cached) => {
        if (cached && !receivedNormalisationRef.current) {
          setNormalisation(normalisationConfig(cached));
        }
      })
      .catch((error) => {
        console.error("Unable to read cached normalisation configuration", error);
      });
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
        normalisation,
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
