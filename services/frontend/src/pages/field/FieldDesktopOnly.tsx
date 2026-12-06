import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Link2, Monitor } from "lucide-react";
import { action, fieldInput, FieldLayout, primaryAction } from "./FieldLayout";

const NAMES: [RegExp, string][] = [
  [/^\/history/, "O Histórico"],
  [/^\/indicadores/, "Os Indicadores"],
  [/^\/users/, "A gestão de usuários"],
  [/^\/settings/, "A configuração de câmeras"],
  [/^\/rotulagem/, "A rotulagem"],
];

/** Tela do computador aberta no celular: explica e dá saída, em vez de mostrar a tela quebrada. */
export default function FieldDesktopOnly() {
  const { pathname, search } = useLocation();
  const [copied, setCopied] = useState<"copied" | "manual">();
  const name = NAMES.find(([re]) => re.test(pathname))?.[1] ?? "Esta tela";
  const href = window.location.origin + pathname + search;
  return (
    <FieldLayout>
      <section className="flex min-h-[70dvh] flex-col items-center justify-center gap-5 text-center">
        <span className="flex size-22 items-center justify-center rounded-[26px] bg-[#1a1a1a] text-[#ccff33]" aria-hidden="true">
          <Monitor size={40} strokeWidth={1.8} />
        </span>
        <div className="max-w-xs space-y-2">
          <h1 className="text-[22px] font-bold tracking-tight">{name} é do computador</h1>
          <p className="text-[15px] leading-relaxed text-[#4b5563]">Esta tela tem tabelas e gráficos largos demais para o celular. Abra o mesmo link no computador para ver tudo.</p>
        </div>
        <div className="flex w-full max-w-xs flex-col gap-2.5">
          <button type="button" className={`${primaryAction} min-h-13 text-base`} onClick={async () => {
            try { await navigator.clipboard.writeText(href); setCopied("copied"); }
            catch { setCopied("manual"); }
          }}>
            <Link2 size={18} aria-hidden="true" />Copiar link para o computador
          </button>
          <Link to="/detections" className={`${action} min-h-13 text-base`}>Ir para Ocorrências</Link>
        </div>
        {copied === "copied" && <p role="status" className="text-sm text-[#15803d]">Link copiado.</p>}
        {copied === "manual" && <label className="w-full max-w-xs text-left text-sm font-medium">Copie o link
          <input readOnly className={`${fieldInput} mt-1`} value={href} onFocus={(event) => event.currentTarget.select()} />
        </label>}
        <p className="max-w-xs text-[13px] text-[#6b7280]">No celular você tem as ocorrências, as câmeras e o resumo do mês.</p>
      </section>
    </FieldLayout>
  );
}
