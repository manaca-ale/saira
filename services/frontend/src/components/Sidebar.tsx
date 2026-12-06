import React, { useState } from "react";
import {
  LayoutDashboard,
  Cctv,
  Users,
  Settings,
  Menu,
  LogOut,
  History,
  Bell,
  Camera as CameraIcon,
  Tags,
  KeyRound,
} from "lucide-react";
import { useNavigate, useLocation } from "react-router-dom";
import { useNotifications } from "../contexts/NotificationContext";
import { useAuth } from "../contexts/AuthContext";
import { labelingEnabled } from "../config/features";

export const Sidebar: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { unreadCount, toggleDrawer } = useNotifications();
  const { signOut, isAdmin } = useAuth();

  // --- Modal State ---
  const [showLogoutConfirm, setShowLogoutConfirm] = useState(false);
  const [isClosing, setIsClosing] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  const menuItems = [
    { icon: LayoutDashboard, label: "Painel", path: "/dashboard" },
    { icon: History, label: "Histórico", path: "/history" },
    { icon: CameraIcon, label: "Câmeras", path: "/cameras" },
    { icon: Cctv, label: "Ocorrências", path: "/detections" },
    // Rotulagem: ferramenta interna, só aparece onde a flag está ligada (teste).
    ...(labelingEnabled ? [{ icon: Tags, label: "Rotulagem", path: "/rotulagem" }] : []),
    // Gestão de usuários e configuração de câmera: só administrador (o backend responde 403 aos demais).
    ...(isAdmin ? [{ icon: Users, label: "Usuários", path: "/users" }] : []),
  ];
  const settingsPath = "/settings/cameras";
  const isSettingsActive = location.pathname.startsWith("/settings");
  const openMobilePath = (path: string) => {
    setIsMobileMenuOpen(false);
    navigate(path);
  };
  const primaryItems = menuItems.filter(({ path }) => path === "/detections" || path === "/cameras");

  const handleLogoutClick = () => {
    setShowLogoutConfirm(true);
  };

  const closeModal = () => {
    setIsClosing(true);
    setTimeout(() => {
      setShowLogoutConfirm(false);
      setIsClosing(false);
    }, 500);
  };

  const confirmLogout = async () => {
    await signOut({ global: true });
  };

  return (
    <>
      <style>{`
        @keyframes modalPop {
          0% { opacity: 0; transform: scale(0.8) translateY(50px); }
          100% { opacity: 1; transform: scale(1) translateY(0); }
        }
        @keyframes modalPopExit {
          0% { opacity: 1; transform: scale(1) translateY(0); }
          100% { opacity: 0; transform: scale(0.8) translateY(50px); }
        }
      `}</style>

      <nav
        aria-label="Navegação móvel"
        className="saira-mobile-nav fixed inset-x-0 bottom-0 z-40 grid grid-cols-3 bg-[#1a1a1a] text-white md:hidden"
        onKeyDown={(event) => {
          if (event.key === "Escape" && isMobileMenuOpen) {
            setIsMobileMenuOpen(false);
            event.currentTarget.querySelector<HTMLButtonElement>('[aria-expanded="true"]')?.focus();
          }
        }}
      >
        {[...primaryItems].reverse().map(({ icon: Icon, label, path }) => {
          const active = location.pathname === path;
          return (
            <button
              key={path}
              type="button"
              aria-current={active ? "page" : undefined}
              onClick={() => openMobilePath(path)}
              className={`flex h-16 flex-col items-center justify-center gap-1 text-sm font-semibold ${active ? "text-[#d9f99d]" : ""}`}
            >
              <Icon size={20} aria-hidden="true" />
              {label}
            </button>
          );
        })}
        <button
          type="button"
          aria-expanded={isMobileMenuOpen}
          aria-controls="saira-mobile-menu"
          onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
          className="flex h-16 flex-col items-center justify-center gap-1 text-sm font-semibold"
        >
          <Menu size={20} aria-hidden="true" />
          Menu
        </button>
        <div
          id="saira-mobile-menu"
          hidden={!isMobileMenuOpen}
          className="absolute inset-x-0 bottom-full max-h-[60dvh] overflow-y-auto border-y border-gray-700 bg-[#1a1a1a]"
        >
          {[
            ...menuItems.filter((item) => !primaryItems.includes(item)),
            ...(isAdmin ? [{ label: "Configuração de câmeras", path: settingsPath }] : []),
            { label: "Trocar senha", path: "/trocar-senha" },
          ].map(({ label, path }) => (
            <button key={path} type="button" onClick={() => openMobilePath(path)} className="block min-h-11 w-full px-4 text-left">
              {label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => {
              setIsMobileMenuOpen(false);
              toggleDrawer();
            }}
            className="block min-h-11 w-full px-4 text-left"
          >
            {unreadCount ? `Notificações (${unreadCount})` : "Notificações"}
          </button>
          <button
            type="button"
            onClick={() => {
              setIsMobileMenuOpen(false);
              handleLogoutClick();
            }}
            className="block min-h-11 w-full px-4 text-left"
          >
            Sair
          </button>
        </div>
      </nav>

      <div className="h-full w-20 bg-[#1a1a1a] hidden md:flex flex-col items-center py-6 absolute left-0 top-0 z-40 border-r border-gray-800">
        <div className="w-full flex items-center justify-center mb-6">
          <button
            onClick={toggleDrawer}
            className="relative text-gray-500 hover:text-white transition-colors"
            aria-label="Abrir notificacoes"
          >
            <Bell size={24} />
            {unreadCount > 0 && (
              <span className="absolute -top-1.5 -right-1.5 bg-red-500 text-white text-[10px] font-bold min-w-[18px] h-[18px] flex items-center justify-center rounded-full px-1">
                {unreadCount > 99 ? "99+" : unreadCount}
              </span>
            )}
          </button>
        </div>

        <nav className="flex-1 flex flex-col justify-center gap-8 w-full">
          {menuItems.map((item, index) => {
            const isActive = location.pathname === item.path;
            return (
              <button
                key={index}
                aria-label={item.label}
                onClick={() => navigate(item.path)}
                className={`relative w-full h-12 flex items-center justify-center transition-colors group
                            ${isActive ? "text-[#d9f99d]" : "text-gray-500 hover:text-gray-300"}
                        `}
              >
                {isActive && (
                  <div className="absolute left-0 top-0 bottom-0 w-1 bg-[#d9f99d] rounded-r-md shadow-[0_0_10px_#d9f99d]" />
                )}
                <item.icon strokeWidth={2} size={24} />
              </button>
            );
          })}
        </nav>

        <div className="flex flex-col gap-6 w-full items-center mb-4">
          {isAdmin && (
            <button
              onClick={() => navigate(settingsPath)}
              className={`transition-colors ${
                isSettingsActive
                  ? "text-[#d9f99d]"
                  : "text-gray-500 hover:text-white"
              }`}
            >
              <Settings size={24} />
            </button>
          )}
          <div className="w-10 h-10 rounded-full bg-gray-700 overflow-hidden border-2 border-transparent hover:border-[#d9f99d] transition-all cursor-pointer">
            <img
              src="https://i.pravatar.cc/150?u=admin"
              alt="User"
              className="w-full h-full object-cover"
            />
          </div>
          <button
            onClick={() => navigate("/trocar-senha")}
            title="Trocar senha"
            aria-label="Trocar senha"
            className={`transition-colors mt-2 ${
              location.pathname === "/trocar-senha" ? "text-[#d9f99d]" : "text-gray-500 hover:text-white"
            }`}
          >
            <KeyRound size={20} />
          </button>
          <button
            onClick={handleLogoutClick}
            className="text-gray-500 hover:text-red-500 transition-colors mt-2"
          >
            <LogOut size={20} />
          </button>
        </div>
      </div>

      {showLogoutConfirm && (
        <div
          className={`
                fixed inset-0 z-[10000] flex items-center justify-center bg-black/50 backdrop-blur-sm p-4 
                transition-opacity duration-500 
                ${isClosing ? "opacity-0" : "opacity-100"}
            `}
        >
          <div
            className="bg-white rounded-2xl shadow-2xl w-full max-w-sm p-6 relative"
            style={{
              animation: isClosing
                ? "modalPopExit 0.5s ease-in forwards"
                : "modalPop 0.5s ease-out forwards",
            }}
          >
            <h3 className="text-lg font-bold text-[#1a1a1a] mb-2 select-none">
              Deseja realmente sair?
            </h3>
            <p className="text-gray-500 text-sm mb-6 select-none">
              Você precisará fazer login novamente para acessar o sistema.
            </p>
            <div className="flex items-center justify-end gap-3">
              <button
                onClick={closeModal}
                className="max-md:min-h-11 px-4 py-2 text-sm font-bold text-gray-500 hover:bg-gray-100 rounded-lg transition-colors select-none"
              >
                Cancelar
              </button>
              <button
                onClick={confirmLogout}
                className="max-md:min-h-11 px-4 py-2 text-sm font-bold text-white bg-red-500 hover:bg-red-600 rounded-lg transition-colors shadow-lg shadow-red-200 select-none"
              >
                Sair
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
