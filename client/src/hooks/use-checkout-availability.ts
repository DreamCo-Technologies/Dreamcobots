import { useQuery } from "@tanstack/react-query";
import type { CheckoutAvailability } from "@shared/checkout-availability";

/** While loading, or if the request fails, data is undefined and every purchase button stays hidden. */
export function useCheckoutAvailability() {
  return useQuery<CheckoutAvailability>({
    queryKey: ["/api/stripe/checkout-availability"],
    staleTime: 60_000,
  });
}
