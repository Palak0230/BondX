import React, { useEffect, useState } from 'react';
import { Navigate, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AuthModal } from './components/AuthModal';
import { DashboardLayout } from './layouts/DashboardLayout';
import { bondxApi, getStoredToken, setOnUnauthorized, setStoredToken } from './services/api';
import type { AuthTokenResponse, AuthUser } from './types/bond';
import type { DisplayCurrency } from './utils/format';
import { LandingPage } from './pages/LandingPage';
import { OverviewPage } from './pages/OverviewPage';
import { BondPricingPage } from './pages/BondPricingPage';
import { BondExplorerPage } from './pages/BondExplorerPage';
import { PortfolioAnalyticsPage } from './pages/PortfolioAnalyticsPage';
import { CashFlowAnalysisPage } from './pages/CashFlowAnalysisPage';
import { YieldCurvePage } from './pages/YieldCurvePage';
import { RiskAnalyticsPage } from './pages/RiskAnalyticsPage';
import { MarketSimulationPage } from './pages/MarketSimulationPage';
import { DemandElasticityPage } from './pages/DemandElasticityPage';
import { BulkPricingPage } from './pages/BulkPricingPage';
import { BenchmarksPage } from './pages/BenchmarksPage';
import { HistoryPage } from './pages/HistoryPage';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();

  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState<'login' | 'register'>('login');
  const [pendingRedirect, setPendingRedirect] = useState<string>('/overview');
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null);
  const [authBootstrapped, setAuthBootstrapped] = useState(false);

  const [darkMode, setDarkMode] = useState(true);
  const [displayCurrency, setDisplayCurrency] = useState<DisplayCurrency>('INR');
  const [defaultPrecision, setDefaultPrecision] = useState(6);

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) root.classList.add('dark');
    else root.classList.remove('dark');
  }, [darkMode]);

  useEffect(() => {
    setOnUnauthorized(() => {
      setCurrentUser(null);
      navigate('/', { replace: true });
      setAuthModalMode('login');
      setAuthModalOpen(true);
    });
    return () => setOnUnauthorized(null);
  }, [navigate]);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setAuthBootstrapped(true);
      return;
    }
    bondxApi
      .getMe()
      .then((user) => {
        setCurrentUser(user);
      })
      .catch(() => {
        setStoredToken(null);
        setCurrentUser(null);
      })
      .finally(() => setAuthBootstrapped(true));
  }, []);

  // If redirected from a protected route while signed out, prompt login and remember destination
  useEffect(() => {
    const state = location.state as { openAuth?: boolean; from?: string } | null;
    if (state?.openAuth && !currentUser && authBootstrapped) {
      if (state.from && state.from !== '/') {
        setPendingRedirect(state.from);
      }
      setAuthModalMode('login');
      setAuthModalOpen(true);
      navigate(location.pathname, { replace: true, state: null });
    }
  }, [location, currentUser, authBootstrapped, navigate]);

  const { isSuccess, isLoading } = useQuery({
    queryKey: ['app-health'],
    queryFn: bondxApi.getHealth,
    refetchInterval: 20000,
    retry: 1,
  });

  const backendStatus = isLoading ? 'checking' : isSuccess ? 'connected' : 'offline';

  const handleAuthSuccess = (auth: AuthTokenResponse) => {
    setStoredToken(auth.access_token);
    setCurrentUser(auth.user);
    setAuthModalOpen(false);
    queryClient.invalidateQueries();
    const target = pendingRedirect && pendingRedirect !== '/' ? pendingRedirect : '/overview';
    setPendingRedirect('/overview');
    navigate(target, { replace: true });
  };

  const handleLogout = () => {
    setStoredToken(null);
    setCurrentUser(null);
    queryClient.clear();
    navigate('/', { replace: true });
  };

  if (!authBootstrapped) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#060910] text-sm text-slate-400">
        Initializing BondX security session...
      </div>
    );
  }

  const ProtectedWorkbench = () => {
    if (!currentUser) {
      return (
        <Navigate
          to="/"
          replace
          state={{ openAuth: true, from: location.pathname }}
        />
      );
    }
    return (
      <DashboardLayout
        darkMode={darkMode}
        onToggleTheme={() => setDarkMode((d) => !d)}
        displayCurrency={displayCurrency}
        onChangeCurrency={setDisplayCurrency}
        backendStatus={backendStatus}
        currentUser={currentUser}
        onLogout={handleLogout}
      >
        <Outlet />
      </DashboardLayout>
    );
  };

  return (
    <>
      <Routes>
        <Route
          path="/"
          element={
            <LandingPage
              currentUser={currentUser}
              displayCurrency={displayCurrency}
              onChangeCurrency={setDisplayCurrency}
              onOpenAuth={(mode) => {
                setAuthModalMode(mode);
                setAuthModalOpen(true);
              }}
              onEnterWorkbench={() => {
                if (currentUser) navigate('/overview');
                else {
                  setAuthModalMode('login');
                  setAuthModalOpen(true);
                }
              }}
            />
          }
        />

        <Route element={<ProtectedWorkbench />}>
          <Route path="/overview" element={<OverviewPage displayCurrency={displayCurrency} />} />
          <Route
            path="/pricing"
            element={<BondPricingPage defaultPrecision={defaultPrecision} displayCurrency={displayCurrency} />}
          />
          <Route
            path="/explorer"
            element={
              <BondExplorerPage
                userRole={currentUser?.role}
                onInspectBond={(id) => navigate(`/cashflows/${id}`)}
              />
            }
          />
          <Route path="/portfolio" element={<PortfolioAnalyticsPage displayCurrency={displayCurrency} />} />
          <Route path="/cashflows" element={<CashFlowAnalysisPage />} />
          <Route path="/cashflows/:bondId" element={<CashFlowAnalysisPage />} />
          <Route path="/yield-curve" element={<YieldCurvePage />} />
          <Route path="/risk" element={<RiskAnalyticsPage />} />
          <Route path="/market-simulation" element={<MarketSimulationPage />} />
          <Route path="/demand-elasticity" element={<DemandElasticityPage />} />
          <Route path="/bulk-pricing" element={<BulkPricingPage />} />
          <Route path="/benchmarks" element={<BenchmarksPage userRole={currentUser?.role} />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route
            path="/settings"
            element={
              currentUser ? (
                <SettingsPage
                  darkMode={darkMode}
                  onToggleTheme={() => setDarkMode((d) => !d)}
                  defaultPrecision={defaultPrecision}
                  onChangePrecision={setDefaultPrecision}
                  currentUser={currentUser}
                />
              ) : null
            }
          />
        </Route>

        <Route
          path="*"
          element={<Navigate to={currentUser ? '/overview' : '/'} replace />}
        />
      </Routes>

      <AuthModal
        open={authModalOpen}
        initialMode={authModalMode}
        onClose={() => setAuthModalOpen(false)}
        onSuccess={handleAuthSuccess}
      />
    </>
  );
}

export default App;
