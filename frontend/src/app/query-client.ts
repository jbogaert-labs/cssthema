import { QueryClient } from "@tanstack/react-query";
import { shouldRetry } from "@/api/client";

/**
 * `networkMode: "always"`: TanStack Query zet een verzoek anders stil zolang de browser "offline"
 * zegt. Een pagina bleef dan eindeloos laden, en een klik op verwijderen of publiceren werd pas
 * (veel later) uitgevoerd als de verbinding terug was. Nu geeft hij meteen een fout. Dat zegt
 * ook niets over de server: die staat vaak op het eigen netwerk, zonder internet.
 */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        refetchOnWindowFocus: false,
        networkMode: "always",
        // Staat met "always" standaard uit; na een onderbreking willen we wel verse gegevens.
        refetchOnReconnect: true,
        retry: shouldRetry,
      },
      mutations: { networkMode: "always" },
    },
  });
}
