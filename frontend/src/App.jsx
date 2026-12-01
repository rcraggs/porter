import { Navigate, Route, Routes } from "react-router-dom";
import { SampleFilterProvider } from "./context/SampleFilterContext";
import { ServerStatusProvider } from "./context/ServerStatusContext";
import { StorageStatusProvider } from "./context/StorageStatusContext";
import SamplesPage from "./pages/SamplesPage";
import SongPage from "./pages/SongPage";
import TagsPage from "./pages/TagsPage";
import PwaUpdatePrompt from "./components/PwaUpdatePrompt";
import { AudioSyncProvider } from "./context/AudioSyncContext";

export default function App() {
  return (
    <ServerStatusProvider>
      <StorageStatusProvider>
        <AudioSyncProvider>
          <SampleFilterProvider>
            <PwaUpdatePrompt />
            <Routes>
              <Route path="/" element={<SamplesPage />} />
              <Route path="/songs/:songId" element={<SongPage />} />
              <Route path="/tags" element={<TagsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </SampleFilterProvider>
        </AudioSyncProvider>
      </StorageStatusProvider>
    </ServerStatusProvider>
  );
}
