import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  getStorageStatus,
  requestPersistentStorage,
} from "../data/storageManager";

const StorageStatusContext = createContext(null);

export function StorageStatusProvider({ children }) {
  const [status, setStatus] = useState({
    loading: true,
    supported: true,
    persistent: false,
    usage: null,
    quota: null,
    usagePercent: null,
    error: null,
  });

  const refresh = useCallback(async () => {
    try {
      const next = await getStorageStatus();
      setStatus({ ...next, loading: false, error: null });
      return next;
    } catch (error) {
      setStatus((current) => ({
        ...current,
        loading: false,
        error: error.message || "Storage status could not be read.",
      }));
      return null;
    }
  }, []);

  const requestPersistence = useCallback(async () => {
    setStatus((current) => ({ ...current, loading: true, error: null }));
    try {
      await requestPersistentStorage();
      return await refresh();
    } catch (error) {
      setStatus((current) => ({
        ...current,
        loading: false,
        error: error.message || "Persistent storage could not be requested.",
      }));
      return null;
    }
  }, [refresh]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const value = useMemo(
    () => ({ ...status, refresh, requestPersistence }),
    [status, refresh, requestPersistence],
  );

  return (
    <StorageStatusContext.Provider value={value}>
      {children}
    </StorageStatusContext.Provider>
  );
}

export function useStorageStatus() {
  const context = useContext(StorageStatusContext);
  if (!context) {
    throw new Error("useStorageStatus must be used inside StorageStatusProvider");
  }
  return context;
}
