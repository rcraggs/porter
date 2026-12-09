import { Navigate, Route, Routes } from "react-router-dom";
import { SampleFilterProvider } from "./context/SampleFilterContext";
import { ServerStatusProvider } from "./context/ServerStatusContext";
import { StorageStatusProvider } from "./context/StorageStatusContext";
import SamplesPage from "./pages/SamplesPage";
import SongPage from "./pages/SongPage";
import SongArrangementPage from "./pages/SongArrangementPage";
import TagsPage from "./pages/TagsPage";
import PwaUpdatePrompt from "./components/PwaUpdatePrompt";
import { AudioSyncProvider } from "./context/AudioSyncContext";
import { AudioPlayerProvider } from "./audio/useSamplePlayer";

export default function App() {
  return (
    <ServerStatusProvider>
      <StorageStatusProvider>
        <AudioSyncProvider>
          <AudioPlayerProvider>
            <SampleFilterProvider>
            <PwaUpdatePrompt />
            <Routes>
              <Route path="/" element={<SamplesPage />} />
              <Route path="/songs/:songId" element={<SongPage />} />
              <Route path="/songs/:songId/arrange" element={<SongArrangementPage />} />
              <Route path="/tags" element={<TagsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </SampleFilterProvider>
          </AudioPlayerProvider>
        </AudioSyncProvider>
      </StorageStatusProvider>
    </ServerStatusProvider>
  );
}
