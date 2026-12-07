import React, { useState } from "react";
import {
  User,
  Check,
  AlertCircle,
  Eye,
  EyeOff,
  Lock,
  Mail,
  X,
  Info,
} from "lucide-react";
import { InputField } from "../components/InputField";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Tooltip } from "../components/Tooltip";
import { useAuth } from "../contexts/AuthContext";
import { requestPasswordReset } from "../services/passwordService";
import { fieldViewport, panelDestination, passwordPath } from "../config/fieldView";
import conectaLogo from "../assets/conecta.webp";
import versaoIcone1 from "../assets/Versão icone 1.png";

export const Login: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { signIn, signInWithConecta } = useAuth();

  // Destino pós-login: ?next=/rota (apenas caminhos internos; nunca volta ao /login).
  const redirectTarget = panelDestination(searchParams.get("next"));

  // --- Login Form State ---
  // ?email= vem da tela "Senha criada" (link do convite ou da recuperação).
  const [email, setEmail] = useState(searchParams.get("email") || "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [conectaLoading, setConectaLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  // --- Forgot Password Modal State ---
  const [showForgotModal, setShowForgotModal] = useState(false);
  const [isForgotClosing, setIsForgotClosing] = useState(false);
  const [recoveryEmail, setRecoveryEmail] = useState("");
  const [forgotError, setForgotError] = useState("");
  const [forgotSending, setForgotSending] = useState(false);

  // --- Register Modal State ---
  const [showRegisterModal, setShowRegisterModal] = useState(false);
  const [isRegisterClosing, setIsRegisterClosing] = useState(false);
  const [registerEmail, setRegisterEmail] = useState("");
  const [registerError, setRegisterError] = useState("");

  // --- Toast State (NEW) ---
  const [showToast, setShowToast] = useState(false);
  const [toastMessage, setToastMessage] = useState("");

  // --- Event Handlers ---
  React.useEffect(() => {
    const errorParam = searchParams.get("error");
    if (errorParam) {
      setError(decodeURIComponent(errorParam));
    }
  }, [searchParams]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");

    if (!email || !password) {
      setError("Por favor, preencha todos os campos");
      return;
    }

    setLoading(true);

    try {
      const signedUser = await signIn({ email, password });
      const changePath = fieldViewport() ? passwordPath(redirectTarget) : "/trocar-senha";
      navigate(signedUser?.must_change_password ? changePath : redirectTarget);
    } catch (err: any) {
      // 429 (muitas tentativas) traz a mensagem do backend; o resto é senha errada.
      setError(err?.message?.startsWith("Muitas") ? err.message : "Email ou senha incorretos.");
    } finally {
      setLoading(false);
    }
  };

  const handleConectaLogin = async () => {
    setError("");
    setConectaLoading(true);
    try {
      await signInWithConecta(redirectTarget);
    } catch (err: any) {
      setError(err?.message || "Falha ao iniciar login com Conecta Recife");
      setConectaLoading(false);
    }
  };

  // --- Helper to Trigger Toast ---
  const triggerToast = (message: string) => {
    setToastMessage(message);
    setShowToast(true);
    setTimeout(() => setShowToast(false), 8000);
  };

  // --- Forgot Password Logic ---
  const closeForgotModal = () => {
    setIsForgotClosing(true);
    setTimeout(() => {
      setShowForgotModal(false);
      setIsForgotClosing(false);
      setForgotError("");
    }, 500);
  };

  // Pede o link de recuperação. A resposta é a mesma exista ou não a conta.
  const handleSendRecovery = async (e: React.FormEvent) => {
    e.preventDefault();
    setForgotError("");

    if (!recoveryEmail) {
      setForgotError("Por favor, informe seu email.");
      return;
    }

    setForgotSending(true);
    try {
      const { message } = await requestPasswordReset(recoveryEmail.trim());
      closeForgotModal();
      setRecoveryEmail("");
      triggerToast(message);
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setForgotError(
        typeof detail === "string"
          ? detail
          : err?.response?.status === 422
            ? "Informe um e-mail válido."
            : "Não foi possível enviar agora. Tente de novo em instantes.",
      );
    } finally {
      setForgotSending(false);
    }
  };

  // --- Register Logic ---
  const closeRegisterModal = () => {
    setIsRegisterClosing(true);
    setTimeout(() => {
      setShowRegisterModal(false);
      setIsRegisterClosing(false);
      setRegisterError("");
    }, 500);
  };

  const handleSendRegistration = (e: React.FormEvent) => {
    e.preventDefault();
    setRegisterError("");

    if (!registerEmail) {
      setRegisterError("Por favor, informe seu email para contato.");
      return;
    }

    const subject = encodeURIComponent("Solicitação de Cadastro");
    const body = encodeURIComponent(
      `Gostaria de solicitar um cadastro para o email: ${registerEmail}`,
    );

    window.location.href = `mailto:suporte@saira.com?subject=${subject}&body=${body}`;

    closeRegisterModal();
    setRegisterEmail("");

    // NEW: Show success feedback
    triggerToast("Solicitação de cadastro enviada com sucesso!");
  };

  return (
    <div className="h-full w-full flex items-start md:items-center justify-center p-4 lg:p-12 relative overflow-y-auto md:overflow-hidden">
      <div className="fixed md:absolute inset-0 bg-[#1e1e1d]"></div>
      <div className="fixed md:absolute inset-0 bg-[linear-gradient(120deg,rgba(255,255,255,0.04)_0%,rgba(255,255,255,0.015)_28%,transparent_56%)]"></div>
      <div className="fixed md:absolute inset-0 bg-[linear-gradient(145deg,transparent_44%,rgba(48,52,60,0.3)_44%,rgba(48,52,60,0.16)_100%)]"></div>
      <style>{`
        @keyframes modalPop {
          0% {
            opacity: 0;
            transform: scale(0.8) translateY(50px);
          }
          100% {
            opacity: 1;
            transform: scale(1) translateY(0);
          }
        }
        @keyframes modalPopExit {
          0% {
            opacity: 1;
            transform: scale(1) translateY(0);
          }
          100% {
            opacity: 0;
            transform: scale(0.8) translateY(50px);
          }
        }
      `}</style>

      {/* --- SUCCESS TOAST NOTIFICATION (NEW) --- */}
      {showToast && (
        <div className="fixed md:absolute top-8 right-8 z-[70] animate-in slide-in-from-top-5 duration-300">
          <div className="bg-[#dcfce7] border border-green-200 text-[#166534] px-4 py-3 rounded-xl shadow-lg flex items-center gap-3">
            <div className="bg-green-500 rounded-full p-1 text-white">
              <Info size={12} strokeWidth={4} />
            </div>
            <span className="font-semibold text-sm select-none">
              {toastMessage}
            </span>
            <button
              onClick={() => setShowToast(false)}
              aria-label="Fechar aviso"
              className="ml-1 -my-3 -mr-3 p-3.5 hover:text-green-800 transition-colors"
            >
              <X size={16} />
            </button>
          </div>
        </div>
      )}

      {/* --- Card Container --- */}
      <div className="relative z-10 my-auto w-full max-w-[1400px] md:h-[85vh] flex flex-row bg-transparent">
        {/* --- Left Panel --- */}
        <div className="w-24 md:w-[40%] lg:w-1/2 h-full relative rounded-tl-none rounded-tr-[3.5rem] rounded-bl-[3.5rem] rounded-br-none overflow-hidden shrink-0 transition-all duration-300">
          <img
            src={versaoIcone1}
            alt="Ilustracao Saira"
            className="absolute inset-0 h-full w-full object-cover"
          />
        </div>

        {/* --- Right Panel --- */}
        <div className="flex-1 md:h-full flex flex-col justify-center px-6 md:px-12 lg:px-24 py-12 bg-transparent rounded-r-[3.5rem] overflow-hidden">
          <div className="mb-10 lg:mb-14">
            <h1 className="text-3xl md:text-4xl lg:text-5xl font-semibold text-white tracking-tight select-none">
              Bem vindo ao <span className="text-[#d9f99d]">SAIRA</span>
            </h1>
          </div>

          <form
            onSubmit={handleLogin}
            className="flex flex-col gap-6 lg:gap-7 max-w-md w-full"
          >
            {error && (
              <div className="flex items-center gap-2 p-4 bg-red-500/10 border border-red-500/50 rounded-lg animate-in fade-in slide-in-from-top-2">
                <AlertCircle size={20} className="text-red-500 shrink-0" />
                <span className="text-sm text-red-400 font-medium select-none">
                  {error}
                </span>
              </div>
            )}

            <Tooltip text="Digite seu email" className="w-full" spacing="-mb-5">
              <div className="w-full">
                <InputField
                  id="email"
                  label="Email"
                  type="email"
                  placeholder="seu@email.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  icon={User}
                />
              </div>
            </Tooltip>

            <div className="space-y-1">
              <div className="relative w-full">
                <Tooltip
                  text="Digite sua senha"
                  className="w-full"
                  spacing="-mb-5"
                >
                  <InputField
                    id="password"
                    label="Senha"
                    type={showPassword ? "text" : "password"}
                    placeholder="........."
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    icon={Lock}
                  />
                </Tooltip>

                <div className="absolute right-12 top-[52px] z-10">
                  <Tooltip
                    text={showPassword ? "Ocultar senha" : "Mostrar senha"}
                    className="w-fit"
                    spacing="mb-2"
                  >
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      aria-label={showPassword ? "Ocultar senha" : "Mostrar senha"}
                      className="-m-3 flex p-3 text-zinc-500 hover:text-[#d9f99d] transition-colors focus:outline-none"
                    >
                      {showPassword ? <Eye size={20} /> : <EyeOff size={20} />}
                    </button>
                  </Tooltip>
                </div>
              </div>

              {/* Forgot Password Link */}
              <div className="flex justify-end">
                <Tooltip text="Recuperar acesso via e-mail" className="w-fit">
                  <button
                    type="button"
                    onClick={() => {
                      setRecoveryEmail(email);
                      setShowForgotModal(true);
                    }}
                    className="inline-flex min-h-11 items-center px-1 text-sm text-zinc-400 hover:text-[#d9f99d] transition-colors hover:underline outline-none select-none"
                  >
                    Esqueceu a senha?
                  </button>
                </Tooltip>
              </div>
            </div>

            <div className="flex items-center mt-1">
              <Tooltip text="Salvar sessão neste dispositivo" className="w-fit">
                <label className="flex min-h-11 items-center cursor-pointer group select-none gap-3">
                  <div className="relative flex items-center justify-center">
                    <input
                      type="checkbox"
                      className="peer sr-only"
                      defaultChecked
                    />
                    <div className="w-5 h-5 rounded-full border border-zinc-500 peer-checked:bg-[#10b981] peer-checked:border-[#10b981] transition-all"></div>
                    <Check
                      size={12}
                      className="absolute text-black opacity-0 peer-checked:opacity-100 transition-opacity font-bold pointer-events-none"
                      strokeWidth={4}
                    />
                  </div>
                  <span className="text-sm text-zinc-400 group-hover:text-zinc-300 transition-colors">
                    Manter conectado
                  </span>
                </label>
              </Tooltip>
            </div>

            <Tooltip
              text="Clique para acessar o sistema"
              className="w-full"
              spacing="-mb-4"
            >
              <button
                type="submit"
                disabled={loading}
                className="w-full py-4 mt-6 bg-gradient-to-r from-[#efffc8] to-[#ccff33] text-black font-bold text-lg rounded-2xl shadow-[0_0_30px_rgba(217,249,157,0.4)] hover:shadow-[0_0_40px_rgba(217,249,157,0.6)] hover:scale-[1.02] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100 transition-all duration-300 select-none"
              >
                {loading ? "Entrando..." : "Entrar"}
              </button>
            </Tooltip>

            <div className="mt-2 flex items-center gap-3 text-[#d9f99d] select-none">
              <div className="h-px flex-1 bg-zinc-800" />
              <span className="text-xs uppercase tracking-wide">ou</span>
              <div className="h-px flex-1 bg-zinc-800" />
            </div>

            <Tooltip
              text="Entrar usando sua conta da Prefeitura"
              className="w-full"
              spacing="-mb-2"
            >
              <button
                type="button"
                onClick={handleConectaLogin}
                disabled={conectaLoading || loading}
                className="w-full py-3.5 mt-1 bg-gradient-to-r from-[#16c8aa] via-[#1494d4] to-[#195fda] text-white font-semibold text-base rounded-2xl shadow-[0_10px_25px_rgba(20,148,212,0.35)] hover:brightness-110 active:scale-[0.99] disabled:opacity-60 disabled:cursor-not-allowed transition-all select-none"
              >
                <span className="flex items-center justify-center gap-3">
                  <img
                    src={conectaLogo}
                    alt="Conecta Recife"
                    className="h-7 w-auto rounded-md bg-white px-1.5 py-0.5"
                  />
                  <span>
                    {conectaLoading
                      ? "Redirecionando para Conecta..."
                      : "Entrar com Conecta Recife"}
                  </span>
                </span>
              </button>
            </Tooltip>

            <div className="mt-8 text-sm text-zinc-500 flex items-center justify-center gap-2 select-none">
              <span>Está sem acesso?</span>
              <Tooltip
                text="Contatar suporte para criar conta"
                className="w-fit"
              >
                <button
                  type="button"
                  onClick={() => setShowRegisterModal(true)}
                  className="inline-flex min-h-11 items-center px-1 text-[#d9f99d] hover:text-[#c4f07a] transition-colors hover:underline outline-none"
                >
                  Solicite seu cadastro
                </button>
              </Tooltip>
            </div>
          </form>
        </div>
      </div>

      {/* --- FORGOT PASSWORD MODAL --- */}
      {showForgotModal && (
        <div
          className={`
                fixed md:absolute inset-0 z-[60] flex items-center justify-center bg-black/60 backdrop-blur-md p-4 
                transition-opacity duration-500
                ${isForgotClosing ? "opacity-0" : "opacity-100"} 
            `}
        >
          <form
            onSubmit={handleSendRecovery}
            className="bg-[#1a1a1a] border border-zinc-800 rounded-3xl shadow-2xl w-full max-w-md p-8 relative"
            style={{
              animation: isForgotClosing
                ? "modalPopExit 0.5s ease-in forwards"
                : "modalPop 0.5s ease-out forwards",
            }}
          >
            <button
              type="button"
              onClick={closeForgotModal}
              aria-label="Fechar"
              className="absolute top-2 right-2 p-2.5 text-zinc-500 hover:text-white transition-colors"
            >
              <X size={24} />
            </button>

            <div className="mb-6 select-none">
              <h2 className="text-2xl font-bold text-white mb-2">
                Recuperar Senha
              </h2>
              <p className="text-zinc-400 text-sm">
                Digite o e-mail da sua conta. Se ele estiver cadastrado, você
                recebe um link para criar uma senha nova (vale por 1 hora).
              </p>
            </div>

            {forgotError && (
              <div className="flex items-center gap-2 p-3 mb-4 bg-red-500/10 border border-red-500/50 rounded-lg animate-[modalPop_0.3s_ease-out_forwards]">
                <AlertCircle size={18} className="text-red-500 shrink-0" />
                <span className="text-xs text-red-400 font-medium select-none">
                  {forgotError}
                </span>
              </div>
            )}

            <div className="space-y-6">
              <InputField
                id="recovery-email"
                label="Email de recuperação"
                type="email"
                placeholder="seu@email.com"
                value={recoveryEmail}
                onChange={(e) => setRecoveryEmail(e.target.value)}
                icon={Mail}
              />

              <div className="flex gap-3 pt-2">
                <button
                  type="button"
                  onClick={closeForgotModal}
                  className="flex-1 py-3 text-sm font-bold text-zinc-400 hover:text-white hover:bg-zinc-800 rounded-xl transition-colors border border-transparent hover:border-zinc-700 select-none"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={forgotSending}
                  className="flex-1 py-3 text-sm font-bold text-black bg-[#d9f99d] hover:bg-[#bef264] rounded-xl transition-colors shadow-lg shadow-[#d9f99d]/20 select-none disabled:opacity-50"
                >
                  {forgotSending ? "Enviando..." : "Enviar link"}
                </button>
              </div>
            </div>
          </form>
        </div>
      )}

      {/* --- REQUEST REGISTRATION MODAL --- */}
      {showRegisterModal && (
        <div
          className={`
                fixed md:absolute inset-0 z-[60] flex items-center justify-center bg-black/60 backdrop-blur-md p-4 
                transition-opacity duration-500
                ${isRegisterClosing ? "opacity-0" : "opacity-100"} 
            `}
        >
          <form
            onSubmit={handleSendRegistration}
            className="bg-[#1a1a1a] border border-zinc-800 rounded-3xl shadow-2xl w-full max-w-md p-8 relative"
            style={{
              animation: isRegisterClosing
                ? "modalPopExit 0.5s ease-in forwards"
                : "modalPop 0.5s ease-out forwards",
            }}
          >
            <button
              type="button"
              onClick={closeRegisterModal}
              aria-label="Fechar"
              className="absolute top-2 right-2 p-2.5 text-zinc-500 hover:text-white transition-colors"
            >
              <X size={24} />
            </button>

            <div className="mb-6 select-none">
              <h2 className="text-2xl font-bold text-white mb-2">
                Solicitar Cadastro
              </h2>
              <p className="text-zinc-400 text-sm">
                Informe seu email de contato para enviarmos as instruções de
                cadastro.
              </p>
            </div>

            {registerError && (
              <div className="flex items-center gap-2 p-3 mb-4 bg-red-500/10 border border-red-500/50 rounded-lg animate-[modalPop_0.3s_ease-out_forwards]">
                <AlertCircle size={18} className="text-red-500 shrink-0" />
                <span className="text-xs text-red-400 font-medium select-none">
                  {registerError}
                </span>
              </div>
            )}

            <div className="space-y-6">
              <InputField
                id="register-email"
                label="Email de contato"
                type="email"
                placeholder="seu@email.com"
                value={registerEmail}
                onChange={(e) => setRegisterEmail(e.target.value)}
                icon={Mail}
              />

              <div className="flex gap-3 pt-2">
                <button
                  type="button"
                  onClick={closeRegisterModal}
                  className="flex-1 py-3 text-sm font-bold text-zinc-400 hover:text-white hover:bg-zinc-800 rounded-xl transition-colors border border-transparent hover:border-zinc-700 select-none"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  className="flex-1 py-3 text-sm font-bold text-black bg-[#d9f99d] hover:bg-[#bef264] rounded-xl transition-colors shadow-lg shadow-[#d9f99d]/20 select-none"
                >
                  Solicitar
                </button>
              </div>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
