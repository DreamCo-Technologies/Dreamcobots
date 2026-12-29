export type CheckoutAvailability = { available: boolean; priceIds: string[] };

type CatalogProduct = {
  name?: string | null;
  prices?: Array<{ id: string; unit_amount: number | null; recurring?: { interval?: string } | null }>;
};

/** Purchase buttons stay hidden until the server has confirmed this exact price can be bought. */
export function canPurchase(availability: CheckoutAvailability | undefined, priceId: string | null | undefined): boolean {
  return Boolean(priceId && availability?.available && availability.priceIds.includes(priceId));
}

/** The purchasable monthly price that matches a package's name and advertised amount, never a substitute. */
export function findPackagePriceId(
  products: CatalogProduct[],
  item: { id: string; price: string },
  availability: CheckoutAvailability | undefined,
): string | null {
  const dollars = /^\$(\d+)\/mo$/.exec(item.price)?.[1];
  if (!dollars) return null;
  for (const product of products) {
    if (!product.name?.toLowerCase().split(/\W+/).includes(item.id)) continue;
    const price = product.prices?.find((entry) =>
      entry.recurring?.interval === "month" && entry.unit_amount === Number(dollars) * 100 && canPurchase(availability, entry.id));
    if (price) return price.id;
  }
  return null;
}
