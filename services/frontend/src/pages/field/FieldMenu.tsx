import { useState } from "react";
import { Link } from "react-router-dom";
import { Bell, ChevronRight, KeyRound, LogOut } from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";
import { useNotifications } from "../../contexts/NotificationContext";
import { FieldHeader, FieldLayout } from "./FieldLayout";

const row = "flex min-h-14 w-full items-center gap-3.5 border-b border-[#f0f1f3] px-4 text-left text-base font-medium last:border-0";

/** Menu do celular: só o que funciona no celular (decisão de 06/12/2026, DESIGN.md seção 8). */
export default function FieldMenu() {
  const { user, isAdmin, signOut } = useAuth();
  const { unreadCount, toggleDrawer } = useNotifications();
  const [confirmExit, setConfirmExit] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const initials = (user?.name ?? "").split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase() || "?";

  return (
    <FieldLayout header={(
      <FieldHeader>
        <div className="flex items-center gap-3">
          <span className="flex size-12 shrink-0 items-center justify-center rounded-full bg-[#262626] text-[17px] font-bold text-[#d9f99d]" aria-hidden="true">{initials}</span>
          <div className="min-w-0">
            <h1 className="truncate text-lg font-bold">{user?.name ?? "Minha conta"}</h1>
            {user?.email && <p className="break-all text-sm text-[#a3a3a3]">{user.email}</p>}
            <p className="text-sm text-[#a3a3a3]">{isAdmin ? "Administrador" : "Operador"}</p>
          </div>
        </div>
      </FieldHeader>
    )}>
      <div className="space-y-3.5">
        <section className="overflow-hidden rounded-2xl bg-white shadow-sm">
          <button type="button" className={row} onClick={toggleDrawer}>
            <Bell size={20} aria-hidden="true" />
            <span className="flex-1">Notificações</span>
            {unreadCount > 0 && (
              <span className="flex h-6 min-w-6 items-center justify-center rounded-full bg-[#1a1a1a] px-2 text-xs font-bold text-[#d9f99d]">
                <span className="sr-only">não lidas: </span>{unreadCount}
              </span>
            )}
            <ChevronRight size={18} className="text-gray-500" aria-hidden="true" />
          </button>
          <Link to="/trocar-senha" className={row}>
            <KeyRound size={20} aria-hidden="true" />
            <span className="flex-1">Trocar senha</span>
            <ChevronRight size={18} className="text-[#9ca3af]" aria-hidden="true" />
          </Link>
          {!confirmExit ? (
            <button type="button" className={`${row} text-[#b91c1c]`} onClick={() => setConfirmExit(true)}>
              <LogOut size={20} aria-hidden="true" />Sair
            </button>
          ) : (
            <div className="space-y-3 bg-[#fef2f2] p-4" role="group" aria-label="Confirmar saída">
              <p className="text-sm text-[#7f1d1d]">Sair do SAÍRA em todos os aparelhos?</p>
              <div className="grid grid-cols-2 gap-2">
                <button type="button" className="min-h-11 rounded-full bg-white text-sm font-semibold shadow-sm ring-1 ring-[#e5e7eb]"
                  onClick={() => setConfirmExit(false)}>Cancelar</button>
                <button type="button" disabled={leaving} className="min-h-11 rounded-full bg-[#b91c1c] text-sm font-semibold text-white disabled:opacity-60"
                  onClick={async () => { setLeaving(true); await signOut({ global: true }); }}>Sair agora</button>
              </div>
            </div>
          )}
        </section>
        <p className="pt-1 text-center text-sm text-gray-500">SAÍRA · Prefeitura do Recife</p>
      </div>
    </FieldLayout>
  );
}
