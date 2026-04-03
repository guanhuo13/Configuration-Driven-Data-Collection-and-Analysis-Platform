import { Navigate, Route, Routes } from "react-router-dom";

import AppLayout from "./layout/AppLayout";
import AnalysisPage from "./pages/AnalysisPage";
import CollectionPage from "./pages/CollectionPage";
import HomePage from "./pages/HomePage";
import LineagePage from "./pages/LineagePage";
import StoragePage from "./pages/StoragePage";

export default function App() {
  return (
    <AppLayout>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/collection" element={<CollectionPage />} />
        <Route path="/storage" element={<StoragePage />} />
        <Route path="/analysis" element={<AnalysisPage />} />
        <Route path="/lineage" element={<LineagePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppLayout>
  );
}
