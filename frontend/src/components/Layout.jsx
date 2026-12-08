import React, { useEffect, useMemo, useState } from 'react';
import { Link as RouterLink, Outlet, useLocation } from 'react-router-dom';
import {
  Box,
  Breadcrumbs,
  Chip,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Stack,
  Tooltip,
  Typography,
  useMediaQuery,
  useTheme,
} from '@mui/material';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import DarkModeIcon from '@mui/icons-material/DarkMode';
import DashboardIcon from '@mui/icons-material/Dashboard';
import FolderOpenIcon from '@mui/icons-material/FolderOpen';
import HistoryIcon from '@mui/icons-material/History';
import LightModeIcon from '@mui/icons-material/LightMode';
import MenuBookIcon from '@mui/icons-material/MenuBook';
import MenuIcon from '@mui/icons-material/Menu';
import SecurityIcon from '@mui/icons-material/Security';
import { humanize } from '../utils/format.js';
import StatusChip from './StatusChip.jsx';
import SystemStatus from './SystemStatus.jsx';

const RAIL_STORAGE_KEY = 'fraud-console-rail-collapsed';

const NAV_ITEMS = [
  { label: 'Dashboard', to: '/', icon: DashboardIcon },
  { label: 'Cases', to: '/cases', icon: FolderOpenIcon },
  { label: 'Knowledge', to: '/knowledge', icon: MenuBookIcon },
  { label: 'History', to: '/history', icon: HistoryIcon },
];

function readCollapsed() {
  try {
    return window.localStorage.getItem(RAIL_STORAGE_KEY) === 'true';
  } catch (error) {
    return false;
  }
}

export default function Layout({ mode, onToggleTheme }) {
  const theme = useTheme();
  const location = useLocation();
  const isMobile = useMediaQuery(theme.breakpoints.down('md'));
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [caseContext, setCaseContext] = useState(null);

  const caseIdentifier = useMemo(() => {
    const match = location.pathname.match(/^\/cases\/([^/]+)/);
    if (!match) return null;
    try {
      return decodeURIComponent(match[1]);
    } catch (error) {
      return match[1];
    }
  }, [location.pathname]);

  // CaseDetailPage owns the case request and pushes the loaded value here.
  useEffect(() => {
    setCaseContext(null);
  }, [caseIdentifier]);

  useEffect(() => {
    try {
      window.localStorage.setItem(RAIL_STORAGE_KEY, String(collapsed));
    } catch (error) {
      /* Persistence is best-effort only. */
    }
  }, [collapsed]);

  const isActive = (to) =>
    to === '/' ? location.pathname === '/' : location.pathname.startsWith(to);

  const crumbs = useMemo(() => {
    const items = [{ label: 'Console', to: '/' }];
    const segments = location.pathname.split('/').filter(Boolean);
    if (segments[0] === 'cases') {
      items.push({ label: 'Cases', to: '/cases' });
      if (segments[1]) {
        items.push({
          label: caseContext?.case_number ?? caseIdentifier ?? segments[1],
          to: null,
        });
      }
    } else if (segments.length > 0) {
      items.push({ label: humanize(segments[0]), to: `/${segments[0]}` });
    }
    return items;
  }, [caseContext?.case_number, caseIdentifier, location.pathname]);

  const toggleCollapsed = () => setCollapsed((value) => !value);

  const rail = (mobile = false) => {
    const isCollapsed = !mobile && collapsed;
    const width = isCollapsed ? 64 : 240;

    return (
      <Stack sx={{ height: '100%', width, bgcolor: 'background.paper' }}>
        <Stack
          direction="row"
          alignItems="center"
          spacing={1.25}
          sx={{ height: 64, px: isCollapsed ? 1 : 2, borderBottom: '1px solid', borderColor: 'divider' }}
        >
          <Tooltip
            title={
              mobile
                ? 'Close navigation'
                : isCollapsed
                  ? 'Expand navigation'
                  : 'Collapse navigation'
            }
            placement={isCollapsed || mobile ? 'right' : 'bottom'}
          >
            <Box sx={{ position: 'relative', flexShrink: 0, display: 'flex' }}>
              <IconButton
                onClick={mobile ? () => setMobileOpen(false) : toggleCollapsed}
                aria-label={
                  mobile
                    ? 'close navigation'
                    : isCollapsed
                      ? 'expand navigation rail'
                      : 'collapse navigation rail'
                }
                sx={{
                  width: 36,
                  height: 36,
                  p: 0,
                  borderRadius: '8px',
                  bgcolor: 'primary.main',
                  color: 'primary.contrastText',
                  '&:hover': { bgcolor: 'primary.dark' },
                }}
              >
                <SecurityIcon sx={{ fontSize: 19 }} />
              </IconButton>
              {!mobile && (
                <Box
                  aria-hidden="true"
                  sx={{
                    position: 'absolute',
                    right: -3,
                    bottom: -3,
                    width: 16,
                    height: 16,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    borderRadius: '50%',
                    bgcolor: 'background.paper',
                    border: '1px solid',
                    borderColor: 'divider',
                    color: 'primary.main',
                  }}
                >
                  {isCollapsed ? (
                    <ChevronRightIcon sx={{ fontSize: 12 }} />
                  ) : (
                    <ChevronLeftIcon sx={{ fontSize: 12 }} />
                  )}
                </Box>
              )}
            </Box>
          </Tooltip>
          {!isCollapsed && (
            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Typography variant="subtitle2" noWrap sx={{ lineHeight: 1.2 }}>
                Fraud Console
              </Typography>
              <Typography variant="caption" color="text.secondary" noWrap sx={{ fontSize: '0.68rem' }}>
                Investigation workspace
              </Typography>
            </Box>
          )}
        </Stack>

        <Box sx={{ px: isCollapsed ? 1 : 1.5, pt: 2 }}>
          {!isCollapsed && (
            <Typography variant="overline" color="text.secondary" sx={{ px: 1.25, display: 'block', mb: 0.75 }}>
              WORKSPACE
            </Typography>
          )}
          <List disablePadding>
            {NAV_ITEMS.map((item) => {
              const active = isActive(item.to);
              const button = (
                <ListItemButton
                  key={item.to}
                  component={RouterLink}
                  to={item.to}
                  selected={active}
                  aria-current={active ? 'page' : undefined}
                  onClick={() => mobile && setMobileOpen(false)}
                  sx={{
                    minHeight: 44,
                    mb: 0.5,
                    borderRadius: '8px',
                    px: isCollapsed ? 1.5 : 1.25,
                    justifyContent: isCollapsed ? 'center' : 'flex-start',
                    borderLeft: active ? '3px solid' : '3px solid transparent',
                    borderLeftColor: active ? 'primary.main' : 'transparent',
                    '&.Mui-selected': {
                      bgcolor: 'background.recessed',
                      '&:hover': { bgcolor: 'background.recessed' },
                    },
                  }}
                >
                  <ListItemIcon sx={{ minWidth: isCollapsed ? 0 : 36, color: active ? 'primary.main' : 'text.secondary' }}>
                    <item.icon fontSize="small" />
                  </ListItemIcon>
                  {!isCollapsed && (
                    <ListItemText
                      primary={item.label}
                      primaryTypographyProps={{
                        variant: 'body2',
                        sx: { fontWeight: active ? 700 : 500 },
                      }}
                    />
                  )}
                </ListItemButton>
              );
              return isCollapsed ? (
                <Tooltip key={item.to} title={item.label} placement="right">
                  <span>{button}</span>
                </Tooltip>
              ) : (
                button
              );
            })}
          </List>
        </Box>

        <Box sx={{ mt: 'auto', p: isCollapsed ? 1 : 1.5 }}>
          <Divider sx={{ mb: 1.5 }} />
          {!isCollapsed && (
            <Stack direction="row" spacing={1} alignItems="center" sx={{ px: 1, mb: 0.75 }}>
              <Box aria-hidden="true" sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: 'success.main' }} />
              <Typography variant="caption" color="text.secondary">
                Local processing only
              </Typography>
            </Stack>
          )}
          <Tooltip title={mode === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'} placement="right">
            <IconButton
              onClick={onToggleTheme}
              aria-label="toggle color theme"
              sx={{ width: isCollapsed ? 40 : '100%', justifyContent: isCollapsed ? 'center' : 'flex-start', borderRadius: '8px' }}
            >
              {mode === 'dark' ? <LightModeIcon fontSize="small" /> : <DarkModeIcon fontSize="small" />}
              {!isCollapsed && (
                <Typography variant="body2" sx={{ ml: 1.25 }}>
                  {mode === 'dark' ? 'Light theme' : 'Dark theme'}
                </Typography>
              )}
            </IconButton>
          </Tooltip>
        </Box>
      </Stack>
    );
  };

  const railWidth = collapsed ? 64 : 240;

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh', bgcolor: 'background.default' }}>
      <Box
        component="a"
        href="#main-content"
        sx={{
          position: 'fixed',
          left: -9999,
          top: 8,
          zIndex: (z) => z.tooltip + 2,
          px: 2,
          py: 1,
          borderRadius: 1,
          bgcolor: 'primary.main',
          color: 'primary.contrastText',
          '&:focus': { left: 16 },
        }}
      >
        Skip to content
      </Box>

      <Box
        component="aside"
        aria-label="Primary navigation"
        sx={{
          display: { xs: 'none', md: 'block' },
          position: 'sticky',
          top: 0,
          height: '100vh',
          flexShrink: 0,
          width: railWidth,
          zIndex: (z) => z.appBar + 2,
          borderRight: '1px solid',
          borderColor: 'divider',
          transition: 'width 0.16s ease',
        }}
      >
        {rail(false)}
      </Box>

      <Drawer
        open={mobileOpen}
        onClose={() => setMobileOpen(false)}
        ModalProps={{ keepMounted: true }}
        sx={{ display: { xs: 'block', md: 'none' } }}
      >
        {rail(true)}
      </Drawer>

      <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>
        <Box
          component="header"
          sx={{
            position: 'sticky',
            top: 0,
            zIndex: (z) => z.appBar + 1,
            isolation: 'isolate',
            boxSizing: 'border-box',
            height: 'var(--app-utility-bar-height)',
            display: 'flex',
            alignItems: 'center',
            flexWrap: 'nowrap',
            gap: { xs: 1, sm: 1.5 },
            px: { xs: 1.5, sm: 2.5 },
            bgcolor: 'background.paper',
            borderBottom: '1px solid',
            borderColor: 'divider',
          }}
        >
        {isMobile && (
          <IconButton size="small" onClick={() => setMobileOpen(true)} aria-label="open navigation menu">
            <MenuIcon fontSize="small" />
          </IconButton>
        )}

        <Breadcrumbs
          aria-label="breadcrumb"
          sx={{
            minWidth: 0,
            flex: '1 1 auto',
            overflow: 'hidden',
            '& .MuiBreadcrumbs-ol': { flexWrap: 'nowrap', minWidth: 0 },
            '& .MuiBreadcrumbs-li': { minWidth: 0 },
          }}
        >
          {crumbs.map((crumb, index) => {
            const isLast = index === crumbs.length - 1;
            return isLast || !crumb.to ? (
              <Typography key={`${crumb.label}-${index}`} variant="body2" color="text.primary" noWrap>
                {crumb.label}
              </Typography>
            ) : (
              <Box
                key={`${crumb.label}-${index}`}
                component={RouterLink}
                to={crumb.to}
                sx={{ color: 'text.secondary', '&:hover': { color: 'primary.main' }, whiteSpace: 'nowrap' }}
              >
                {crumb.label}
              </Box>
            );
          })}
        </Breadcrumbs>

        {caseIdentifier && (
          <Stack
            direction="row"
            spacing={0.75}
            alignItems="center"
            sx={{ display: { xs: 'none', lg: 'flex' }, minWidth: 0, flexShrink: 0 }}
          >
            <Chip
              size="small"
              variant="outlined"
              label={caseContext?.case_number ?? caseIdentifier}
              sx={{ maxWidth: 180 }}
            />
            {caseContext?.workflow_status && (
              <StatusChip value={caseContext.workflow_status} type="workflow" size="small" />
            )}
          </Stack>
        )}

        <SystemStatus compact={isMobile} />
      </Box>

        <Box
          component="main"
          id="main-content"
          tabIndex={-1}
          sx={{
            position: 'relative',
            isolation: 'isolate',
            zIndex: 0,
            flex: 1,
            px: { xs: 1.5, sm: 2.5 },
            py: { xs: 2, sm: 2.5 },
            minHeight: 'calc(100vh - var(--app-utility-bar-height))',
          }}
        >
          <Outlet context={{ setCaseContext }} />
        </Box>
      </Box>
    </Box>
  );
}
