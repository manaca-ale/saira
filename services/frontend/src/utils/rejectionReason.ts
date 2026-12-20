// Motivo da rejeição, escolhido pelo operador numa lista curta ao rejeitar (opcional).
// Os valores são os de schemas.RejectionReason no backend e servem para qualquer ponto.

export type RejectionReason =
  | "conteiner"
  | "catador"
  | "sem_descarte"
  | "coleta_oficial"
  | "outro";

export const REJECTION_REASON_OPTIONS: { value: RejectionReason; label: string; hint: string }[] = [
  {
    value: "conteiner",
    label: "Descarte no contêiner",
    hint: "Houve descarte, mas dentro do contêiner ou da lixeira",
  },
  {
    value: "catador",
    label: "Catador ou manuseio",
    hint: "Alguém mexeu ou levou material, sem deixar nada",
  },
  {
    value: "sem_descarte",
    label: "Não houve descarte",
    hint: "Pessoa ou veículo passando, parado, ou engano da IA",
  },
  {
    value: "coleta_oficial",
    label: "Coleta oficial",
    hint: "Caminhão de coleta, gari ou equipe de limpeza",
  },
  { value: "outro", label: "Outro", hint: "Explique no comentário" },
];

export function rejectionReasonLabel(reason?: string | null): string | null {
  if (!reason) return null;
  return REJECTION_REASON_OPTIONS.find((o) => o.value === reason)?.label ?? null;
}
