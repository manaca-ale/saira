// Fila do alerta pela etiqueta do meio de transporte (worker/transport_label.py).
// A fila só ordena a lista: nenhum alerta é escondido do operador.
// alert_queue: "principal" (veículo motorizado ou carrinho/carroça) | "secundaria" | null.

export const ALERT_QUEUE_SORT_KEY = "alert_queue";

const QUEUE_LABELS: Record<string, string> = {
  principal: "Principal",
  secundaria: "Secundária",
};

const TRANSPORT_LABELS: Record<string, string> = {
  motor_vehicle: "veículo motorizado",
  cart: "carrinho ou carroça",
  bicycle: "bicicleta",
  on_foot: "a pé",
  none: "ninguém mexeu na pilha",
};

export function alertQueueLabel(queue?: string | null): string | null {
  return queue ? QUEUE_LABELS[queue] ?? null : null;
}

export function transportLabel(transport?: string | null): string | null {
  return transport ? TRANSPORT_LABELS[transport] ?? null : null;
}

export function alertQueueTooltip(queue?: string | null, transport?: string | null): string {
  const how = transportLabel(transport);
  const base =
    queue === "principal"
      ? "Fila principal: chegou de veículo motorizado ou com carrinho"
      : "Fila secundária: sem veículo motorizado nem carrinho";
  return how ? `${base} (IA viu: ${how})` : base;
}

export function alertQueueStyle(queue?: string | null): string {
  return queue === "principal"
    ? "bg-blue-100 text-blue-600"
    : "bg-gray-100 text-gray-500";
}
