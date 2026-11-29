import { Navigate, Route, Routes } from "react-router-dom";
import SamplesPage from "./pages/SamplesPage";
import SongPage from "./pages/SongPage";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<SamplesPage />} />
      <Route path="/songs/:songId" element={<SongPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
