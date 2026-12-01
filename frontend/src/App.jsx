import { Navigate, Route, Routes } from "react-router-dom";
import { SampleFilterProvider } from "./context/SampleFilterContext";
import SamplesPage from "./pages/SamplesPage";
import SongPage from "./pages/SongPage";
import TagsPage from "./pages/TagsPage";

export default function App() {
  return (
    <SampleFilterProvider>
      <Routes>
        <Route path="/" element={<SamplesPage />} />
        <Route path="/songs/:songId" element={<SongPage />} />
        <Route path="/tags" element={<TagsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </SampleFilterProvider>
  );
}
