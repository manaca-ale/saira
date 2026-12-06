import { useSyncExternalStore } from "react";

const narrow = window.matchMedia("(width < 48rem)");
const subscribe = (notify: () => void) => {
  narrow.addEventListener("change", notify);
  return () => narrow.removeEventListener("change", notify);
};

export const useFieldViewport = () => useSyncExternalStore(subscribe, () => narrow.matches);
export const fieldViewport = () => narrow.matches;
export const defaultPanelPath = () => fieldViewport() ? "/detections" : "/dashboard";

export function panelDestination(next: string | null) {
  if (next?.startsWith("/")) {
    try {
      const target = new URL(next, window.location.origin);
      if (target.origin === window.location.origin && !target.pathname.startsWith("/login")) {
        return target.pathname + target.search + target.hash;
      }
    } catch {
      // Link inválido: segue para a entrada padrão.
    }
  }
  return defaultPanelPath();
}

export function loginPath(path: string) {
  return "/login?" + new URLSearchParams({ next: path });
}

export function passwordPath(path: string) {
  return "/trocar-senha?" + new URLSearchParams({ next: path });
}
