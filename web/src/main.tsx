import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import './index.css';
import { ChatConsole } from './pages/ChatConsole';
import { GraphExplorer } from './pages/GraphExplorer';
import { EntityTimeline } from './pages/EntityTimeline';
import { DreamSessionPage } from './pages/DreamSession';
import { PatchReviewPage } from './pages/PatchReview';
import { JobCenter } from './pages/JobCenter';
import { AppLayout } from './components/AppLayout';
import { GraphSpaceProvider } from './hooks/useGraphSpace';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 30_000, retry: 1 },
  },
});

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <GraphSpaceProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<AppLayout />}>
              <Route index element={<ChatConsole />} />
              <Route path="graph" element={<GraphExplorer />} />
              <Route path="entity/:familyId" element={<EntityTimeline />} />
              <Route path="dream" element={<DreamSessionPage />} />
              <Route path="dream/:sessionId" element={<DreamSessionPage />} />
              <Route path="patches" element={<PatchReviewPage />} />
              <Route path="jobs" element={<JobCenter />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </GraphSpaceProvider>
    </QueryClientProvider>
  </React.StrictMode>,
);
