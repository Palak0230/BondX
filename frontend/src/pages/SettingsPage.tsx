import React from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ShieldCheck } from 'lucide-react';
import { bondxApi } from '../services/api';
import { Badge, Card, SectionHeader, inputClassName } from '../components/ui';
import type { AuthUser, UserRole } from '../types/bond';

export function SettingsPage({
  darkMode,
  onToggleTheme,
  defaultPrecision,
  onChangePrecision,
  currentUser,
}: {
  darkMode: boolean;
  onToggleTheme: () => void;
  defaultPrecision: number;
  onChangePrecision: (p: number) => void;
  currentUser: AuthUser;
}) {
  const queryClient = useQueryClient();
  const isAdmin = currentUser.role === 'ADMIN';

  const { data: health } = useQuery({ queryKey: ['health'], queryFn: bondxApi.getHealth });
  const { data: ready } = useQuery({ queryKey: ['ready'], queryFn: bondxApi.getReady });
  const { data: users } = useQuery({
    queryKey: ['auth-users'],
    queryFn: bondxApi.listUsers,
    enabled: isAdmin,
  });

  const roleMutation = useMutation({
    mutationFn: ({ userId, role, isActive }: { userId: number; role: UserRole; isActive: boolean }) =>
      bondxApi.updateUserRole(userId, role, isActive),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['auth-users'] }),
  });

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Engine Settings & Access Control"
        subtitle="Configure valuation precision, theme, health probes, and Role-Based Access Control (RBAC)."
      />

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <Card>
          <h3 className="mb-3 text-sm font-semibold">Valuation & Display Preferences</h3>
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between">
              <div>
                <div className="font-medium">Interface Theme</div>
                <div className="text-slate-500">
                  Obsidian Aurora Dark theme matches the BondX landing page palette.
                </div>
              </div>
              <button
                onClick={onToggleTheme}
                className="rounded-md border border-slate-300 px-3 py-1.5 font-medium dark:border-white/15"
              >
                {darkMode ? 'Dark Mode Active' : 'Light Mode Active'}
              </button>
            </div>
            <div>
              <label className="mb-1 block font-medium">Default Output Decimal Precision</label>
              <select
                value={defaultPrecision}
                onChange={(e) => onChangePrecision(Number(e.target.value))}
                className={inputClassName}
              >
                <option value={2}>2 decimal places</option>
                <option value={4}>4 decimal places</option>
                <option value={6}>6 decimal places (Recommended)</option>
                <option value={8}>8 decimal places</option>
              </select>
            </div>
          </div>
        </Card>

        <Card>
          <h3 className="mb-3 text-sm font-semibold">Session Authorization & Health</h3>
          <div className="space-y-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span>Signed-In Principal</span>
              <span className="font-mono">{currentUser.email}</span>
            </div>
            <div className="flex items-center justify-between">
              <span>Assigned Role</span>
              <Badge variant="info">{currentUser.role}</Badge>
            </div>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {currentUser.permissions.map((perm) => (
                <Badge key={perm} variant="success">
                  {perm}
                </Badge>
              ))}
            </div>
            <div className="flex items-center justify-between border-t border-slate-200 pt-2.5 dark:border-white/10">
              <span>API Liveness (/health)</span>
              <Badge variant={health?.status === 'healthy' ? 'success' : 'warning'}>
                {health?.status || 'checking'}
              </Badge>
            </div>
            <div className="flex items-center justify-between">
              <span>Database Readiness (/ready)</span>
              <Badge variant={ready?.database === 'connected' ? 'success' : 'warning'}>
                {ready?.database || 'checking'}
              </Badge>
            </div>
          </div>
        </Card>
      </div>

      {isAdmin && (
        <Card>
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-teal-400" />
              <h3 className="text-sm font-semibold">Administrator User & Role Management</h3>
            </div>
            <Badge variant="success">ADMIN ONLY</Badge>
          </div>
          {roleMutation.isError && (
            <div className="mb-2 text-xs text-rose-400">{(roleMutation.error as Error).message}</div>
          )}
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-[11px] uppercase text-slate-500 dark:border-white/10">
                <tr>
                  <th className="px-3 py-2">User</th>
                  <th className="px-3 py-2">Email</th>
                  <th className="px-3 py-2">Role</th>
                  <th className="px-3 py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-white/10">
                {users?.map((u) => (
                  <tr key={u.id}>
                    <td className="px-3 py-2 font-medium">{u.full_name}</td>
                    <td className="px-3 py-2 font-mono">{u.email}</td>
                    <td className="px-3 py-2">
                      <select
                        value={u.role}
                        disabled={u.id === currentUser.id}
                        onChange={(e) =>
                          roleMutation.mutate({
                            userId: u.id,
                            role: e.target.value as UserRole,
                            isActive: u.is_active,
                          })
                        }
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-xs dark:border-white/15 dark:bg-[#060910]"
                      >
                        <option value="ADMIN">ADMIN</option>
                        <option value="QUANT_ANALYST">QUANT_ANALYST</option>
                        <option value="VIEWER">VIEWER</option>
                      </select>
                    </td>
                    <td className="px-3 py-2">
                      <Badge variant={u.is_active ? 'success' : 'danger'}>
                        {u.is_active ? 'ACTIVE' : 'DISABLED'}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
