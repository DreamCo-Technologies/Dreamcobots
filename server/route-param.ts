export function encodeSingleRouteParam(value: string | string[]): string {
  if (Array.isArray(value)) {
    const [single] = value;
    if (value.length !== 1 || typeof single !== "string") {
      throw new Error("Route parameter must be singular");
    }
    return encodeURIComponent(single);
  }
  return encodeURIComponent(value);
}
