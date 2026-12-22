export function encodeSingleRouteParam(value: string | string[]): string {
  if (Array.isArray(value)) {
    if (value.length !== 1) {
      throw new Error("Route parameter must be singular");
    }
    return encodeURIComponent(value[0]);
  }
  return encodeURIComponent(value);
}
