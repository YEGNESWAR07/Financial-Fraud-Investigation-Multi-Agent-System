import React, { lazy, Suspense, useEffect, useMemo, useState } from 'react';
import { Global } from '@emotion/react';
import { CircularProgress, CssBaseline, Stack, ThemeProvider, Typography } from '@mui/material';
import { Route, Routes } from 'react-router-dom';
import { createAppTheme } from './theme.js';
import { NotificationProvider } from './context/NotificationContext.jsx';
import Layout from './components/Layout.jsx';

const Dashboard = lazy(() => import('./pages/Dashboard.jsx'));
const CasesPage = lazy(() => import('./pages/CasesPage.jsx'));
const CaseDetailPage = lazy(() => import('./pages/CaseDetailPage.jsx'));
const KnowledgePage = lazy(() => import('./pages/KnowledgePage.jsx'));
const HistoryPage = lazy(() => import('./pages/HistoryPage.jsx'));
const NotFoundPage = lazy(() => import('./pages/NotFoundPage.jsx'));

const THEME_STORAGE_KEY = 'fraud-console-color-mode';

function readInitialMode() {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (stored === 'light' || stored === 'dark') return stored;
  } catch (error) {
    /* localStorage can be unavailable in private browsing; fall back to system. */
  }
  if (typeof window !== 'undefined' && window.matchMedia) {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  return 'light';
}

function RouteFallback() {
  return (
    <Stack direction="row" spacing={1.5} alignItems="center" justifyContent="center" sx={{ py: 8 }}>
      <CircularProgress size={20} />
      <Typography variant="body2" color="text.secondary">Loading view...</Typography>
    </Stack>
  );
}

export default function App() {
  const [mode, setMode] = useState(readInitialMode);
  const theme = useMemo(() => createAppTheme(mode), [mode]);

  useEffect(() => {
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, mode);
    } catch (error) {
      /* Persistence is best-effort only. */
    }

    const themeColor = document.querySelector('meta[name="theme-color"]');
    if (themeColor) themeColor.setAttribute('content', mode === 'dark' ? '#090D16' : '#F3F6FA');
  }, [mode]);

  const toggleTheme = () => setMode((current) => (current === 'dark' ? 'light' : 'dark'));

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Global
        styles={{
          ':root': {
            '--app-utility-bar-height': '52px',
            '--app-content-top-padding': '20px',
            '--dashboard-sticky-gap': '8px',
            '--dashboard-sidebar-offset': 'calc(var(--app-utility-bar-height) + var(--app-content-top-padding) + var(--dashboard-sticky-gap))',
          },
          '#root': { minHeight: '100vh' },
          body: {
            backgroundColor: theme.palette.background.default,
          },
          a: { color: 'inherit', textDecoration: 'none' },
          '::selection': {
            backgroundColor: theme.palette.primary.main,
            color: theme.palette.primary.contrastText,
          },
          ':focus-visible': {
            outline: `2px solid ${theme.palette.primary.main}`,
            outlineOffset: 2,
          },
          '@media (prefers-reduced-motion: reduce)': {
            '*, *::before, *::after': {
              animationDuration: '0.01ms !important',
              animationIterationCount: '1 !important',
              scrollBehavior: 'auto !important',
              transitionDuration: '0.01ms !important',
            },
          },
        }}
      />
      <NotificationProvider>
        <Suspense fallback={<RouteFallback />}>
          <Routes>
            <Route element={<Layout mode={mode} onToggleTheme={toggleTheme} />}>
              <Route index element={<Dashboard />} />
              <Route path="cases" element={<CasesPage />} />
              <Route path="cases/:identifier" element={<CaseDetailPage />} />
              <Route path="knowledge" element={<KnowledgePage />} />
              <Route path="history" element={<HistoryPage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Routes>
        </Suspense>
      </NotificationProvider>
    </ThemeProvider>
  );
}
